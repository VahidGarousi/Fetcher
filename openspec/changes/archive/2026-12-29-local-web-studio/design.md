# Design

## Decisions

- Use Python stdlib `ThreadingHTTPServer` bound strictly to `127.0.0.1` so zero extra frameworks, npm tooling, or build steps are required.
- Keep HTML, CSS, and vanilla JS cleanly encapsulated in `src/ytdl/web_ui.py` with CSS custom properties for polished Light & Dark themes and smooth GPU-friendly shimmer keyframes.
- Store resolved `VideoInfo` objects briefly in server memory keyed by video URL so `POST /api/download` doesn't need to re-scrape YouTube after the user clicks Download.
- Run downloads in background threads via `ThreadPoolExecutor(max_workers=2)` (concurrent Video + Audio) and expose live job state through `GET /api/jobs` (polled every 300ms only while a job is active).
- Allow `ytdl web --browser firefox|chrome|chromium|brave` to launch a specific browser directly (falling back to `webbrowser.open`).
