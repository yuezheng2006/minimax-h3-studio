"""MiniMax Video V2 HTTP client (upload, create, poll, download)."""

from __future__ import annotations

import json
import logging
import mimetypes
import time
from pathlib import Path
from urllib import error, request

log = logging.getLogger("h3.cloud")

DEFAULT_BASE_URL = "https://api.minimax.io"
POLL_INTERVAL_SEC = 2.0
DEFAULT_TIMEOUT_SEC = 1800


class CloudAPIError(RuntimeError):
    def __init__(self, message, *, status=None, body=None):
        super().__init__(message)
        self.status = status
        self.body = body


class MiniMaxCloudClient:
    def __init__(self, api_key, *, base_url=DEFAULT_BASE_URL, timeout=DEFAULT_TIMEOUT_SEC):
        if not api_key or not str(api_key).strip():
            raise ValueError("MiniMax API key is required (set H3_CLOUD_API_KEY or MINIMAX_API_KEY)")
        self.api_key = str(api_key).strip()
        self.base_url = str(base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = int(timeout)

    def _headers(self, *, json_body=False):
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    def _request(self, method, path, *, data=None, headers=None, timeout=None):
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        req = request.Request(url, data=data, headers=headers or {}, method=method)
        try:
            with request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read()
                if not raw:
                    return {}
                try:
                    return json.loads(raw.decode("utf-8"))
                except json.JSONDecodeError:
                    return {"raw": raw}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
            except json.JSONDecodeError:
                parsed = body
            message = body
            if isinstance(parsed, dict):
                detail = parsed.get("error") or parsed.get("base_resp") or parsed
                message = detail.get("message") if isinstance(detail, dict) else str(detail)
            raise CloudAPIError(message or f"HTTP {exc.code}", status=exc.code, body=parsed) from exc
        except error.URLError as exc:
            raise CloudAPIError(f"network error: {exc.reason}") from exc

    def upload(self, path, *, purpose="video_generation_input"):
        path = Path(path)
        boundary = f"----h3cloud{int(time.time() * 1000)}"
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        body = bytearray()
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(f'Content-Disposition: form-data; name="purpose"\r\n\r\n{purpose}\r\n'.encode())
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(
            f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'.encode()
        )
        body.extend(f"Content-Type: {content_type}\r\n\r\n".encode())
        body.extend(path.read_bytes())
        body.extend(f"\r\n--{boundary}--\r\n".encode())
        headers = self._headers()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        payload = self._request("POST", "/v1/files/upload", data=bytes(body), headers=headers)
        file_obj = payload.get("file") or {}
        file_id = file_obj.get("file_id")
        base = payload.get("base_resp") or {}
        if base.get("status_code") not in (None, 0):
            raise CloudAPIError(base.get("status_msg") or "upload failed", body=payload)
        if file_id is None:
            raise CloudAPIError("upload response missing file_id", body=payload)
        return f"mm_file://{file_id}"

    def create_video(self, body):
        payload = self._request(
            "POST",
            "/v2/video_generation",
            data=json.dumps(body).encode("utf-8"),
            headers=self._headers(json_body=True),
        )
        task_id = payload.get("task_id")
        if not task_id:
            raise CloudAPIError("create response missing task_id", body=payload)
        return str(task_id)

    def query_video(self, task_id):
        payload = self._request("GET", f"/v2/query/video_generation/{task_id}", headers=self._headers())
        task = payload.get("task") if isinstance(payload.get("task"), dict) else payload
        if not isinstance(task, dict) or "status" not in task:
            raise CloudAPIError("unexpected query response", body=payload)
        return task

    def wait_video(self, task_id, *, on_progress=None, check=None, poll_interval=POLL_INTERVAL_SEC):
        started = time.monotonic()
        while True:
            if check:
                check()
            if time.monotonic() - started > self.timeout:
                raise CloudAPIError(f"timed out waiting for task {task_id}")
            task = self.query_video(task_id)
            status = task.get("status")
            if on_progress:
                if status == "queued":
                    on_progress("queued", 0.05)
                elif status == "running":
                    on_progress("sampling", 0.55)
            if status == "succeeded":
                if on_progress:
                    on_progress("saving", 0.9)
                return task
            if status in ("failed", "cancelled"):
                err = task.get("error") or {}
                message = err.get("message") if isinstance(err, dict) else None
                raise CloudAPIError(message or f"cloud task {status}", body=task)
            time.sleep(poll_interval)

    def download(self, url, dest):
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = request.Request(url, method="GET")
        with request.urlopen(req, timeout=self.timeout) as resp, dest.open("wb") as out:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                out.write(chunk)
        return dest
