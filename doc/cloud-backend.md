# Cloud backend (MiniMax Video V2)

Feature branch: `feature/cloud-api-backend`.

Studio can run without a local NVIDIA GPU by sending **video** jobs to the MiniMax Video V2 HTTP API. Picture, music, 3D, speech, ASR, upscale and audio tools are still local-only in this first slice.

## Enable

```bash
cp .env.example .env
# edit:
H3_BACKEND=cloud
H3_CLOUD_API_KEY=...          # or MINIMAX_API_KEY
# optional:
# H3_CLOUD_BASE_URL=https://api.minimax.io
# H3_CLOUD_MODEL=MiniMax-H3   # Highspeed / Lite / Max / ...
# H3_CLOUD_TIMEOUT=1800

npm --prefix web ci && npm --prefix web run build
scripts/bootstrap.sh
```

Open `http://127.0.0.1:8190`. With a valid API key, Environment skips ComfyUI checks and the worker becomes `ready`. Submit text / image / reference video jobs as usual; Studio uploads media via `/v1/files/upload`, creates `/v2/video_generation`, polls `/v2/query/video_generation/{task_id}`, then downloads the MP4 into the local history.

## Mapping notes

- Studio resolutions map to cloud `480P` / `768P` / `2K` by pixel area.
- Duration is rounded and clamped to 4–15 seconds (API contract).
- Local LoRA / sampler / step fields are accepted for UI compatibility but the cloud `H3_CLOUD_MODEL` performs sampling.
- Guide audio without keyframes is sent as `reference_audio`.

## Next slices

- Surface cloud model choice in the UI
- Image / TTS cloud adapters where MiniMax exposes them
- Cost / usage display from task `usage`
- China-region base URL presets (`api.minimaxi.com` if applicable to your account)
