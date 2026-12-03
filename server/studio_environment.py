"""Readiness checks and background setup for Studio-owned environments."""

import asyncio
from collections import deque
from dataclasses import replace
import logging
import os
from pathlib import Path
import platform
import shutil
import signal
import sys
from urllib.parse import urlsplit

from audio_tools_catalog import AUK, SOULX, ffmpeg_path
from environment_config import save_config, state_directory
from model_provision import AUDIO_RUNTIME_BUNDLE, DEFAULT_HF_SOURCE

log = logging.getLogger("h3.setup")
INSTALLER = Path(__file__).resolve().parents[1] / "scripts" / "install.sh"

CHECKS = {
    "system": ("System tools", "host"),
    "driver": ("NVIDIA driver", "host"),
    "python": ("Python environment", "core"),
    "comfyui": ("ComfyUI checkout", "core"),
    "torch": ("PyTorch with CUDA", "core"),
    "requirements": ("Python dependencies", "core"),
    "accel": ("Triton and SageAttention", "core"),
    "nodes": ("H3 Turbo node", "turbo"),
    "kitchen": ("comfy_kitchen CUDA backend", "kitchen"),
}
INSTALL_STEPS = {
    "core": tuple(key for key, (_, action) in CHECKS.items() if action == "core"),
    "turbo": ("nodes",),
    "kitchen": ("kitchen",),
}
PATH_FIELDS = ("data", "comfyui", "python", "audio_cpp_dir", "audio_tools_dir")
EDITABLE = (*PATH_FIELDS, "pip_index", "https_enabled", "https_port")


def volume_for(path):
    return next((item for item in (path, *path.parents) if item.exists()), path)


def parse_paths(values):
    result = {}
    for key in PATH_FIELDS:
        value = values[key]
        if not isinstance(value, str) or len(value) > 4096 or any(c in value for c in "\x00\r\n"):
            raise ValueError(f"Invalid path for {key}.")
        if value.strip():
            path = Path(value.strip()).expanduser()
            if not path.is_absolute():
                raise ValueError(f"Use an absolute server path for {key}.")
            result[key] = str(path if key == "python" else path.resolve())
        else:
            result[key] = None
    if not result["data"]:
        raise ValueError("Select a Studio data directory.")
    for key in ("data", "comfyui", "audio_cpp_dir", "audio_tools_dir"):
        if result[key] and (path := Path(result[key])).exists() and not path.is_dir():
            raise ValueError(f"{path} must be a directory.")
    if result["python"] and Path(result["python"]).is_dir():
        raise ValueError("Select a Python executable, such as bin/python.")
    return result


def redact_url(url):
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ""
    return "" if parsed.username or parsed.password or parsed.query or parsed.fragment else url


