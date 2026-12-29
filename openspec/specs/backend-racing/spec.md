# backend-racing Specification

## Purpose

Races configured backends concurrently using bounded probes to select the fastest resumable source and automatically fails over to the next-ranked backend if the winner fails mid-download.

## Requirements

### Requirement: Bounded parallel backend speed racing
The system SHALL probe enabled backends concurrently within a configured timeout and measure throughput using a strictly bounded HTTP `Range` slice (default 256 KiB) rather than downloading full media streams.

#### Scenario: Race ranks fastest resumable backend first
- **WHEN** multiple backends are raced with different speeds, Range support, and failure states
- **THEN** available resumable backends outrank unavailable or non-resumable backends, sorted by highest measured throughput and lowest TTFB

#### Scenario: Throughput probe bounds transferred bytes
- **WHEN** `probe_range_speed` executes against a stream URL
- **THEN** it sends `Range: bytes=0-<probe_bytes - 1>` and stops reading once `probe_bytes` are received

### Requirement: Automatic mid-download failover
The system SHALL fall back to the next-ranked healthy backend when the winning backend fails with a backend error, HTTP error, timeout, or expired URL mid-download, preserving `.part` progress whenever possible.

#### Scenario: Winner fails and runner-up completes download
- **WHEN** the top-ranked backend raises a failure during download
- **THEN** `download_with_fallback` notifies the fallback callback and completes the download using the next-ranked backend
