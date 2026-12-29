# ytdl — Easy YouTube Video & MP3 Downloader

Download YouTube videos in **high quality**, **MP3**, or **both at once** from a clean **Light & Dark browser app** opened right in Firefox or Chrome.

---

## Quick Guide (For Everyday Users — No Coding Needed)

### 1. Start the app
Open a terminal and run:

```bash
uv run ytdl
```

Your browser opens automatically! Want a specific browser?

```bash
uv run ytdl web --browser firefox
uv run ytdl web --browser chrome
```

Or open it with a video link already pasted:

```bash
uv run ytdl "https://www.youtube.com/watch?v=VIDEO_ID"
```

### 2. Download a video or MP3 (3 clicks)
1. **Paste a YouTube link** and click **Fetch Formats**.
2. Pick a **Video Quality** on the left:
   - Click **`With sound`** to see only videos that already include audio (no extra audio download needed!).
   - Click **`Video only`** for high-quality streams (1080p / 4K) that pair with an audio/MP3 track.
   - Click **Audio / MP3** on the right (320k / 192k / 128k MP3 or raw audio).
3. Choose **Merge video**, **Merge + MP3**, or **MP3 only**, and click **Download Now**.

Use the **🌙 Dark / ☀️ Light** button at the top right to switch themes anytime.

### 3. If YouTube asks you to sign in
Click **Sign In / Settings** in the top-right corner of the page:
- **Easiest:** click one of your installed browsers (e.g. **Use firefox** or **Use chrome**).
- **Or:** export `cookies.txt` using the browser extension link and paste its file path into **Use File**.
- **Or:** paste a Cobalt / Piped / Invidious instance URL if you prefer not to use cookies.

### 4. Where are my files?
Click **Open Downloads Folder** right inside the browser app, or change your save folder under **Sign In / Settings → Save Downloads To**. Interrupted downloads can be continued anytime from the **History & Resume** tab.

---

## Power-User CLI & Terminal Studio

Prefer the terminal? Everything still works there too:

```bash
uv run ytdl tui "URL"                                    # full-screen terminal UI
uv run ytdl download "URL" --quality 1080p --merge       # single merged video
uv run ytdl download "URL" --quality 1080p --separate    # merged video + standalone MP3
uv run ytdl download "URL" --mp3 --audio-bitrate 320     # MP3 only
uv run ytdl download "PLAYLIST_URL" --playlist-start 1 --playlist-end 5
uv run ytdl resume
uv run ytdl history
uv run ytdl auth
uv run ytdl config show
uv run ytdl doctor
```

## Developer Setup & Tests

```bash
uv sync
uv run pytest
```
