"""MiniMax-H3 Studio HTTP entry point and application wiring."""

import asyncio
from dataclasses import replace
import logging
import os
from pathlib import Path
import signal
import sqlite3
import sys
from aiohttp import web
from h3_engine import H3Engine
from cloud_engine import CloudEngine
from h3_jobs import JobStore
from model_catalog import LEGACY_PRESETS
from server_settings import JOB_MODES, ServerSettings
from job_worker import Worker
from model_provision import ModelManager
from http_api import system, jobs, submissions, frontend, video_exports, environment as environment_api
from environment_config import read_config, state_directory
from studio_environment import StudioEnvironment
from tls_certs import build_ssl_context


def build_engine(settings):
    if settings.is_cloud:
        return CloudEngine(settings)
    return H3Engine(settings.comfyui, settings.comfy_args, audio_settings=settings)


def make_app(settings=None, engine=None, *, start_worker=True, model_manager=None, manage_environment=False):
    settings = settings or ServerSettings.from_env()
    desired_settings = settings
    data_issue = None
    try:
        settings.prepare_directories()
        store = JobStore(settings.data / "jobs.db")
    except (OSError, sqlite3.Error) as exc:
        if not manage_environment:
            raise
        data_issue = f"Studio cannot use the configured data directory. {exc}"
        settings = replace(settings, data=state_directory() / "recovery")
        settings.prepare_directories()
        store = JobStore(settings.data / "jobs.db")
    store.backfill_lora(LEGACY_PRESETS)
    store.retire_unsupported(JOB_MODES)
    store.fail_running("server restarted while the job was running")
    engine = engine if engine is not None else build_engine(settings)
    if model_manager is None and (start_worker or manage_environment) and not settings.is_cloud:
        model_manager = ModelManager(desired_settings)
    worker = Worker(store, engine, settings)
    app = web.Application(client_max_size=256 * 1024**2, middlewares=[environment_api.setup_gate])
    if manage_environment:
        controller = StudioEnvironment(desired_settings, worker, model_manager)
        try:
            read_config()
        except (OSError, ValueError) as exc:
            data_issue = f"Studio could not read its saved configuration. {exc}"
        controller.boot_issue = data_issue or controller._bootstrap_issue()
        if controller.boot_issue:
            worker.state = "setup"
        app["environment"] = controller
        app.router.add_get("/api/environment", environment_api.status)
        app.router.add_post("/api/environment/configuration", environment_api.save)
        app.router.add_post("/api/environment/install/{target}", environment_api.install)

        async def close_environment(_app):
            await controller.close()
            if getattr(engine, "audio_cpp", None):
                engine.audio_cpp.stop()

        app.on_cleanup.append(close_environment)
    app["settings"], app["store"], app["worker"] = settings, store, worker
    app["models"] = model_manager
    video_exports.setup(app)
    app.router.add_get("/api/health", system.health)
    app.router.add_get("/ca.crt", system.ca_cert)
    app.router.add_get("/api/presets", system.presets)
    app.router.add_get("/api/models", system.models)
    app.router.add_get("/api/models/{id}", system.model)
    app.router.add_post("/api/models/{id}/prepare", system.prepare_model)
    app.router.add_post("/api/models/{id}/pause", system.pause_model)
    app.router.add_get("/api/jobs", jobs.list_jobs)
    app.router.add_post("/api/jobs", submissions.create_job)
    app.router.add_get("/api/jobs/{id}", jobs.get_job)
    app.router.add_post("/api/jobs/{id}/cancel", jobs.cancel_job)
    app.router.add_post("/api/jobs/{id}/upscale", jobs.upscale_job)
    app.router.add_post("/api/upscale", jobs.upscale_upload)
    app.router.add_post("/api/unload", system.unload)
    app.router.add_post("/api/dictate", system.dictate)
    app.router.add_delete("/api/jobs/{id}", jobs.delete_job)
    for name, folder in (
        ("models3d", settings.models3d),
        ("videos", settings.videos),
        ("pictures", settings.pictures),
        ("music", settings.music),
        ("thumbs", settings.thumbs),
        ("uploads", settings.uploads),
        ("speech", settings.speech),
        ("transcripts", settings.transcripts),
    ):
        app.router.add_static(f"/files/{name}", folder)
    app.router.add_get("/{path:.*}", frontend.frontend)

    if start_worker and not manage_environment:

        async def start(_app):
            worker.start()

        app.on_startup.append(start)
    if model_manager is not None:
        async def close_models(_app):
            await asyncio.to_thread(model_manager.close)

        app.on_cleanup.append(close_models)
    return app


async def run_server(app, settings):
    log = logging.getLogger("h3")
    controller = app.get("environment")
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        http_site = web.TCPSite(runner, settings.host, settings.port)
        await http_site.start()
        log.info("listening on http://%s:%d", settings.host, settings.port)

        if settings.https_enabled:
            try:
                if settings.https_port == settings.port:
                    raise ValueError("HTTPS must use a different port from HTTP")
                ssl_context = build_ssl_context(settings.tls_dir, extra_hosts=settings.tls_hosts)
                https_site = web.TCPSite(runner, settings.host, settings.https_port, ssl_context=ssl_context)
                await https_site.start()
                log.info("listening on https://%s:%d (CA cert at /ca.crt)", settings.host, settings.https_port)
            except (OSError, RuntimeError, ValueError) as exc:
                if controller is None:
                    raise
                controller.tls_error = str(exc)
                log.exception("HTTPS setup failed; serving HTTP")
        if controller is not None:
            controller.start_worker()

        stop = controller.stop if controller is not None else asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:
                pass
        await stop.wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    os.environ["H3_STATE_DIR"] = str(state_directory())
    bootstrap_python = os.environ.get("H3_BOOTSTRAP_PYTHON", sys.executable)
    settings = ServerSettings.from_env()
    if settings.pip_index:
        os.environ["PIP_INDEX_URL"] = settings.pip_index
    else:
        os.environ.pop("PIP_INDEX_URL", None)
    app = make_app(settings, manage_environment=True)
    try:
        asyncio.run(run_server(app, app["settings"]))
    except KeyboardInterrupt:
        pass
    if app["environment"].restarting:
        os.execv(bootstrap_python, [bootstrap_python, str(Path(__file__).with_name("launch.py").resolve())])