class StudioEnvironment:
    def __init__(self, settings, worker, models):
        self.settings = settings
        self.worker = worker
        self.models = models
        self.stop = asyncio.Event()
        self.guard = asyncio.Lock()
        self.restarting = False
        self.boot_issue = None
        self.tls_error = None
        self.checks = {}
        self.gpu = None
        self.diagnostics_error = None
        self.check_task = None
        self.install_task = None
        self.installation = None
        self.install_log = deque(maxlen=75)

    @property
    def setup_required(self):
        return self.worker.state == "setup" or (
            self.worker.state == "error" and self.worker.loaded_at is None
        )

    @property
    def busy_installing(self):
        return self.install_task is not None and not self.install_task.done()

    @property
    def supported_host(self):
        return sys.platform == "linux" and platform.machine() == "x86_64"

    def block_inference(self):
        return self.setup_required or self.restarting or self.busy_installing

    def busy(self):
        return (self.restarting or self.busy_installing or self.worker.running_id
                or self.worker.dictating or self.worker.speech_jobs
                or (self.worker.state == "ready" and self.worker.store.queued_ids())
                or (self.models is not None and self.models.has_active_downloads()))

    def start_worker(self):
        if not self.boot_issue:
            self.boot_issue = self._bootstrap_issue()
        if self.boot_issue:
            self.worker.state = "setup"
            return
        try:
            self.worker.engine.bootstrap()
        except (Exception, SystemExit) as exc:
            log.exception("inference backend initialization failed")
            label = "cloud API" if self.settings.is_cloud else "ComfyUI"
            self.boot_issue = f"Could not initialize {label}. {exc or type(exc).__name__}"
            self.worker.state = "setup"
        else:
            self.worker.start()

    def _bootstrap_issue(self):
        settings = self.settings
        if settings.is_cloud:
            if not settings.cloud_api_key:
                return "Set H3_CLOUD_API_KEY or MINIMAX_API_KEY for the cloud backend."
            return None
        if not settings.comfyui:
            return "Choose a ComfyUI directory in Configuration."
        if not (settings.comfyui / "main.py").is_file():
            return "The selected ComfyUI directory is missing its installation."
        if settings.python and settings.python != Path(sys.executable).absolute():
            return "Install the selected Python environment and its Studio dependencies."
        return None

    def configuration(self):
        settings = self.settings
        config = {key: str(getattr(settings, key) or "") for key in PATH_FIELDS}
        config["python"] = str(settings.python or (
            Path(sys.executable).absolute() if settings.comfyui else state_directory() / "python/bin/python"
        ))
        return dict(config, pip_index=redact_url(settings.pip_index),
                    https_enabled=settings.https_enabled, https_port=settings.https_port)

    def storage(self):
        settings = self.settings
        paths = (
            ("data", "Studio data", settings.data),
            ("comfyui", "ComfyUI models", settings.comfyui / "models" if settings.comfyui else None),
            ("audio_cpp", "audio.cpp", settings.audio_root),
            ("audio_tools", "SoulX and AuK", settings.audio_tools),
        )
        result = []
        for key, label, path in paths:
            free, writable = None, False
            if path:
                try:
                    volume = volume_for(path)
                    free = shutil.disk_usage(volume).free
                    writable = volume.is_dir() and os.access(volume, os.W_OK | os.X_OK)
                except OSError:
                    pass
            result.append({"id": key, "label": label, "path": str(path) if path else None,
                           "free": free, "writable": writable})
        return result

    def view(self, *, admin=False):
        settings = self.settings
        defaults = replace(settings, audio_cpp_dir=None, audio_tools_dir=None)
        runtimes = []
        if self.models is not None:
            for key, label in ((AUDIO_RUNTIME_BUNDLE, "audio.cpp runtime"), (SOULX, "SoulX-Singer-SVC"), (AUK, "AuK-Flash")):
                info = self.models.view(key, probe=False)
                runtimes.append({"id": key, "label": label, "status": info["status"],
                                 "path": info["runtime"], "message": info["message"], "files": info["files"]})
        native = getattr(self.worker.engine, "audio_cpp", None)
        issue = self.boot_issue or "The inference runtime could not start. Check the dependencies below."
        return {
            "setup_required": self.setup_required,
            "issue": issue if self.setup_required else None,
            "backend": settings.backend,
            "cloud_model": settings.cloud_model if settings.is_cloud else None,
            "state": self.worker.state, "restarting": self.restarting, "admin": admin,
            "configuration": self.configuration(), "storage": self.storage(),
            "default_paths": {"audio_cpp_dir": str(defaults.audio_root), "audio_tools_dir": str(defaults.audio_tools)},
            "managed_paths": {"comfyui": str(state_directory() / "ComfyUI"),
                              "python": str(state_directory() / "python/bin/python")},
            "checks": [] if settings.is_cloud else [
                {"id": key, "label": label, "action": action, **self.checks.get(key, {"status": "unknown"})}
                for key, (label, action) in CHECKS.items()
            ],
            "gpu": None if settings.is_cloud else self.gpu,
            "checking": self.check_task is not None and not self.check_task.done(),
            "diagnostics_error": self.diagnostics_error,
            "can_install": False if settings.is_cloud else self.supported_host,
            "audio_runtime_running": bool(native and native.status.get("running")),
            "ffmpeg": ffmpeg_path(),
            "runtimes": runtimes, "installation": self.installation, "tls_error": self.tls_error,
            "log": list(self.install_log) if admin else [],
            "http_port": settings.port,
        }

    def apply(self, values):
        if not isinstance(values, dict) or set(values) != set(EDITABLE):
            raise ValueError("Send all configuration fields shown on the Environment page.")
        config = parse_paths(values)
        data = Path(config["data"])
        volume = volume_for(data)
        if not volume.is_dir() or not os.access(volume, os.W_OK | os.X_OK):
            raise ValueError("The service account needs write access to the Studio data directory.")
        if data.resolve() != self.settings.data and self.worker.store.queued_ids():
            raise ValueError("Finish or cancel queued jobs before changing the data directory.")
        url = values["pip_index"]
        if not isinstance(url, str) or len(url) > 2048:
            raise ValueError("Enter a valid PyPI mirror URL.")
        url = url.strip()
        if url and url != self.settings.pip_index:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or redact_url(url) != url:
                raise ValueError("Enter an HTTPS PyPI mirror URL without credentials or query parameters.")
        if not url and not redact_url(self.settings.pip_index):
            url = self.settings.pip_index
        port, enabled = values["https_port"], values["https_enabled"]
        if type(enabled) is not bool or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Enter a valid HTTPS port.")
        if enabled and port == self.settings.port:
            raise ValueError("HTTPS must use a different port from HTTP.")
        config.update(pip_index=url, https_port=port, https_enabled=enabled)
        save_config(config)
        self.restart()

    def restart(self):
        self.restarting = True
        asyncio.get_running_loop().call_later(0.3, self.stop.set)

    def installer_environment(self):
        env = {**os.environ, "H3_MANAGED_SETUP": "1",
               "H3_COMFYUI": str(self.settings.comfyui or ""),
               "H3_PYTHON": self.configuration()["python"],
               "H3_BUILD_DIR": str(state_directory() / "build"),
               "PIP_INDEX_URL": self.settings.pip_index}
        return env

    def check(self, *, force=False):
        if self.check_task is not None and not self.check_task.done():
            return
        if force or self.check_task is None:
            self.check_task = asyncio.create_task(self._detect())

    async def _probe(self, command, timeout):
        try:
            process = await asyncio.create_subprocess_exec(
                *command, cwd=INSTALLER.parent, env=self.installer_environment(), start_new_session=True,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            return ""
        try:
            output, _ = await asyncio.wait_for(process.communicate(), timeout)
            return output.decode(errors="replace")
        except asyncio.TimeoutError:
            await self._stop_process(process)
            return ""
        except asyncio.CancelledError:
            await self._stop_process(process)
            raise

    async def _detect(self):
        self.diagnostics_error = None
        gpu, report = await asyncio.gather(
            self._probe(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"], 4),
            self._probe(["bash", str(INSTALLER), "--report", "--only", *CHECKS], 45),
        )
        self.gpu = gpu.strip().splitlines()
        checks = {}
        for line in report.splitlines():
            key, *fields = line.split("\t", 2)
            if key in CHECKS and fields:
                checks[key] = {"status": fields[0], "detail": fields[1] if len(fields) > 1 else None}
        self.checks = checks
        if not checks:
            self.diagnostics_error = "The environment check did not complete. Retry the check."

    def install(self, target, source=DEFAULT_HF_SOURCE):
        if not self.supported_host:
            raise ValueError("Automatic installation is available on the Linux x86-64 GPU host.")
        if target in (AUDIO_RUNTIME_BUNDLE, SOULX, AUK):
            self.models.prepare(target, source)
            return
        if target not in INSTALL_STEPS:
            raise ValueError("Unknown environment installation.")
        if not self.settings.comfyui:
            raise ValueError("Save a ComfyUI directory first.")
        if target == "kitchen" and self.worker.state != "ready":
            raise ValueError("Prepare the core runtime before applying CUDA optimizations.")
        if target == "turbo" and not (self.settings.comfyui / "main.py").is_file():
            raise ValueError("Install ComfyUI before installing its custom node.")
        self.installation = {"id": target, "status": "installing"}
        self.install_log.clear()
        self.install_task = asyncio.create_task(self._install(target))

    async def _install(self, target):
        process = None
        try:
            process = await asyncio.create_subprocess_exec(
                "bash", str(INSTALLER), "--only", *INSTALL_STEPS[target],
                cwd=INSTALLER.parent, env=self.installer_environment(), start_new_session=True,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT, limit=1 << 20,
            )
            async for line in process.stdout:
                text = line.decode(errors="replace").rstrip()
                for secret in (os.environ.get("HF_TOKEN"), self.settings.pip_index):
                    if secret and (secret == os.environ.get("HF_TOKEN") or redact_url(secret) != secret):
                        text = text.replace(secret, "[redacted]")
                self.install_log.append(text)
            if await process.wait():
                raise RuntimeError("Installation failed. See the installer log.")
        except asyncio.CancelledError:
            if process is not None:
                await self._stop_process(process)
            raise
        except (OSError, ValueError, RuntimeError) as exc:
            if process is not None:
                await self._stop_process(process)
            self.installation.update(status="failed", message=str(exc))
        else:
            self.installation["status"] = "ready"
            if target in ("core", "kitchen"):
                self.restart()
        finally:
            if not self.restarting:
                self.check(force=True)

    @staticmethod
    async def _stop_process(process):
        if process.returncode is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
            await asyncio.wait_for(process.communicate(), 3)
        except asyncio.TimeoutError:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.communicate()
        except ProcessLookupError:
            await process.wait()

    async def close(self):
        for task in (self.check_task, self.install_task):
            if task is not None and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
