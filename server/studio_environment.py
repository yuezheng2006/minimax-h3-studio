"""Read-only storage status and startup readiness for Studio's container."""

import logging
import os
import shutil

from audio_tools_catalog import AUK, SOULX

log = logging.getLogger("h3.setup")


def storage_entry(key, label, path, *, file=False):
    path = path.resolve()
    exists = path.is_file() if file else path.is_dir()
    directory = path.parent if file else path
    try:
        size = path.stat().st_size if file and exists else None
        free = shutil.disk_usage(directory).free if directory.is_dir() else None
    except OSError:
        size, free = None, None
    writable = exists and os.access(directory, os.W_OK | os.X_OK)
    if file:
        writable = writable and os.access(path, os.W_OK)
    return {
        "id": key, "label": label, "path": str(path), "exists": exists,
        "writable": writable, "free": free, "size": size,
    }


class StudioEnvironment:
    def __init__(self, settings, worker, boot_issue=None):
        self.settings = settings
        self.worker = worker
        self.boot_issue = boot_issue
        self.tls_error = None
        if not self.boot_issue:
            if settings.is_cloud:
                if not settings.cloud_api_key:
                    self.boot_issue = "Set H3_CLOUD_API_KEY or MINIMAX_API_KEY for the cloud backend."
            elif not (settings.comfyui and (settings.comfyui / "main.py").is_file()):
                self.boot_issue = "ComfyUI is missing from the Studio image. Rebuild the container."
        if self.boot_issue:
            worker.state = "setup"

    @property
    def setup_required(self):
        return self.worker.state == "setup" or (
            self.worker.state == "error" and self.worker.loaded_at is None
        )

    def start_worker(self):
        if self.boot_issue:
            return
        try:
            self.worker.engine.bootstrap()
        except (Exception, SystemExit):
            log.exception("Studio backend initialization failed")
            self.boot_issue = (
                "The cloud backend could not start. Check the server logs."
                if self.settings.is_cloud
                else "The GPU runtime could not start. Check the container's GPU access and logs."
            )
            self.worker.state = "setup"
        else:
            self.worker.start()

    def view(self):
        settings = self.settings
        storage = [
            storage_entry("data", "Studio data", settings.data),
            storage_entry("sqlite", "SQLite database", settings.database, file=True),
        ]
        if settings.comfyui:
            storage.append(storage_entry("comfyui", "ComfyUI models", settings.comfyui / "models"))
        storage.extend((
            storage_entry("audio_cpp", "audio.cpp models", settings.audio_root / "models"),
            storage_entry("soulx", "SoulX-Singer-SVC models", (settings.audio_tools / SOULX / "weights").resolve().parent),
            storage_entry("auk", "AuK-Flash models", (settings.audio_tools / AUK / "weights").resolve().parent),
        ))
        return {
            "setup_required": self.setup_required,
            "state": self.worker.state,
            "backend": settings.backend,
            "cloud_model": settings.cloud_model if settings.is_cloud else None,
            "issue": (
                self.boot_issue or "The GPU runtime could not start. Check the container logs."
            ) if self.setup_required else None,
            "storage": storage,
            "tls_error": self.tls_error,
        }
