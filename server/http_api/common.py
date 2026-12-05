"""Shared HTTP error responses."""

from aiohttp import web
from model_provision import job_bundle


def bad_request(message):
    return web.json_response({"error": message}, status=400)


def check_models(request, **job):
    settings = request.app.get("settings")
    if settings is not None and getattr(settings, "is_cloud", False):
        return
    manager = request.app["models"]
    if manager is not None and (key := job_bundle(job)):
        manager.require(key)


def model_required(exc):
    return web.json_response({"error": str(exc), "model_id": exc.key, "models_url": f"/models#{exc.key}"}, status=409)
