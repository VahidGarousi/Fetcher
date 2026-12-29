"""Self-contained Light & Dark browser studio HTML/CSS/JS for ytdl."""

from __future__ import annotations

_INDEX_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>ytdl — Video &amp; MP3 Downloader</title>
  <style>
    :root {
      --bg: #f4f6fb;
      --surface: #ffffff;
      --surface-2: #f0f3f9;
      --border: #dde3ee;
      --text: #141923;
      --muted: #5a6578;
      --accent: #2563eb;
      --accent-hover: #1d4ed8;
      --accent-soft: #eff6ff;
      --success: #059669;
      --success-soft: #ecfdf5;
      --warning: #b45309;
      --warning-soft: #fffbeb;
      --danger: #dc2626;
      --danger-soft: #fef2f2;
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
      --shimmer-a: #e7ecf4;
      --shimmer-b: #f6f8fc;
    }

    html[data-theme="dark"] {
      --bg: #0c1017;
      --surface: #141a24;
      --surface-2: #1c2432;
      --border: #263144;
      --text: #eef2f8;
      --muted: #93a1b8;
      --accent: #3b82f6;
      --accent-hover: #60a5fa;
      --accent-soft: rgba(59, 130, 246, 0.16);
      --success: #10b981;
      --success-soft: rgba(16, 185, 129, 0.15);
      --warning: #f59e0b;
      --warning-soft: rgba(245, 158, 11, 0.14);
      --danger: #f87171;
      --danger-soft: rgba(248, 113, 113, 0.14);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
      --shimmer-a: #1d2635;
      --shimmer-b: #283447;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
      transition: background 0.2s ease, color 0.2s ease;
    }

    .container {
      max-width: 1120px;
      margin: 0 auto;
      padding: 20px 18px 60px;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 18px;
      flex-wrap: wrap;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .logo {
      width: 38px;
      height: 38px;
      border-radius: 12px;
      background: linear-gradient(135deg, var(--accent), #7c3aed);
      color: #fff;
      display: grid;
      place-items: center;
      font-weight: 800;
      font-size: 16px;
      box-shadow: var(--shadow);
    }
    .brand h1 {
      margin: 0;
      font-size: 20px;
      letter-spacing: -0.02em;
    }
    .brand small {
      display: block;
      color: var(--muted);
      font-size: 12px;
    }

    .top-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .tabs {
      display: inline-flex;
      background: var(--surface-2);
      padding: 4px;
      border-radius: 12px;
      border: 1px solid var(--border);
    }
    .tab-btn {
      border: none;
      background: transparent;
      color: var(--muted);
      font-weight: 600;
      padding: 7px 14px;
      border-radius: 9px;
      cursor: pointer;
      font-size: 13px;
    }
    .tab-btn.active {
      background: var(--surface);
      color: var(--text);
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
    }

    .btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 9px 14px;
      border-radius: 10px;
      font-weight: 600;
      font-size: 13px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }
    .btn:hover:not(:disabled) { border-color: var(--accent); transform: translateY(-1px); }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }
    .btn-primary {
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
    }
    .btn-primary:hover:not(:disabled) { background: var(--accent-hover); border-color: var(--accent-hover); }
    .btn-success {
      background: var(--success);
      border-color: var(--success);
      color: #fff;
      padding: 12px 22px;
      font-size: 15px;
      border-radius: 12px;
    }
    .btn-success:hover:not(:disabled) { filter: brightness(1.06); }
    .btn-danger { color: var(--danger); border-color: var(--border); }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px;
      box-shadow: var(--shadow);
      margin-bottom: 16px;
    }

    .url-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .url-input {
      flex: 1;
      min-width: 240px;
      border: 1.5px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      border-radius: 12px;
      padding: 12px 14px;
      font-size: 15px;
      outline: none;
      transition: border-color 0.15s;
    }
    .url-input:focus { border-color: var(--accent); background: var(--surface); }

    .alert {
      margin-top: 12px;
      padding: 10px 14px;
      border-radius: 10px;
      font-size: 13px;
      display: none;
    }
    .alert.show { display: block; }
    .alert-error { background: var(--danger-soft); color: var(--danger); border: 1px solid var(--danger); }
    .alert-success { background: var(--success-soft); color: var(--success); border: 1px solid var(--success); }
    .alert-info { background: var(--accent-soft); color: var(--accent); border: 1px solid var(--accent); }

    .shimmer {
      background: linear-gradient(90deg, var(--shimmer-a) 25%, var(--shimmer-b) 50%, var(--shimmer-a) 75%);
      background-size: 200% 100%;
      animation: shimmer 1.2s infinite linear;
      border-radius: 10px;
    }
    @keyframes shimmer {
      from { background-position: 200% 0; }
      to { background-position: -200% 0; }
    }

    .preview {
      display: flex;
      gap: 16px;
      align-items: center;
      flex-wrap: wrap;
    }
    .thumb {
      width: 220px;
      aspect-ratio: 16 / 9;
      border-radius: 12px;
      object-fit: cover;
      background: var(--surface-2);
      flex-shrink: 0;
    }
    .preview-meta { flex: 1; min-width: 220px; }
    .preview-meta h2 { margin: 0 0 6px; font-size: 19px; letter-spacing: -0.01em; }
    .meta-pills { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: var(--surface-2);
      color: var(--muted);
    }
    .pill-green { background: var(--success-soft); color: var(--success); }
    .pill-blue { background: var(--accent-soft); color: var(--accent); }
    .pill-warn { background: var(--warning-soft); color: var(--warning); }

    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }
    @media (max-width: 820px) {
      .grid-2 { grid-template-columns: 1fr; }
    }

    .panel-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 12px;
      flex-wrap: wrap;
    }
    .panel-head h3 { margin: 0; font-size: 15px; }

    .seg {
      display: inline-flex;
      background: var(--surface-2);
      padding: 3px;
      border-radius: 10px;
      border: 1px solid var(--border);
      gap: 2px;
    }
    .seg button {
      border: none;
      background: transparent;
      color: var(--muted);
      font-size: 12px;
      font-weight: 600;
      padding: 6px 10px;
      border-radius: 7px;
      cursor: pointer;
    }
    .seg button.active {
      background: var(--accent);
      color: #fff;
    }

    .list {
      max-height: 360px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding-right: 4px;
    }
    .list.dimmed { opacity: 0.45; pointer-events: none; }

    .row-item {
      border: 1.5px solid var(--border);
      background: var(--surface-2);
      border-radius: 12px;
      padding: 10px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      cursor: pointer;
      transition: all 0.12s ease;
    }
    .row-item:hover { border-color: var(--accent); }
    .row-item.selected {
      border-color: var(--accent);
      background: var(--accent-soft);
    }
    .row-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .res-badge {
      font-weight: 800;
      font-size: 13px;
      min-width: 66px;
      text-align: center;
      padding: 4px 8px;
      border-radius: 8px;
      background: var(--surface);
      border: 1px solid var(--border);
    }
    .row-sub { color: var(--muted); font-size: 12px; }
    .row-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; font-size: 13px; font-weight: 600; }

    .action-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      flex-wrap: wrap;
    }
    .action-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .action-right { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .est-size { color: var(--muted); font-size: 13px; font-weight: 600; }

    .job-card {
      border: 1px solid var(--border);
      background: var(--surface-2);
      border-radius: 14px;
      padding: 14px;
      margin-top: 10px;
    }
    .job-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
    .job-title { font-weight: 700; font-size: 14px; }
    .bar-row { display: grid; grid-template-columns: 60px 1fr 125px; align-items: center; gap: 10px; margin: 6px 0; font-size: 12px; }
    .bar-track { height: 10px; border-radius: 999px; background: var(--border); overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), #7c3aed); transition: width 0.2s ease; }
    .bar-fill.done { background: var(--success); }
    .job-msg { margin-top: 8px; font-size: 12.5px; color: var(--muted); display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; align-items: center; }

    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; font-size: 12px; }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(8, 12, 20, 0.55);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 50;
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      width: 100%;
      max-width: 560px;
      max-height: 90vh;
      overflow-y: auto;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 22px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.35);
    }
    .modal h2 { margin: 0 0 6px; font-size: 18px; }
    .modal p { margin: 0 0 12px; color: var(--muted); font-size: 13px; }
    .field { margin-bottom: 14px; }
    .field label { display: block; font-weight: 600; font-size: 13px; margin-bottom: 6px; }
    .field input {
      width: 100%;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      font-size: 13px;
    }
    .chip-row { display: flex; gap: 8px; flex-wrap: wrap; }
    .hidden { display: none !important; }
    .empty { color: var(--muted); text-align: center; padding: 26px 12px; font-size: 14px; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <div class="logo">▶</div>
        <div>
          <h1>ytdl Studio</h1>
          <small>Simple, fast &amp; resumable YouTube video &amp; MP3 downloader</small>
        </div>
      </div>
      <div class="top-actions">
        <div class="tabs">
          <button class="tab-btn active" id="tab-studio" onclick="switchTab('studio')">Download</button>
          <button class="tab-btn" id="tab-history" onclick="switchTab('history')">History &amp; Resume</button>
        </div>
        <button class="btn" id="auth-btn" onclick="openSettings()">Sign In / Settings</button>
        <button class="btn" id="theme-btn" onclick="toggleTheme()" title="Switch Light / Dark theme">🌙 Dark</button>
      </div>
    </header>

    <div id="view-studio">
      <div class="card">
        <div class="url-row">
          <input id="url-input" class="url-input" type="url" placeholder="Paste any YouTube video link here..." />
          <button id="fetch-btn" class="btn btn-primary" onclick="fetchFormats()">Fetch Formats</button>
        </div>
        <div id="url-alert" class="alert"></div>
      </div>

      <div id="loading-card" class="card hidden">
        <div class="preview">
          <div class="thumb shimmer"></div>
          <div class="preview-meta">
            <div class="shimmer" style="height:22px;width:72%;margin-bottom:10px;"></div>
            <div class="shimmer" style="height:14px;width:45%;margin-bottom:12px;"></div>
            <div id="loading-label" class="pill pill-blue">Fetching video &amp; audio formats... (0.0s)</div>
          </div>
        </div>
        <div class="grid-2" style="margin-top:16px;">
          <div>
            <div class="shimmer" style="height:44px;margin-bottom:8px;"></div>
            <div class="shimmer" style="height:44px;margin-bottom:8px;"></div>
            <div class="shimmer" style="height:44px;"></div>
          </div>
          <div>
            <div class="shimmer" style="height:44px;margin-bottom:8px;"></div>
            <div class="shimmer" style="height:44px;margin-bottom:8px;"></div>
            <div class="shimmer" style="height:44px;"></div>
          </div>
        </div>
      </div>

      <div id="video-card" class="card hidden">
        <div class="preview">
          <img id="video-thumb" class="thumb" alt="Video thumbnail" />
          <div class="preview-meta">
            <h2 id="video-title"></h2>
            <div class="meta-pills">
              <span id="video-uploader" class="pill"></span>
              <span id="video-duration" class="pill"></span>
              <span id="video-backend" class="pill pill-blue"></span>
              <span id="video-counts" class="pill"></span>
            </div>
          </div>
        </div>
      </div>

      <div id="picker-section" class="hidden">
        <div class="grid-2">
          <div class="card">
            <div class="panel-head">
              <h3>1. Video Quality</h3>
              <div class="seg" id="filter-seg">
                <button data-filter="all" class="active" onclick="setFilter('all')">All</button>
                <button data-filter="with_sound" onclick="setFilter('with_sound')">With sound</button>
                <button data-filter="video_only" onclick="setFilter('video_only')">Video only</button>
              </div>
            </div>
            <div id="video-list" class="list"></div>
          </div>

          <div class="card">
            <div class="panel-head">
              <h3>2. Audio / MP3</h3>
              <span id="audio-status-pill" class="pill hidden"></span>
            </div>
            <div id="audio-banner" class="alert alert-success" style="margin-top:0;margin-bottom:10px;"></div>
            <div id="audio-list" class="list"></div>
          </div>
        </div>

        <div class="card action-bar">
          <div class="action-left">
            <div class="seg" id="mode-seg">
              <button data-mode="merge" class="active" onclick="setMode('merge')">Merge video</button>
              <button data-mode="both" onclick="setMode('both')">Merge + MP3</button>
              <button data-mode="audio_only" onclick="setMode('audio_only')">MP3 only</button>
            </div>
            <button class="btn" onclick="openFolder()">📁 Save folder</button>
          </div>
          <div class="action-right">
            <span id="est-size" class="est-size"></span>
            <button id="download-btn" class="btn btn-success" onclick="startDownload()">⬇ Download Now</button>
          </div>
        </div>
      </div>

      <div id="jobs-card" class="card hidden">
        <div class="panel-head">
          <h3>Downloads</h3>
          <button class="btn" onclick="openFolder()">Open Downloads Folder</button>
        </div>
        <div id="jobs-list"></div>
      </div>
    </div>

    <div id="view-history" class="hidden">
      <div class="card">
        <div class="panel-head">
          <h3>Incomplete Downloads (Resumable)</h3>
          <button class="btn" onclick="loadState()">Refresh</button>
        </div>
        <div id="incomplete-wrap"></div>
      </div>
      <div class="card">
        <div class="panel-head">
          <h3>Recent History</h3>
          <button class="btn" onclick="openFolder()">Open Save Folder</button>
        </div>
        <div id="history-wrap"></div>
      </div>
    </div>
  </div>

  <div id="settings-modal" class="modal-backdrop" onclick="if(event.target===this) closeSettings()">
    <div class="modal">
      <h2>Sign In &amp; Settings</h2>
      <p id="modal-reason">Connect a browser where you're signed into YouTube, pick a cookies.txt file, or set an alternate API URL.</p>

      <div class="field">
        <label>Save Downloads To</label>
        <div style="display:flex;gap:8px;">
          <input id="cfg-output-dir" type="text" placeholder="/path/to/Downloads" />
          <button class="btn btn-primary" onclick="saveSettings({output_dir: val('cfg-output-dir')})">Save</button>
        </div>
      </div>

      <div class="field">
        <label>Option 1 — Use a signed-in browser (easiest)</label>
        <div id="browser-chips" class="chip-row"></div>
      </div>

      <div class="field">
        <label>Option 2 — Use an exported cookies.txt file</label>
        <div class="chip-row" style="margin-bottom:8px;">
          <a class="btn" id="yt-link" target="_blank" rel="noopener">Open YouTube</a>
          <a class="btn" id="guide-link" target="_blank" rel="noopener">How to export cookies.txt</a>
        </div>
        <div style="display:flex;gap:8px;">
          <input id="cfg-cookies-file" type="text" placeholder="/home/you/Downloads/www.youtube.com_cookies.txt" />
          <button class="btn btn-primary" onclick="saveSettings({cookies_file: val('cfg-cookies-file')})">Use File</button>
        </div>
      </div>

      <div class="field">
        <label>Option 3 — Alternate API instance (optional, no cookies)</label>
        <div style="display:flex;gap:8px;">
          <input id="cfg-api-url" type="text" placeholder="https://... (cobalt: / piped: / invidious:)" />
          <button class="btn" onclick="saveSettings({api_instance: val('cfg-api-url')})">Add</button>
        </div>
      </div>

      <div id="modal-alert" class="alert"></div>
      <div style="display:flex;justify-content:space-between;margin-top:16px;gap:8px;">
        <button class="btn btn-danger" onclick="saveSettings({clear: true})">Clear Auth</button>
        <button class="btn" onclick="closeSettings()">Close</button>
      </div>
    </div>
  </div>

  <script>
    const state = {
      appState: null,
      video: null,
      filter: "all",
      mode: "merge",
      selectedVideoId: null,
      selectedAudioKey: "mp3-320",
      loadingTimer: null,
      loadingStart: 0,
      pollTimer: null,
    };

    const $ = (id) => document.getElementById(id);
    const val = (id) => $(id).value.trim();

    function applyTheme(theme) {
      document.documentElement.setAttribute("data-theme", theme);
      localStorage.setItem("ytdl_theme", theme);
      $("theme-btn").textContent = theme === "dark" ? "☀️ Light" : "🌙 Dark";
    }
    function initTheme() {
      const saved = localStorage.getItem("ytdl_theme");
      if (saved === "light" || saved === "dark") return applyTheme(saved);
      const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      applyTheme(prefersDark ? "dark" : "light");
    }
    function toggleTheme() {
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      applyTheme(cur === "dark" ? "light" : "dark");
    }

    function fmtBytes(n) {
      if (n == null || n < 0) return "?";
      const units = ["B", "KiB", "MiB", "GiB"];
      let v = n;
      for (let i = 0; i < units.length; i++) {
        if (v < 1024 || i === units.length - 1) return i === 0 ? `${Math.round(v)} B` : `${v.toFixed(1)} ${units[i]}`;
        v /= 1024;
      }
      return `${n} B`;
    }
    function fmtDuration(sec) {
      if (sec == null) return "--:--";
      const h = Math.floor(sec / 3600);
      const m = Math.floor((sec % 3600) / 60);
      const s = sec % 60;
      const pad = (x) => String(x).padStart(2, "0");
      return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
    }
    function esc(s) {
      return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    }
    function showAlert(id, msg, kind = "error") {
      const el = $(id);
      if (!msg) { el.className = "alert"; el.textContent = ""; return; }
      el.className = `alert show alert-${kind}`;
      el.textContent = msg;
    }

    function switchTab(tab) {
      $("tab-studio").classList.toggle("active", tab === "studio");
      $("tab-history").classList.toggle("active", tab === "history");
      $("view-studio").classList.toggle("hidden", tab !== "studio");
      $("view-history").classList.toggle("hidden", tab !== "history");
      if (tab === "history") loadState();
    }

    function authLabel(cfg) {
      if (cfg.cookies_from_browser) return `✓ Auth: ${cfg.cookies_from_browser}`;
      if (cfg.cookies_file_name) return `✓ ${cfg.cookies_file_name}`;
      if ((cfg.cobalt_instances?.length || 0) + (cfg.piped_instances?.length || 0) + (cfg.invidious_instances?.length || 0) > 0) return "✓ API Backend";
      return "Sign In / Settings";
    }

    async function api(path, opts = {}) {
      const res = await fetch(path, {
        headers: { "Content-Type": "application/json" },
        ...opts,
      });
      const data = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, data };
    }

    async function loadState() {
      const { ok, data } = await api("/api/state");
      if (!ok) return;
      state.appState = data;
      const cfg = data.config;
      $("auth-btn").textContent = authLabel(cfg);
      $("cfg-output-dir").value = cfg.output_dir || "";
      $("yt-link").href = data.youtube_login_url;
      $("guide-link").href = data.cookies_guide_url;

      const chips = $("browser-chips");
      chips.innerHTML = "";
      (data.browsers || []).forEach((b) => {
        const btn = document.createElement("button");
        btn.className = "btn btn-primary";
        btn.textContent = `Use ${b}`;
        btn.onclick = () => saveSettings({ cookies_from_browser: b });
        chips.appendChild(btn);
      });
      if (!data.browsers?.length) chips.innerHTML = '<span class="row-sub">No supported browsers detected.</span>';

      renderIncomplete(data.incomplete || []);
      renderHistory(data.history || []);
      if (data.initial_url && !$("url-input").value) {
        $("url-input").value = data.initial_url;
        fetchFormats();
      }
    }

    function renderIncomplete(items) {
      const wrap = $("incomplete-wrap");
      if (!items.length) { wrap.innerHTML = '<div class="empty">No incomplete downloads.</div>'; return; }
      wrap.innerHTML = `<table><thead><tr><th>File</th><th>Progress</th><th>Backend</th><th></th></tr></thead><tbody>${
        items.map((it) => {
          const pct = it.total ? `${((it.downloaded / it.total) * 100).toFixed(1)}%` : fmtBytes(it.downloaded);
          return `<tr><td>${esc(it.file)}</td><td>${esc(pct)}</td><td>${esc(it.backend)}</td><td><button class="btn btn-primary" onclick="resumeJob('${esc(it.state_path)}')">Resume</button></td></tr>`;
        }).join("")
      }</tbody></table>`;
    }

    function renderHistory(items) {
      const wrap = $("history-wrap");
      if (!items.length) { wrap.innerHTML = '<div class="empty">Your download history will show up here.</div>'; return; }
      wrap.innerHTML = `<table><thead><tr><th>When</th><th>Title</th><th>Status</th><th>Backend</th><th>Size</th></tr></thead><tbody>${
        items.map((it) => `<tr><td>${esc(it.timestamp_iso)}</td><td>${esc(it.title)}</td><td><span class="pill pill-green">${esc(it.status)}</span></td><td>${esc(it.backend_name)}</td><td>${fmtBytes(it.total_size || it.bytes_downloaded)}</td></tr>`).join("")
      }</tbody></table>`;
    }

    function openSettings(reason = "") {
      $("modal-reason").textContent = reason || "Connect a browser where you're signed into YouTube, pick a cookies.txt file, or set an alternate API URL.";
      showAlert("modal-alert", "");
      $("settings-modal").classList.add("open");
    }
    function closeSettings() { $("settings-modal").classList.remove("open"); }

    async function saveSettings(payload) {
      showAlert("modal-alert", "");
      const { ok, data } = await api("/api/auth", { method: "POST", body: JSON.stringify(payload) });
      if (!ok) {
        showAlert("modal-alert", data.error || "Could not save settings.", "error");
        return;
      }
      state.appState = data;
      $("auth-btn").textContent = authLabel(data.config);
      showAlert("modal-alert", "Saved! Ready to fetch.", "success");
      if ($("url-input").value.trim() && (payload.cookies_from_browser || payload.cookies_file || payload.api_instance)) {
        closeSettings();
        fetchFormats();
      }
    }

    function startShimmer() {
      $("loading-card").classList.remove("hidden");
      $("video-card").classList.add("hidden");
      $("picker-section").classList.add("hidden");
      $("fetch-btn").disabled = true;
      state.loadingStart = performance.now();
      clearInterval(state.loadingTimer);
      state.loadingTimer = setInterval(() => {
        const s = ((performance.now() - state.loadingStart) / 1000).toFixed(1);
        $("loading-label").textContent = `Fetching video & audio formats... (${s}s)`;
      }, 100);
    }
    function stopShimmer() {
      clearInterval(state.loadingTimer);
      $("loading-card").classList.add("hidden");
      $("fetch-btn").disabled = false;
    }

    async function fetchFormats() {
      const url = val("url-input");
      if (!url) return showAlert("url-alert", "Paste a YouTube link first.", "error");
      showAlert("url-alert", "");
      startShimmer();
      const { ok, status, data } = await api("/api/fetch", {
        method: "POST",
        body: JSON.stringify({ url }),
      });
      stopShimmer();
      if (status === 401 && data.auth_required) {
        showAlert("url-alert", "YouTube asked you to sign in first. Choose a browser or cookies.txt in the popup.", "info");
        openSettings("YouTube asked for sign-in before sharing this video's formats.");
        return;
      }
      if (!ok) {
        showAlert("url-alert", data.error || "Could not fetch formats.", "error");
        return;
      }
      state.video = data;
      renderVideo(data);
    }

    function getFilteredVideos() {
      if (!state.video) return [];
      const v = state.video.video_formats || [];
      const p = state.video.progressive_formats || [];
      if (state.filter === "with_sound") return p;
      if (state.filter === "video_only") return v;
      return [...v, ...p];
    }

    function findSelectedVideo() {
      if (!state.video || !state.selectedVideoId || state.selectedVideoId === "__none__") return null;
      return [...(state.video.video_formats || []), ...(state.video.progressive_formats || [])]
        .find((f) => f.format_id === state.selectedVideoId) || null;
    }

    function buildAudioChoices() {
      const raw = state.video?.audio_formats || [];
      const best = raw[0] || null;
      const out = [];
      if (best) {
        for (const br of [320, 192, 128]) {
          out.push({ key: `mp3-${br}`, title: `MP3 ${br} kbps`, sub: `Converted from ${best.codec_label}`, size: best.filesize, format_id: best.format_id, mp3_bitrate: br });
        }
      }
      for (const a of raw) {
        const abr = a.abr_kbps ? `${Math.round(a.abr_kbps)} kbps` : "Audio";
        const drc = a.is_drc ? " • DRC" : "";
        out.push({ key: `raw-${a.format_id}`, title: abr, sub: `${a.codec_label} • ${a.ext}${a.language ? " • " + a.language : ""}${drc}`, size: a.filesize, format_id: a.format_id, mp3_bitrate: 192 });
      }
      return out;
    }

    function renderVideo(info) {
      $("video-card").classList.remove("hidden");
      $("picker-section").classList.remove("hidden");
      $("video-thumb").src = info.thumbnail_url || "";
      $("video-title").textContent = info.title;
      $("video-uploader").textContent = info.uploader;
      $("video-duration").textContent = fmtDuration(info.duration_seconds);
      $("video-backend").textContent = `Fastest: ${info.backend_name}`;
      $("video-counts").textContent = `${info.video_formats.length} video • ${info.progressive_formats.length} with sound • ${info.audio_formats.length} audio`;

      const vids = getFilteredVideos();
      state.selectedVideoId = vids[0]?.format_id || "__none__";
      const audios = buildAudioChoices();
      state.selectedAudioKey = audios[0]?.key || null;
      renderPickers();
    }

    function setFilter(f) {
      state.filter = f;
      document.querySelectorAll("#filter-seg button").forEach((b) => b.classList.toggle("active", b.dataset.filter === f));
      const vids = getFilteredVideos();
      if (!vids.some((x) => x.format_id === state.selectedVideoId)) {
        state.selectedVideoId = vids[0]?.format_id || (f === "all" ? "__none__" : null);
      }
      renderPickers();
    }

    function setMode(m) {
      state.mode = m;
      document.querySelectorAll("#mode-seg button").forEach((b) => b.classList.toggle("active", b.dataset.mode === m));
      renderPickers();
    }

    function renderPickers() {
      const vids = getFilteredVideos();
      const vlist = $("video-list");
      vlist.innerHTML = "";
      if (!vids.length) {
        vlist.innerHTML = '<div class="empty">No video streams match this filter.</div>';
      } else {
        for (const f of vids) {
          const hasSound = f.kind === "progressive";
          const div = document.createElement("div");
          div.className = `row-item ${state.selectedVideoId === f.format_id ? "selected" : ""}`;
          div.innerHTML = `
            <div class="row-left">
              <span class="res-badge">${esc(f.resolution_label)}</span>
              <div>
                <div style="font-weight:600;font-size:13px;">${esc(f.codec_label)} • ${esc(f.ext)}</div>
                <div class="row-sub">${hasSound ? "Ready to play immediately" : "High quality — pairs with audio"}</div>
              </div>
            </div>
            <div class="row-right">
              <span class="pill ${hasSound ? "pill-green" : ""}">${hasSound ? "Has sound" : "No sound"}</span>
              <span>${fmtBytes(f.filesize)}</span>
            </div>`;
          div.onclick = () => { state.selectedVideoId = f.format_id; renderPickers(); };
          vlist.appendChild(div);
        }
      }
      if (state.filter === "all") {
        const skip = document.createElement("div");
        skip.className = `row-item ${state.selectedVideoId === "__none__" ? "selected" : ""}`;
        skip.innerHTML = `<div class="row-left"><span class="res-badge">MP3</span><div><div style="font-weight:600;font-size:13px;">Audio only (skip video)</div><div class="row-sub">Smallest &amp; fastest download</div></div></div>`;
        skip.onclick = () => { state.selectedVideoId = "__none__"; renderPickers(); };
        vlist.appendChild(skip);
      }

      const selVideo = findSelectedVideo();
      const hasEmbeddedSound = selVideo && selVideo.kind === "progressive";
      const alist = $("audio-list");
      const banner = $("audio-banner");
      const pill = $("audio-status-pill");
      const audios = buildAudioChoices();

      if (hasEmbeddedSound) {
        alist.classList.add("dimmed");
        pill.className = "pill pill-green";
        pill.textContent = "Included";
        banner.className = "alert show alert-success";
        banner.textContent = state.mode === "merge"
          ? "Selected video already includes sound — no separate audio download needed!"
          : "MP3 will be extracted directly from this video — no extra download!";
      } else {
        alist.classList.remove("dimmed");
        pill.className = "pill hidden";
        banner.className = "alert";
      }

      alist.innerHTML = "";
      for (const a of audios) {
        const div = document.createElement("div");
        div.className = `row-item ${state.selectedAudioKey === a.key ? "selected" : ""}`;
        div.innerHTML = `
          <div class="row-left">
            <span class="res-badge">${esc(a.key.startsWith("mp3") ? "MP3" : "RAW")}</span>
            <div>
              <div style="font-weight:600;font-size:13px;">${esc(a.title)}</div>
              <div class="row-sub">${esc(a.sub)}</div>
            </div>
          </div>
          <div class="row-right">${fmtBytes(a.size)}</div>`;
        div.onclick = () => { state.selectedAudioKey = a.key; renderPickers(); };
        alist.appendChild(div);
      }

      let est = 0;
      const selAudio = audios.find((a) => a.key === state.selectedAudioKey);
      if (selVideo && state.mode !== "audio_only") est += selVideo.filesize || 0;
      if (hasEmbeddedSound && state.mode === "audio_only") est += selVideo.filesize || 0;
      if (!hasEmbeddedSound && selAudio && (state.mode !== "merge" || selVideo)) est += selAudio.size || 0;
      $("est-size").textContent = est > 0 ? `Est. ${fmtBytes(est)}` : "";
    }

    async function startDownload() {
      if (!state.video) return;
      const selAudio = buildAudioChoices().find((a) => a.key === state.selectedAudioKey);
      const payload = {
        url: state.video.url,
        video_format_id: state.selectedVideoId,
        audio_format_id: selAudio?.format_id || null,
        mp3_bitrate_kbps: selAudio?.mp3_bitrate || 192,
        output_mode: state.mode,
      };
      const { ok, data } = await api("/api/download", { method: "POST", body: JSON.stringify(payload) });
      if (!ok) return showAlert("url-alert", data.error || "Could not start download.", "error");
      $("jobs-card").classList.remove("hidden");
      pollJobs();
      if (!state.pollTimer) state.pollTimer = setInterval(pollJobs, 400);
    }

    async function pauseJob(jobId) {
      await api("/api/pause", { method: "POST", body: JSON.stringify({ job_id: jobId }) });
      pollJobs();
    }

    async function resumeJob(statePath) {
      const { ok, data } = await api("/api/resume", { method: "POST", body: JSON.stringify({ state_path: statePath }) });
      if (!ok) return alert(data.error || "Could not resume.");
      switchTab("studio");
      $("jobs-card").classList.remove("hidden");
      pollJobs();
      if (!state.pollTimer) state.pollTimer = setInterval(pollJobs, 400);
    }

    async function pollJobs() {
      const { ok, data } = await api("/api/jobs");
      if (!ok) return;
      const jobs = data.jobs || [];
      if (!jobs.length) return;
      $("jobs-card").classList.remove("hidden");
      $("jobs-list").innerHTML = jobs.map((j) => {
        const vPct = j.video.percent || 0;
        const aPct = j.audio.status === "included" ? 100 : (j.audio.percent || 0);
        const aText = j.audio.status === "included"
          ? "Included in video"
          : (j.audio.status === "skipped" ? "Skipped" : `${aPct.toFixed(0)}% • ${fmtBytes(j.audio.speed_bps)}/s`);
        const vText = j.video.status === "skipped" ? "Skipped" : `${vPct.toFixed(0)}% • ${fmtBytes(j.video.speed_bps)}/s`;
        const pillCls = j.status === "completed" ? "pill-green" : ((j.status === "failed" || j.status === "paused") ? "pill-warn" : "pill-blue");
        const actions = j.status === "downloading"
          ? `<button class="btn" onclick="pauseJob('${esc(j.job_id)}')">Pause</button>`
          : (j.status === "completed"
              ? `<button class="btn" data-folder="${esc(j.output_dir || "")}" onclick="openFolder(this.dataset.folder)">Open Folder</button>`
              : (j.status === "paused" || j.status === "failed"
                  ? `<button class="btn btn-primary" onclick="switchTab('history')">Resume in History</button>`
                  : ""));
        return `<div class="job-card">
          <div class="job-head">
            <span class="job-title">${esc(j.title)}</span>
            <span class="pill ${pillCls}">${esc(j.status)}</span>
          </div>
          <div class="bar-row"><span>Video</span><div class="bar-track"><div class="bar-fill ${j.video.status === "done" ? "done" : ""}" style="width:${vPct}%"></div></div><span>${esc(vText)}</span></div>
          <div class="bar-row"><span>Audio</span><div class="bar-track"><div class="bar-fill ${j.audio.status === "done" || j.audio.status === "included" ? "done" : ""}" style="width:${aPct}%"></div></div><span>${esc(aText)}</span></div>
          <div class="job-msg"><span>${esc(j.message)}</span>${actions}</div>
        </div>`;
      }).join("");

      const anyActive = jobs.some((j) => j.status === "queued" || j.status === "downloading" || j.status === "merging");
      if (!anyActive && state.pollTimer) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
      }
    }

    async function openFolder(folderPath) {
      const payload = folderPath ? { path: folderPath } : {};
      await api("/api/open-folder", { method: "POST", body: JSON.stringify(payload) });
    }

    $("url-input").addEventListener("keydown", (e) => { if (e.key === "Enter") fetchFormats(); });
    initTheme();
    loadState();
  </script>
</body>
</html>
"""


def render_index_html() -> str:
    """Return the self-contained HTML for the ytdl Web Studio."""
    return _INDEX_HTML
