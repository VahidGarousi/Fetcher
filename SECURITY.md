# Security Policy

## Supported Versions

Only the latest commit on `main` is actively maintained.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately using GitHub Security Advisories (**Security → Report a vulnerability**) on this repository, with:
- A clear description of the issue and potential impact
- Steps to reproduce or a minimal proof of concept
- Affected OS / Python / `ytdl` version

## Security Model & Privacy Notes

- **Localhost-only Web Studio:** `ytdl web` binds strictly to `127.0.0.1` and sets `X-Content-Type-Options: nosniff` and `Cache-Control: no-store` on API responses.
- **No external CDNs:** The Web Studio UI is self-contained with zero third-party script or stylesheet requests.
- **Cookie handling:** `cookies.txt` paths are stored in your local config (`~/.config/ytdl/config.toml`), and `/api/state` exposes only the filename (`cookies_file_name`) and boolean status (`has_cookies_file`) — never the cookie contents.
- **User responsibility:** Never commit or share `cookies.txt` files, browser session tokens, or `~/.config/ytdl/config.toml`.
