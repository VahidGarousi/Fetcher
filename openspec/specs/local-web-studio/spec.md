# local-web-studio Specification

## Purpose

Delivers a polished, localhost-only browser application with Light & Dark themes so everyday users can fetch, filter, download, resume, and merge YouTube videos and MP3s effortlessly in Firefox or Chrome.

## Requirements

### Requirement: Localhost-only Web Studio with Light and Dark themes
The system SHALL serve a self-contained HTML/CSS/JS web interface bound strictly to `127.0.0.1` featuring an explicit Light/Dark theme toggle (defaulting to system preference and persisted locally), animated shimmer loading skeletons, video preview metadata, and side-by-side Video and Audio/MP3 selection.

#### Scenario: Root page serves self-contained Light/Dark UI
- **WHEN** a client requests `GET /`
- **THEN** the server responds with `200 OK`, `text/html`, and `X-Content-Type-Options: nosniff` containing theme toggle controls, sound filter pills, and download controls without external CDN dependencies

### Requirement: Sound filtering and redundant-audio skip via Web API
The system SHALL expose `POST /api/fetch` returning separated `video_formats`, `progressive_formats`, and `audio_formats` (or HTTP `401` with `auth_required: true` on `AuthRequiredError`), and `POST /api/download` skipping separate audio download whenever a progressive (`with sound`) video is chosen.

#### Scenario: Fetch returns auth_required when YouTube gates the request
- **WHEN** `POST /api/fetch` encounters `AuthRequiredError`
- **THEN** the server returns HTTP `401` with `{"auth_required": true, ...}` so the browser UI opens the Sign-In modal automatically

#### Scenario: Downloading a progressive video fetches only one stream
- **WHEN** `POST /api/download` receives a `progressive` video format ID
- **THEN** the background job downloads only that single video stream, marks audio status as `Included`, and never downloads a duplicate audio stream

### Requirement: Auth, history, and folder management API
The system SHALL expose `/api/state`, `/api/jobs`, `/api/auth`, `/api/resume`, and `/api/open-folder` without ever returning raw cookie file contents.

#### Scenario: State endpoint omits cookie contents
- **WHEN** a client requests `GET /api/state` while `cookies_file` is configured
- **THEN** the response reports the filename/presence metadata and never leaks the file contents
