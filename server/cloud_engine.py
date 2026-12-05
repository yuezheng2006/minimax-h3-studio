"""Cloud-backed MiniMax Video V2 engine (no local ComfyUI / GPU)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from cloud_client import CloudAPIError, MiniMaxCloudClient
from engine_errors import Canceled
from model_catalog import model_info

log = logging.getLogger("h3.cloud")

UNSUPPORTED = (
    "Cloud backend currently supports video generation only "
    "(t2v / i2v / fl2v / r2v). Picture, music, 3D, speech, ASR, upscale "
    "and audio tools still need the local ComfyUI backend."
)


class _CloudMemory:
    def __init__(self):
        self.task = None
        self.status = {"backend": "cloud"}

    def reset(self):
        self.task = None
        self.status = {"backend": "cloud"}

    def observe(self):
        return dict(self.status)

    def prepare(self, task):
        self.task = task
        self.status = {"backend": "cloud", "task": list(task) if task else None}

    def recover(self):
        self.reset()
        return dict(self.status)


class CloudEngine:
    """Duck-typed replacement for H3Engine used by the job worker."""

    def __init__(self, settings):
        self.settings = settings
        self.client = MiniMaxCloudClient(
            settings.cloud_api_key,
            base_url=settings.cloud_base_url,
            timeout=settings.cloud_timeout,
        )
        self.memory = _CloudMemory()
        self.audio_cpp = None
        self.family = "cloud"
        self.unet = settings.cloud_model
        self.mm = None
        self._cancel = False
        self._picture_model = self._picture_models = None
        self._music = self._relayvsr = self._pixal = None

    def bootstrap(self):
        """No process-level ComfyUI setup in cloud mode."""
        return None

    def load(self):
        # Probe auth lightly by relying on key presence; real calls happen per job.
        if not self.settings.cloud_api_key:
            raise ValueError("H3_CLOUD_API_KEY (or MINIMAX_API_KEY) is required for cloud backend")
        log.info(
            "cloud engine ready model=%s base=%s",
            self.settings.cloud_model,
            self.settings.cloud_base_url,
        )

    def cancel(self):
        self._cancel = True

    def _check(self):
        if self._cancel:
            raise Canceled()

    def _prepare_task(self, task):
        self._cancel = False
        self.memory.prepare(task)
        self._check()

    def unload(self):
        return {"unloaded": True, "backend": "cloud"}

    # MiniMax Video V2 accepts only these ratios (CN/global docs).
    _ALLOWED_RATIOS = (
        ("16:9", 16 / 9),
        ("4:3", 4 / 3),
        ("1:1", 1.0),
        ("3:4", 3 / 4),
        ("9:16", 9 / 16),
        ("21:9", 21 / 9),
    )

    @classmethod
    def _ratio(cls, width, height):
        if not width or not height:
            return "16:9"
        value = int(width) / int(height)
        return min(cls._ALLOWED_RATIOS, key=lambda item: abs(item[1] - value))[0]

    @staticmethod
    def _resolution(width, height):
        pixels = int(width or 0) * int(height or 0)
        if pixels >= 1920 * 1080:
            return "2K"
        if pixels >= 960 * 544:
            return "768P"
        return "480P"

    @staticmethod
    def _duration(seconds):
        value = int(round(float(seconds)))
        return max(4, min(15, value))

    def _upload(self, path):
        self._check()
        return self.client.upload(path)

    def _thumb(self, video_path, thumb_path):
        if not thumb_path:
            return
        thumb_path = Path(thumb_path)
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return
        try:
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(video_path),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "3",
                    str(thumb_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            log.warning("could not write cloud job thumbnail with ffmpeg")

    def generate(
        self,
        *,
        lora,
        prompt,
        width,
        height,
        duration,
        seed,
        lora_strength=1.0,
        sampler=None,
        steps=None,
        image_path=None,
        last_image_path=None,
        ref_paths=(),
        ref_video_paths=(),
        audio_path=None,
        audio_start=0.0,
        video_path,
        thumb_path,
        on_progress,
    ):
        del audio_start  # Cloud Video V2 uses whole reference audio clips, not start offsets.
        self._prepare_task(("cloud-video", self.settings.cloud_model))
        if on_progress:
            on_progress("uploading", 0.02)

        content = [{"type": "text", "text": prompt}]
        refs = [Path(p) for p in (ref_paths or ()) if p]
        ref_videos = [Path(p) for p in (ref_video_paths or ()) if p]
        first = Path(image_path) if image_path else None
        last = Path(last_image_path) if last_image_path else None
        guide = Path(audio_path) if audio_path else None

        if refs or ref_videos or (guide and not first and not last):
            for path in refs:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": self._upload(path)},
                        "role": "reference_image",
                    }
                )
            for path in ref_videos:
                content.append(
                    {
                        "type": "video_url",
                        "video_url": {"url": self._upload(path)},
                        "role": "reference_video",
                    }
                )
            if guide and guide.is_file():
                content.append(
                    {
                        "type": "audio_url",
                        "audio_url": {"url": self._upload(guide)},
                        "role": "reference_audio",
                    }
                )
        else:
            if first and first.is_file():
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": self._upload(first)},
                        "role": "first_frame",
                    }
                )
            if last and last.is_file():
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": self._upload(last)},
                        "role": "last_frame",
                    }
                )
            if guide and guide.is_file():
                # Guide audio without keyframes is treated as reference audio.
                content.append(
                    {
                        "type": "audio_url",
                        "audio_url": {"url": self._upload(guide)},
                        "role": "reference_audio",
                    }
                )

        body = {
            "model": self.settings.cloud_model,
            "content": content,
            "resolution": self._resolution(width, height),
            "duration": self._duration(duration),
            "ratio": self._ratio(width, height),
            "generate_audio": True,
        }
        if seed is not None:
            # Best-effort: platforms that accept seed will use it; others ignore unknown fields.
            body["seed"] = int(seed) % (2**31)

        if on_progress:
            on_progress("queued", 0.08)
        task_id = self.client.create_video(body)
        task = self.client.wait_video(task_id, on_progress=on_progress, check=self._check)
        url = ((task.get("content") or {}) if isinstance(task.get("content"), dict) else {}).get("url")
        if not url:
            raise CloudAPIError("succeeded task missing content.url", body=task)
        self.client.download(url, video_path)
        self._thumb(video_path, thumb_path)
        if on_progress:
            on_progress("done", 1.0)

        out_duration = task.get("duration") or self._duration(duration)
        frames = int(round(float(out_duration) * 24))
        return {
            "frames": frames,
            "steps": steps,
            "timings": {"cloud_task_id": task_id},
            "models": {
                **model_info(lora, lora_strength, sampler, steps),
                "backend": "cloud",
                "cloud_model": self.settings.cloud_model,
                "cloud_task_id": task_id,
                "cloud_resolution": task.get("resolution") or body["resolution"],
            },
        }

    def generate_image(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def generate_music(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def relayvsr_video(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def generate_3d(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def speech_task(self, model, options):
        return ("cloud-unsupported", model)

    def generate_speech(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def transcribe(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def dictate(self, **_kwargs):
        raise ValueError(UNSUPPORTED)

    def process_audio(self, *_args, **_kwargs):
        raise ValueError(UNSUPPORTED)
