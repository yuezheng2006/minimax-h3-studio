"""Cloud Video V2 backend unit tests (no network)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from aiohttp import FormData
from PIL import Image

from api_support import APIAppTestCase
from cloud_client import CloudAPIError, MiniMaxCloudClient
from cloud_engine import CloudEngine
from server_settings import ServerSettings


class MiniMaxCloudClientTests(unittest.TestCase):
    def test_create_and_wait_downloads_result(self):
        client = MiniMaxCloudClient("test-key", base_url="https://example.test")
        responses = [
            {"task_id": "t1"},
            {"task": {"status": "running"}},
            {
                "task": {
                    "status": "succeeded",
                    "duration": 5,
                    "resolution": "768P",
                    "content": {"url": "https://cdn.example/out.mp4"},
                }
            },
        ]

        def fake_request(method, path, **kwargs):
            return responses.pop(0)

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "out.mp4"
            with patch.object(client, "_request", side_effect=fake_request), patch.object(
                client, "download", side_effect=lambda url, path: Path(path).write_bytes(b"mp4") or Path(path)
            ):
                task_id = client.create_video({"model": "MiniMax-H3", "content": [{"type": "text", "text": "hi"}]})
                self.assertEqual(task_id, "t1")
                task = client.wait_video(task_id, poll_interval=0)
                self.assertEqual(task["status"], "succeeded")
                client.download(task["content"]["url"], dest)
            self.assertEqual(dest.read_bytes(), b"mp4")

    def test_failed_task_raises(self):
        client = MiniMaxCloudClient("test-key")
        with patch.object(
            client,
            "query_video",
            return_value={"status": "failed", "error": {"message": "sensitive"}},
        ):
            with self.assertRaisesRegex(CloudAPIError, "sensitive"):
                client.wait_video("t1", poll_interval=0)


class CloudEngineTests(unittest.TestCase):
    def test_text_to_video_builds_payload_and_writes_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = ServerSettings(
                comfyui=None,
                data=root,
                web_dist=root,
                backend="cloud",
                cloud_api_key="k",
                cloud_model="MiniMax-H3",
            )
            engine = CloudEngine(settings)
            client = Mock()
            client.upload.side_effect = AssertionError("t2v should not upload")
            client.create_video.return_value = "task-9"
            client.wait_video.return_value = {
                "status": "succeeded",
                "duration": 5,
                "resolution": "768P",
                "content": {"url": "https://cdn.example/a.mp4"},
            }
            client.download.side_effect = lambda url, path: Path(path).write_bytes(b"video")
            engine.client = client
            video = root / "out.mp4"
            thumb = root / "out.jpg"
            result = engine.generate(
                lora="larryvrh-v4-sparse",
                prompt="A fisherman at sunrise",
                width=960,
                height=544,
                duration=5,
                seed=42,
                video_path=video,
                thumb_path=thumb,
                on_progress=lambda stage, frac: None,
            )
            body = client.create_video.call_args.args[0]
            self.assertEqual(body["model"], "MiniMax-H3")
            self.assertEqual(body["content"], [{"type": "text", "text": "A fisherman at sunrise"}])
            self.assertEqual(body["resolution"], "768P")
            self.assertEqual(body["duration"], 5)
            self.assertEqual(video.read_bytes(), b"video")
            self.assertEqual(result["models"]["cloud_task_id"], "task-9")
            self.assertEqual(result["models"]["backend"], "cloud")
            self.assertEqual(CloudEngine._ratio(960, 544), "16:9")

    def test_image_to_video_uploads_first_frame(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "first.png"
            Image.new("RGB", (64, 48), (10, 20, 30)).save(image)
            settings = ServerSettings(
                comfyui=None,
                data=root,
                web_dist=root,
                backend="cloud",
                cloud_api_key="k",
            )
            engine = CloudEngine(settings)
            client = Mock()
            client.upload.return_value = "mm_file://11"
            client.create_video.return_value = "task-i2v"
            client.wait_video.return_value = {
                "status": "succeeded",
                "duration": 5,
                "content": {"url": "https://cdn.example/b.mp4"},
            }
            client.download.side_effect = lambda url, path: Path(path).write_bytes(b"v")
            engine.client = client
            engine.generate(
                lora="larryvrh-v4",
                prompt="animate",
                width=960,
                height=544,
                duration=5,
                seed=1,
                image_path=image,
                video_path=root / "out.mp4",
                thumb_path=root / "out.jpg",
                on_progress=lambda *_: None,
            )
            body = client.create_video.call_args.args[0]
            self.assertEqual(body["content"][1]["role"], "first_frame")
            self.assertEqual(body["content"][1]["image_url"]["url"], "mm_file://11")


class CloudAPIAppTests(APIAppTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.settings = ServerSettings(
            comfyui=None,
            data=Path(self.temp.name),
            web_dist=Path(self.temp.name) / "web",
            backend="cloud",
            cloud_api_key="test-key",
            cloud_model="MiniMax-H3-Lite",
        )
        import app as server

        app = server.make_app(self.settings, start_worker=False)
        self.store, self.worker = app["store"], app["worker"]
        self.worker.state = "ready"
        self.assertIsInstance(self.worker.engine, CloudEngine)
        self.assertIsNone(app["models"])
        from aiohttp.test_utils import TestClient, TestServer

        self.client = TestClient(TestServer(app))
        await self.client.start_server()

    async def test_health_reports_cloud_backend(self):
        response = await self.client.get("/api/health")
        body = await response.json()
        self.assertEqual(response.status, 200)
        self.assertEqual(body["backend"], "cloud")
        self.assertEqual(body["unet"], "MiniMax-H3-Lite")

    async def test_video_job_skips_local_model_requirement(self):
        form = FormData()
        form.add_field("kind", "video")
        form.add_field("prompt", "clouds over the ocean")
        form.add_field("resolution", "768p")
        form.add_field("duration", "5")
        form.add_field("seed", "7")
        response = await self.client.post("/api/jobs", data=form)
        self.assertEqual(response.status, 201, await response.text())
        job = await response.json()
        self.assertEqual(job["mode"], "t2v")
        self.assertEqual(job["status"], "queued")


if __name__ == "__main__":
    unittest.main()
