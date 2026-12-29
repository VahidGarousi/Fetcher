"""Full-screen Textual terminal GUI for ytdl (responsive single-step studio)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
import time

from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    LoadingIndicator,
    OptionList,
    ProgressBar,
    RadioButton,
    RadioSet,
    Static,
    TabbedContent,
    TabPane,
)
from textual.widgets.option_list import Option

from ytdl.auth import (
    COOKIES_GUIDE_URL,
    YOUTUBE_LOGIN_URL,
    detect_installed_browsers,
    open_url,
    validate_cookies_file,
)
from ytdl.backends import BackendProvider, build_backends
from ytdl.config import UserConfig, load_config, render_filename_stem, save_config
from ytdl.downloader import list_incomplete_states, resume_from_state
from ytdl.errors import AuthRequiredError, BackendError
from ytdl.history import HistoryStore
from ytdl.media import MediaMetadata, process_outputs
from ytdl.models import MediaFormat, ResolvedStream, VideoInfo
from ytdl.paths import resolve_paths
from ytdl.picker import (
    OutputMode,
    VideoFilter,
    filter_video_formats,
    format_bytes,
)
from ytdl.racer import download_with_fallback, race_backends

NO_VIDEO_KEY = "__none__"
NARROW_WIDTH_THRESHOLD = 92
PROGRESS_THROTTLE_SECONDS = 0.1
_SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
_SHIMMER_WIDTH = 28


def _shimmer_bar(tick: int, label: str) -> str:
    pos = (tick * 2) % _SHIMMER_WIDTH
    chars = []
    for idx in range(_SHIMMER_WIDTH):
        dist = min((idx - pos) % _SHIMMER_WIDTH, (pos - idx) % _SHIMMER_WIDTH)
        if dist == 0:
            chars.append("█")
        elif dist <= 2:
            chars.append("▓")
        elif dist <= 4:
            chars.append("▒")
        else:
            chars.append("░")
    return f"{''.join(chars)}  {label}"


@dataclass(frozen=True)
class AudioChoice:
    """Represents an audio stream choice or an explicit MP3 preset."""

    key: str
    fmt: MediaFormat | None
    mp3_bitrate_kbps: int
    force_mp3: bool = False


@dataclass(frozen=True)
class AuthSelection:
    """Outcome dismissed from ``AuthModal``."""

    cookies_from_browser: str | None = None
    cookies_file: str | None = None
    api_instance: tuple[str, str] | None = None  # ("cobalt"|"piped"|"invidious", url)
    clear_all: bool = False


def _format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "--:--"
    mins, secs = divmod(seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _auth_badge(config: UserConfig) -> str:
    if config.cookies_from_browser:
        return f"Auth: {config.cookies_from_browser}"
    if config.cookies_file:
        return f"Auth: {Path(config.cookies_file).name}"
    if config.cobalt_instances or config.piped_instances or config.invidious_instances:
        return "Auth: API"
    return "Sign In"


def _parse_api_instance(raw: str) -> tuple[str, str]:
    text = raw.strip()
    for prefix in ("cobalt:", "piped:", "invidious:"):
        if text.lower().startswith(prefix):
            url = text.split(":", 1)[1].strip()
            if not url.startswith(("http://", "https://")):
                raise ValueError("Instance URL must start with http:// or https://")
            return prefix[:-1], url
    if not text.startswith(("http://", "https://")):
        raise ValueError(
            "Enter https://... (optionally prefixed with cobalt:, piped:, or invidious:)."
        )
    lowered = text.lower()
    if "invidious" in lowered:
        return "invidious", text
    if "cobalt" in lowered:
        return "cobalt", text
    return "piped", text


class AuthModal(ModalScreen[AuthSelection | None]):
    """Responsive modal for browser cookies, cookies.txt, or an alternate API backend."""

    CSS = """
    AuthModal {
        align: center middle;
    }
    #auth-scroll {
        width: 92%;
        max-width: 74;
        height: auto;
        max-height: 92%;
        padding: 1 2;
        border: round $accent;
        background: $surface;
    }
    #auth-title {
        text-style: bold;
        color: $accent;
        margin-bottom: 1;
    }
    .auth-note {
        margin-bottom: 1;
        color: $text-muted;
    }
    .auth-row {
        height: auto;
        margin: 0 0 1 0;
    }
    .auth-row Button {
        margin-right: 1;
    }
    #auth-error {
        color: $error;
        height: auto;
    }
    """

    def __init__(
        self,
        *,
        reason: str = "",
        browsers: list[str] | None = None,
        current_cookies_file: str | None = None,
    ) -> None:
        super().__init__()
        self._reason = reason
        self._browsers = detect_installed_browsers() if browsers is None else browsers
        self._current_cookies_file = current_cookies_file or ""

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="auth-scroll"):
            yield Label("Sign In / Backend Setup", id="auth-title")
            if self._reason:
                yield Static(self._reason, classes="auth-note", markup=False)

            yield Label("1. Use a signed-in browser (no password needed):")
            with Horizontal(classes="auth-row", id="browser-buttons"):
                if self._browsers:
                    for browser in self._browsers[:4]:
                        yield Button(browser, id=f"browser-{browser}", variant="primary")
                else:
                    yield Static("No supported browsers detected on PATH.")

            yield Label("2. Or export cookies.txt after opening YouTube:")
            with Horizontal(classes="auth-row"):
                yield Button("Open YouTube", id="open-youtube")
                yield Button("Cookie Guide", id="open-guide")
            yield Input(
                value=self._current_cookies_file,
                placeholder="/path/to/cookies.txt",
                id="cookies-path-input",
            )
            with Horizontal(classes="auth-row"):
                yield Button("Use cookies.txt", id="save-cookies", variant="success")

            yield Label("3. Or no cookies: add a Cobalt / Piped / Invidious URL:")
            yield Input(
                placeholder="https://... (or cobalt:https://... / invidious:https://...)",
                id="api-instance-input",
            )
            yield Static("", id="auth-error", markup=False)
            with Horizontal(classes="auth-row"):
                yield Button("Use API URL", id="save-api", variant="success")
                yield Button("Clear Auth", id="clear-auth")
                yield Button("Cancel", id="cancel-auth", variant="error")

    @on(Button.Pressed)
    def handle_button(self, event: Button.Pressed) -> None:
        btn_id = event.button.id or ""
        if btn_id.startswith("browser-"):
            self.dismiss(AuthSelection(cookies_from_browser=btn_id.removeprefix("browser-")))
            return
        if btn_id == "open-youtube":
            open_url(YOUTUBE_LOGIN_URL)
            self.notify("Opened YouTube in your browser.")
            return
        if btn_id == "open-guide":
            open_url(COOKIES_GUIDE_URL)
            self.notify("Opened yt-dlp cookies guide.")
            return
        if btn_id == "save-cookies":
            raw_path = self.query_one("#cookies-path-input", Input).value
            try:
                resolved = validate_cookies_file(raw_path)
            except ValueError as exc:
                self.query_one("#auth-error", Static).update(str(exc))
                return
            self.dismiss(AuthSelection(cookies_file=str(resolved)))
            return
        if btn_id == "save-api":
            raw_url = self.query_one("#api-instance-input", Input).value
            try:
                parsed = _parse_api_instance(raw_url)
            except ValueError as exc:
                self.query_one("#auth-error", Static).update(str(exc))
                return
            self.dismiss(AuthSelection(api_instance=parsed))
            return
        if btn_id == "clear-auth":
            self.dismiss(AuthSelection(clear_all=True))
            return
        if btn_id == "cancel-auth":
            self.dismiss(None)


class YtdlApp(App[None]):
    """Responsive full-screen terminal downloader with single-step format selection."""

    TITLE = "ytdl"
    SUB_TITLE = "YouTube Downloader Studio"

    CSS = """
    Screen {
        background: $background;
    }
    #download-scroll {
        height: 1fr;
        padding: 0 1;
    }
    #url-bar {
        height: 3;
        margin-top: 0;
    }
    #url-input {
        width: 1fr;
    }
    #fetch-btn, #auth-btn {
        margin-left: 1;
        min-width: 9;
    }
    #video-meta {
        height: auto;
        padding: 0 1;
        border: round $panel;
        color: $text;
    }
    #fetch-spinner {
        height: 1;
        display: none;
    }
    #fetch-spinner.visible {
        display: block;
    }
    #pickers {
        layout: horizontal;
        height: 1fr;
        min-height: 10;
        margin-top: 0;
    }
    Screen.narrow #pickers {
        layout: vertical;
        height: auto;
        min-height: 20;
    }
    .picker-panel {
        width: 1fr;
        height: 100%;
        min-height: 10;
        border: round $accent;
        padding: 0 1;
        margin-right: 1;
    }
    .picker-panel.last {
        margin-right: 0;
    }
    Screen.narrow .picker-panel {
        height: 10;
        min-height: 10;
        margin-right: 0;
    }
    .panel-title {
        text-style: bold;
        color: $accent;
    }
    #video-filters {
        height: 1;
        margin-bottom: 0;
    }
    .filter-btn {
        min-width: 8;
        height: 1;
        border: none;
        margin-right: 1;
        padding: 0 1;
    }
    #audio-hint {
        color: $success;
        height: auto;
        display: none;
    }
    #audio-hint.visible {
        display: block;
    }
    OptionList {
        height: 1fr;
        min-height: 4;
    }
    #output-bar {
        layout: horizontal;
        height: auto;
        padding: 0 1;
        border: round $panel;
        align-vertical: middle;
    }
    Screen.narrow #output-bar {
        layout: vertical;
    }
    #output-mode-set {
        layout: horizontal;
        width: 1fr;
        height: auto;
        border: none;
        padding: 0;
    }
    Screen.narrow #output-mode-set {
        layout: vertical;
    }
    #output-mode-set RadioButton {
        width: auto;
        margin-right: 2;
    }
    #download-btn {
        min-width: 16;
    }
    #progress-card {
        height: auto;
        padding: 0 1;
        border: round $success;
    }
    .progress-row {
        height: 1;
    }
    .progress-label {
        width: 7;
        text-style: bold;
    }
    .progress-bar {
        width: 1fr;
        margin: 0 1;
    }
    .progress-detail {
        width: 20;
        color: $text-muted;
    }
    #status-line {
        height: auto;
        color: $text;
    }
    #history-actions {
        height: auto;
        padding: 1;
    }
    #history-actions Button {
        margin-right: 1;
    }
    DataTable {
        height: 1fr;
        margin: 0 1 1 1;
    }
    """

    BINDINGS = [
        Binding("f", "fetch", "Fetch"),
        Binding("d", "download", "Download"),
        Binding("a", "open_auth", "Sign In"),
        Binding("r", "refresh_history", "Refresh"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(
        self,
        *,
        initial_url: str = "",
        config: UserConfig | None = None,
        backends_factory: Callable[[UserConfig], list[BackendProvider]] | None = None,
    ) -> None:
        super().__init__()
        self._initial_url = initial_url
        self._config = load_config() if config is None else config
        self._backends_factory = backends_factory or (
            lambda cfg: build_backends(cfg.to_registry_config())
        )
        self._video_info: VideoInfo | None = None
        self._backends: list[BackendProvider] = []
        self._winning_backend: str = "yt-dlp"
        self._video_choices: list[MediaFormat | None] = []
        self._audio_choices: list[AudioChoice] = []
        self._selected_video_idx: int = 0
        self._selected_audio_idx: int = 0
        self._video_filter: VideoFilter = "all"
        self._is_downloading = False
        self._is_fetching = False
        self._fetch_started_at: float = 0.0
        self._shimmer_tick: int = 0
        self._shimmer_timer = None
        self._incomplete_paths: list[Path] = []
        self._last_progress_emit: dict[str, float] = {}

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with TabbedContent(id="tabs"):
            with TabPane("Download", id="tab-download"):
                with VerticalScroll(id="download-scroll"):
                    with Horizontal(id="url-bar"):
                        yield Input(
                            value=self._initial_url,
                            placeholder="Paste YouTube URL...",
                            id="url-input",
                        )
                        yield Button("Fetch", id="fetch-btn", variant="primary")
                        yield Button(_auth_badge(self._config), id="auth-btn")

                    yield Static(
                        "Paste a YouTube link and press Fetch (or Enter).",
                        id="video-meta",
                        markup=False,
                    )
                    yield LoadingIndicator(id="fetch-spinner")

                    with Container(id="pickers"):
                        with Vertical(classes="picker-panel"):
                            yield Label("1. VIDEO QUALITY", classes="panel-title")
                            with Horizontal(id="video-filters"):
                                yield Button(
                                    "All", id="filter-all", variant="primary", classes="filter-btn"
                                )
                                yield Button(
                                    "With sound", id="filter-with_sound", classes="filter-btn"
                                )
                                yield Button(
                                    "Video only", id="filter-video_only", classes="filter-btn"
                                )
                            yield OptionList(id="video-list")
                        with Vertical(classes="picker-panel last"):
                            yield Label("2. AUDIO / MP3", classes="panel-title")
                            yield Static("", id="audio-hint", markup=False)
                            yield OptionList(id="audio-list")

                    with Container(id="output-bar"):
                        with RadioSet(id="output-mode-set"):
                            yield RadioButton("Merge video", id="mode-merge", value=True)
                            yield RadioButton("Merge + MP3", id="mode-both")
                            yield RadioButton("MP3 only", id="mode-audio")
                        yield Button(
                            "Download Now",
                            id="download-btn",
                            variant="success",
                            disabled=True,
                        )

                    with Container(id="progress-card"):
                        with Horizontal(classes="progress-row"):
                            yield Label("Video", classes="progress-label")
                            yield ProgressBar(
                                total=100,
                                show_eta=False,
                                id="video-bar",
                                classes="progress-bar",
                            )
                            yield Static(
                                "Idle", id="video-detail", classes="progress-detail", markup=False
                            )
                        with Horizontal(classes="progress-row"):
                            yield Label("Audio", classes="progress-label")
                            yield ProgressBar(
                                total=100,
                                show_eta=False,
                                id="audio-bar",
                                classes="progress-bar",
                            )
                            yield Static(
                                "Idle", id="audio-detail", classes="progress-detail", markup=False
                            )
                        yield Static(
                            f"Save to: {self._config.output_dir}",
                            id="status-line",
                            markup=False,
                        )

            with TabPane("History & Resume", id="tab-history"):
                with Horizontal(id="history-actions"):
                    yield Button("Resume Selected", id="resume-btn", variant="primary")
                    yield Button("Refresh", id="refresh-history-btn")
                yield DataTable(id="incomplete-table")
                yield DataTable(id="history-table")
        yield Footer()

    def _apply_responsive_class(self, width: int | None = None) -> None:
        current_width = self.size.width if width is None else width
        narrow = current_width < NARROW_WIDTH_THRESHOLD
        changed = self.screen.has_class("narrow") != narrow
        self.screen.set_class(narrow, "narrow")
        if changed:
            self.screen.refresh(layout=True)

    def on_mount(self) -> None:
        self._apply_responsive_class(self.size.width)
        self._load_history_tables()
        if self._initial_url.strip():
            self.action_fetch()

    def on_resize(self, event: events.Resize) -> None:
        self._apply_responsive_class(event.size.width)

    def _history_store(self) -> HistoryStore:
        return HistoryStore(resolve_paths().state_dir / "history.json")

    def _load_history_tables(self) -> None:
        incomplete_table = self.query_one("#incomplete-table", DataTable)
        incomplete_table.clear(columns=True)
        incomplete_table.add_columns("File", "Progress", "Backend", "Status")
        incomplete_table.cursor_type = "row"
        items = list_incomplete_states(self._config.output_dir)
        self._incomplete_paths = [p for p, _ in items]
        for _, state in items:
            pct = (
                f"{(state.downloaded_bytes / state.total_size) * 100:.1f}%"
                if state.total_size
                else format_bytes(state.downloaded_bytes)
            )
            incomplete_table.add_row(
                state.target_path.name,
                pct,
                state.stream_ref.backend_name,
                state.status,
            )

        history_table = self.query_one("#history-table", DataTable)
        history_table.clear(columns=True)
        history_table.add_columns("When", "Status", "Title", "Backend", "Size")
        history_table.cursor_type = "row"
        for entry in self._history_store().list_entries():
            history_table.add_row(
                entry.timestamp_iso,
                entry.status,
                entry.title,
                entry.backend_name,
                format_bytes(entry.total_size or entry.bytes_downloaded),
            )

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Static).update(message)

    def _render_shimmer_frame(self) -> None:
        elapsed = time.monotonic() - self._fetch_started_at
        spinner = _SPINNER_FRAMES[self._shimmer_tick % len(_SPINNER_FRAMES)]
        self.query_one("#video-meta", Static).update(
            f"{spinner} Fetching video & audio formats from YouTube... ({elapsed:.1f}s)"
        )
        vlist = self.query_one("#video-list", OptionList)
        vlist.clear_options()
        for row_idx in range(4):
            label = "loading video formats..." if row_idx == 0 else "resolving quality & size..."
            vlist.add_option(Option(_shimmer_bar(self._shimmer_tick + row_idx * 2, label)))
        alist = self.query_one("#audio-list", OptionList)
        alist.clear_options()
        for row_idx in range(3):
            label = "loading audio / MP3 tracks..." if row_idx == 0 else "checking bitrates..."
            alist.add_option(Option(_shimmer_bar(self._shimmer_tick + row_idx * 2 + 1, label)))

    def _tick_shimmer(self) -> None:
        if not self._is_fetching:
            return
        self._shimmer_tick += 1
        self._render_shimmer_frame()

    def _set_loading(self, loading: bool) -> None:
        self._is_fetching = loading
        spinner = self.query_one("#fetch-spinner", LoadingIndicator)
        spinner.set_class(loading, "visible")
        self.query_one("#fetch-btn", Button).disabled = loading
        if loading:
            self._fetch_started_at = time.monotonic()
            self._shimmer_tick = 0
            self._render_shimmer_frame()
            if self._shimmer_timer is None:
                self._shimmer_timer = self.set_interval(0.12, self._tick_shimmer)
            else:
                self._shimmer_timer.resume()
        elif self._shimmer_timer is not None:
            self._shimmer_timer.pause()

    def _current_output_mode(self) -> OutputMode:
        radio = self.query_one("#output-mode-set", RadioSet)
        if radio.pressed_button is not None:
            btn_id = radio.pressed_button.id
            if btn_id == "mode-both":
                return "both"
            if btn_id == "mode-audio":
                return "audio_only"
        return "merge"

    def action_fetch(self) -> None:
        url = self.query_one("#url-input", Input).value.strip()
        if not url:
            self._set_status("Please paste a YouTube URL first.")
            return
        self._set_loading(True)
        self._set_status("Fetching available video & audio formats...")
        self.query_one("#download-btn", Button).disabled = True
        self._fetch_worker(url)

    def action_download(self) -> None:
        if self._video_info is None or self._is_downloading:
            return
        self._is_downloading = True
        self.query_one("#download-btn", Button).disabled = True
        self._download_worker()

    def action_open_auth(self) -> None:
        self._prompt_auth(reason="")

    def action_refresh_history(self) -> None:
        self._load_history_tables()
        self.notify("History refreshed.")

    def _prompt_auth(self, *, reason: str, retry_after: bool = False) -> None:
        def _on_dismiss(result: AuthSelection | None) -> None:
            if result is None:
                return
            if result.clear_all:
                self._config = replace(
                    self._config,
                    cookies_from_browser=None,
                    cookies_file=None,
                    cobalt_instances=(),
                    piped_instances=(),
                    invidious_instances=(),
                )
            elif result.cookies_from_browser:
                self._config = self._config.with_overrides(
                    cookies_from_browser=result.cookies_from_browser, cookies_file=""
                )
            elif result.cookies_file:
                self._config = self._config.with_overrides(
                    cookies_from_browser="", cookies_file=result.cookies_file
                )
            elif result.api_instance is not None:
                kind, api_url = result.api_instance
                if kind == "cobalt":
                    self._config = replace(
                        self._config,
                        cobalt_instances=(*self._config.cobalt_instances, api_url),
                    )
                elif kind == "invidious":
                    self._config = replace(
                        self._config,
                        invidious_instances=(*self._config.invidious_instances, api_url),
                    )
                else:
                    self._config = replace(
                        self._config,
                        piped_instances=(*self._config.piped_instances, api_url),
                    )
            save_config(self._config)
            self.query_one("#auth-btn", Button).label = _auth_badge(self._config)
            self._set_status(f"Updated settings ({_auth_badge(self._config)}).")
            if retry_after and not result.clear_all:
                self.action_fetch()

        self.push_screen(
            AuthModal(
                reason=reason,
                current_cookies_file=self._config.cookies_file,
            ),
            _on_dismiss,
        )

    @on(Input.Submitted, "#url-input")
    def on_url_submitted(self) -> None:
        self.action_fetch()

    @on(Button.Pressed, "#fetch-btn")
    def on_fetch_pressed(self) -> None:
        self.action_fetch()

    @on(Button.Pressed, "#auth-btn")
    def on_auth_pressed(self) -> None:
        self.action_open_auth()

    @on(Button.Pressed, "#download-btn")
    def on_download_pressed(self) -> None:
        self.action_download()

    @on(Button.Pressed, "#refresh-history-btn")
    def on_refresh_pressed(self) -> None:
        self.action_refresh_history()

    @on(Button.Pressed, "#resume-btn")
    def on_resume_pressed(self) -> None:
        table = self.query_one("#incomplete-table", DataTable)
        if not self._incomplete_paths or table.cursor_row >= len(self._incomplete_paths):
            self.notify("No incomplete download selected.", severity="warning")
            return
        state_path = self._incomplete_paths[table.cursor_row]
        self._resume_worker(state_path)

    @on(OptionList.OptionSelected, "#video-list")
    def on_video_selected(self, event: OptionList.OptionSelected) -> None:
        self._selected_video_idx = event.option_index
        self._sync_audio_panel_state()

    @on(OptionList.OptionHighlighted, "#video-list")
    def on_video_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        self._selected_video_idx = event.option_index
        self._sync_audio_panel_state()

    @on(RadioSet.Changed, "#output-mode-set")
    def on_output_mode_changed(self) -> None:
        self._sync_audio_panel_state()

    @on(Button.Pressed, "#filter-all")
    def on_filter_all(self) -> None:
        self._set_video_filter("all")

    @on(Button.Pressed, "#filter-with_sound")
    def on_filter_with_sound(self) -> None:
        self._set_video_filter("with_sound")

    @on(Button.Pressed, "#filter-video_only")
    def on_filter_video_only(self) -> None:
        self._set_video_filter("video_only")

    def _set_video_filter(self, video_filter: VideoFilter) -> None:
        self._video_filter = video_filter
        for fid in ("all", "with_sound", "video_only"):
            btn = self.query_one(f"#filter-{fid}", Button)
            btn.variant = "primary" if fid == video_filter else "default"
        if self._video_info is not None:
            self._populate_video_list(self._video_info)

    def _selected_video_format(self) -> MediaFormat | None:
        if 0 <= self._selected_video_idx < len(self._video_choices):
            return self._video_choices[self._selected_video_idx]
        return None

    def _sync_audio_panel_state(self) -> None:
        alist = self.query_one("#audio-list", OptionList)
        hint = self.query_one("#audio-hint", Static)
        video = self._selected_video_format()
        mode = self._current_output_mode()

        if video is not None and video.kind == "progressive":
            alist.disabled = True
            if mode == "merge":
                hint.update("Video already has sound — no separate audio needed.")
            else:
                hint.update("MP3 will be extracted from this video (no extra download).")
            hint.set_class(True, "visible")
        else:
            alist.disabled = False
            hint.update("")
            hint.set_class(False, "visible")

    def _populate_video_list(self, info: VideoInfo) -> None:
        vlist = self.query_one("#video-list", OptionList)
        vlist.clear_options()
        self._video_choices = []
        filtered = filter_video_formats(info, self._video_filter)
        for fmt in filtered:
            kind_tag = "no sound" if fmt.kind == "video" else "with sound"
            label = (
                f"{fmt.resolution_label:<8} {fmt.codec_label:<7} {fmt.ext:<4} "
                f"{format_bytes(fmt.filesize):>8} [{kind_tag}]"
            )
            self._video_choices.append(fmt)
            vlist.add_option(Option(Text(label), id=fmt.format_id))
        if self._video_filter == "all":
            self._video_choices.append(None)
            vlist.add_option(Option("Audio only (skip video)", id=NO_VIDEO_KEY))
        if self._video_choices:
            vlist.highlighted = 0
        self._selected_video_idx = 0
        self._sync_audio_panel_state()

    @on(OptionList.OptionSelected, "#audio-list")
    def on_audio_selected(self, event: OptionList.OptionSelected) -> None:
        self._selected_audio_idx = event.option_index

    @on(OptionList.OptionHighlighted, "#audio-list")
    def on_audio_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        self._selected_audio_idx = event.option_index

    def _populate_pickers(self, info: VideoInfo, backend_name: str) -> None:
        self._video_info = info
        self._winning_backend = backend_name
        meta = (
            f"{info.title}  |  {info.uploader or 'Unknown'}  |  "
            f"{_format_duration(info.duration_seconds)}  |  {backend_name}"
        )
        self.query_one("#video-meta", Static).update(meta)

        self._populate_video_list(info)

        alist = self.query_one("#audio-list", OptionList)
        alist.clear_options()
        self._audio_choices = []
        best_audio = info.audio_formats[0] if info.audio_formats else None
        if best_audio is not None:
            for bitrate in (320, 192, 128):
                label = f"MP3 {bitrate}k ({best_audio.codec_label} {format_bytes(best_audio.filesize)})"
                key = f"mp3-{bitrate}"
                self._audio_choices.append(
                    AudioChoice(key=key, fmt=best_audio, mp3_bitrate_kbps=bitrate, force_mp3=True)
                )
                alist.add_option(Option(label, id=key))
        for fmt in info.audio_formats:
            abr = f"{int(round(fmt.abr_kbps))}k" if fmt.abr_kbps else "?"
            lang = f" [{fmt.language}]" if fmt.language else ""
            label = f"{abr:<6} {fmt.codec_label:<7} {fmt.ext:<4} {format_bytes(fmt.filesize):>8}{lang}"
            key = f"audio-{fmt.format_id}"
            self._audio_choices.append(AudioChoice(key=key, fmt=fmt, mp3_bitrate_kbps=192))
            alist.add_option(Option(Text(label), id=key))
        alist.highlighted = 0
        self._selected_audio_idx = 0
        self._sync_audio_panel_state()

        self.query_one("#download-btn", Button).disabled = False
        self._set_status("Pick Video & Audio above, then press Download Now.")

    @work(thread=True, exclusive=True)
    def _fetch_worker(self, url: str) -> None:
        try:
            backends = self._backends_factory(self._config)
            self._backends = backends
            active = backends[0]
            if not self._config.no_race and len(backends) > 1:
                report = race_backends(
                    backends,
                    url,
                    timeout=self._config.race_timeout,
                    measure_throughput=False,
                )
                if report.winner is not None:
                    for backend in backends:
                        if backend.name == report.winner.backend_name:
                            active = backend
                            break
            info = active.resolve(url)
            self.call_from_thread(self._set_loading, False)
            self.call_from_thread(self._populate_pickers, info, active.name)
        except AuthRequiredError as exc:
            self.call_from_thread(self._set_loading, False)
            self.call_from_thread(
                self._set_status,
                "YouTube asked for sign-in cookies (press 'a' or use the dialog).",
            )
            self.call_from_thread(
                self._prompt_auth,
                reason=str(exc),
                retry_after=True,
            )
        except Exception as exc:
            self.call_from_thread(self._set_loading, False)
            self.call_from_thread(self.query_one("#video-list", OptionList).clear_options)
            self.call_from_thread(self.query_one("#audio-list", OptionList).clear_options)
            self.call_from_thread(
                self.query_one("#video-meta", Static).update,
                f"Could not fetch formats: {exc}",
            )
            self.call_from_thread(self._set_status, f"Fetch failed: {exc}")

    def _emit_progress_throttled(
        self,
        key: str,
        bar_id: str,
        detail_id: str,
        downloaded: int,
        total: int | None,
        started: float,
    ) -> None:
        now = time.monotonic()
        is_final = total is not None and downloaded >= total
        last = self._last_progress_emit.get(key, 0.0)
        if not is_final and (now - last) < PROGRESS_THROTTLE_SECONDS:
            return
        self._last_progress_emit[key] = now
        self.call_from_thread(self._update_bar, bar_id, detail_id, downloaded, total, started)

    def _update_bar(
        self, bar_id: str, detail_id: str, downloaded: int, total: int | None, started: float
    ) -> None:
        bar = self.query_one(f"#{bar_id}", ProgressBar)
        if total and total > 0:
            bar.update(total=total, progress=downloaded)
            pct = (downloaded / total) * 100.0
            elapsed = max(time.monotonic() - started, 1e-3)
            speed = downloaded / elapsed
            detail = f"{pct:5.1f}% {format_bytes(int(speed))}/s"
        else:
            bar.update(total=None, progress=downloaded)
            detail = format_bytes(downloaded)
        self.query_one(f"#{detail_id}", Static).update(detail)

    @work(thread=True, exclusive=True)
    def _download_worker(self) -> None:
        assert self._video_info is not None
        info = self._video_info
        mode = self._current_output_mode()
        selected_video = (
            self._video_choices[self._selected_video_idx]
            if self._selected_video_idx < len(self._video_choices)
            else None
        )
        selected_audio = (
            self._audio_choices[self._selected_audio_idx]
            if self._selected_audio_idx < len(self._audio_choices)
            else None
        )
        if selected_video is None and mode == "merge":
            mode = "audio_only"

        out_dir = self._config.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = out_dir / render_filename_stem(self._config.filename_template, info)
        metadata = MediaMetadata(title=info.title, artist=info.uploader, year=info.upload_year)

        video_path: Path | None = None
        audio_path: Path | None = None
        progressive_path: Path | None = None
        total_bytes = 0
        winner = self._winning_backend
        started = time.monotonic()
        self._last_progress_emit.clear()

        self.call_from_thread(self._set_status, "Downloading selected stream(s)...")
        try:
            def _dl_video() -> tuple[int, str]:
                assert selected_video is not None
                ref = selected_video.to_stream_ref(info.url)
                target = (
                    Path(f"{stem}.{selected_video.ext}")
                    if selected_video.kind == "progressive"
                    else Path(f"{stem}.video.{selected_video.ext}")
                )
                prefetched = ResolvedStream(
                    url=selected_video.url,
                    backend_name=selected_video.backend_name,
                    format_id=selected_video.format_id,
                    ext=selected_video.ext,
                    filesize=selected_video.filesize,
                    headers=dict(selected_video.http_headers),
                )
                res, used = download_with_fallback(
                    self._backends,
                    info.url,
                    target,
                    ref,
                    prefetched_stream=prefetched,
                    measure_throughput=not self._config.no_race,
                    timeout=self._config.race_timeout,
                    on_fallback=lambda f, n, e: self.call_from_thread(
                        self._set_status, f"Fallback: {f} -> {n} ({e})"
                    ),
                    progress_cb=lambda c, t: self._emit_progress_throttled(
                        "video", "video-bar", "video-detail", c, t, started
                    ),
                )
                return res.bytes_downloaded, used

            def _dl_audio() -> tuple[int, str]:
                assert selected_audio is not None and selected_audio.fmt is not None
                ref = selected_audio.fmt.to_stream_ref(info.url)
                target = Path(f"{stem}.audio.{selected_audio.fmt.ext}")
                prefetched = ResolvedStream(
                    url=selected_audio.fmt.url,
                    backend_name=selected_audio.fmt.backend_name,
                    format_id=selected_audio.fmt.format_id,
                    ext=selected_audio.fmt.ext,
                    filesize=selected_audio.fmt.filesize,
                    headers=dict(selected_audio.fmt.http_headers),
                )
                res, used = download_with_fallback(
                    self._backends,
                    info.url,
                    target,
                    ref,
                    prefetched_stream=prefetched,
                    measure_throughput=not self._config.no_race,
                    timeout=self._config.race_timeout,
                    on_fallback=lambda f, n, e: self.call_from_thread(
                        self._set_status, f"Fallback: {f} -> {n} ({e})"
                    ),
                    progress_cb=lambda c, t: self._emit_progress_throttled(
                        "audio", "audio-bar", "audio-detail", c, t, started
                    ),
                )
                return res.bytes_downloaded, used

            with ThreadPoolExecutor(max_workers=2) as pool:
                v_future = None
                a_future = None
                has_embedded_sound = (
                    selected_video is not None and selected_video.kind == "progressive"
                )
                if selected_video is not None and (mode != "audio_only" or has_embedded_sound):
                    if has_embedded_sound:
                        progressive_path = Path(f"{stem}.{selected_video.ext}")
                    else:
                        video_path = Path(f"{stem}.video.{selected_video.ext}")
                    v_future = pool.submit(_dl_video)
                if (
                    not has_embedded_sound
                    and selected_audio is not None
                    and selected_audio.fmt is not None
                ):
                    if video_path is not None or mode in {"audio_only", "both"}:
                        audio_path = Path(f"{stem}.audio.{selected_audio.fmt.ext}")
                        a_future = pool.submit(_dl_audio)

                if v_future is not None:
                    v_bytes, winner = v_future.result()
                    total_bytes += v_bytes
                    self.call_from_thread(
                        self.query_one("#video-detail", Static).update, "Done"
                    )
                if a_future is not None:
                    a_bytes, winner = a_future.result()
                    total_bytes += a_bytes
                    self.call_from_thread(
                        self.query_one("#audio-detail", Static).update, "Done"
                    )
                elif has_embedded_sound:
                    self.call_from_thread(
                        self.query_one("#audio-detail", Static).update, "Included"
                    )

            self.call_from_thread(self._set_status, "Merging / converting with ffmpeg...")
            bitrate = selected_audio.mp3_bitrate_kbps if selected_audio else 192
            outputs = process_outputs(
                output_mode=mode,
                output_stem=stem,
                video_path=video_path,
                audio_path=audio_path,
                progressive_path=progressive_path,
                mp3_bitrate_kbps=bitrate,
                metadata=metadata,
            )
            self._history_store().record(
                source_url=info.url,
                title=info.title,
                output_paths=outputs,
                backend_name=winner,
                status="completed",
                bytes_downloaded=total_bytes,
                total_size=total_bytes,
            )
            saved = ", ".join(p.name for p in outputs)
            self.call_from_thread(
                self._set_status, f"Done ({winner}): saved {saved} in {out_dir}"
            )
            self.call_from_thread(self._load_history_tables)
        except Exception as exc:
            self.call_from_thread(self._set_status, f"Download failed: {exc}")
        finally:
            self._is_downloading = False
            self.call_from_thread(
                setattr, self.query_one("#download-btn", Button), "disabled", False
            )

    @work(thread=True, exclusive=True)
    def _resume_worker(self, state_path: Path) -> None:
        self.call_from_thread(self._set_status, f"Resuming {state_path.name}...")
        try:
            result = resume_from_state(state_path)
            self.call_from_thread(
                self._set_status,
                f"Resumed {result.target_path.name} ({result.status}).",
            )
            self.call_from_thread(self._load_history_tables)
        except BackendError as exc:
            self.call_from_thread(self._set_status, f"Resume failed: {exc}")
        except Exception as exc:
            self.call_from_thread(self._set_status, f"Resume failed: {exc}")
