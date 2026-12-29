# resumable-downloads Specification

## Purpose

Enables reliable resumable media downloads using HTTP `Range` requests, `.part` files, and sidecar state metadata that survive interruptions and expired signed URLs without corrupting output files.

## Requirements

### Requirement: Byte-offset resume with sidecar state
The system SHALL stream downloads into a `.part` file accompanied by a `.ytdl.json` sidecar recording the source URL, stream fingerprint, expected total size, ETag, downloaded byte offset, and status, and SHALL resume from the existing offset on subsequent runs.

#### Scenario: Interrupted download resumes from recorded byte offset
- **WHEN** a download stops mid-transfer and is invoked again with the same target path and stream fingerprint
- **THEN** the downloader sends `Range: bytes=<offset>-`, appends only the remaining bytes, atomically renames `.part` to the target path, and produces byte-identical output

### Requirement: Expired URL refresh with integrity guard
The system SHALL invoke the configured URL refresh callback on HTTP `403` or `410` responses, verify remote size/ETag compatibility before appending to an existing `.part` file, and safely restart from byte `0` if the remote resource changed.

#### Scenario: Expired URL refreshes and completes without re-downloading
- **WHEN** an initial resume request returns `403` and the refresh callback supplies a valid URL matching the previous size and ETag
- **THEN** the downloader retries from the existing byte offset and completes cleanly

#### Scenario: Remote content mismatch triggers safe restart
- **WHEN** a refreshed URL returns a different total size or ETag than the sidecar state
- **THEN** the downloader discards the stale partial bytes and downloads cleanly from byte `0`

### Requirement: Range-ignoring server protection
The system SHALL protect partial files when a server ignores a `Range` header and returns `200 OK`.

#### Scenario: Server ignores Range header
- **WHEN** a download requests `Range: bytes=<offset>-` with `offset > 0` and the server responds with `200 OK`
- **THEN** the downloader truncates the `.part` file and writes the full fresh response from byte `0` without duplicating bytes
