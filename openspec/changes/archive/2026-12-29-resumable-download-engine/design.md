# Design

## Context

Consumes `StreamRef` and `ResolvedStream` from `backend-provider-interface`.

## Decisions

- Use `httpx` streaming (`client.stream("GET", ...)`) with explicit `Range` headers and `chunk_size = 64 KiB` so both progress reporting and clean `KeyboardInterrupt` pausing stay responsive.
- Sidecar path is `<target_path>.ytdl.json` and partial file is `<target_path>.part`. Remove sidecar after atomic `os.replace(part_path, target_path)` succeeds.
- Parse `Content-Range: bytes start-end/total` to verify total size before appending to `.part`.
- Add `max_url_refreshes = 2` to prevent infinite loops on permanent `403` errors.
