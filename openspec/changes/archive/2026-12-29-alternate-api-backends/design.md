# Design

## Context

Extends `BackendProvider` from `backend-provider-interface` and reuses `httpx`.

## Decisions

- Extract YouTube IDs centrally via `extract_youtube_video_id()` supporting `watch?v=`, `youtu.be/`, `/shorts/`, and `/embed/`.
- Use injectable `httpx.Client` (default timeout 8.0s) across Cobalt, Piped, and Invidious so unit tests run offline via `httpx.MockTransport`.
- Normalize HTTP status errors via a single shared helper (`raise_for_http_status`) inside `registry.py` (or `_http.py` / `registry.py`).
- Default external instance lists start empty or user-configurable so the CLI never silently hammers dead public community instances or leaks user URLs to third parties unasked.
