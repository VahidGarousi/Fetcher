"""End-to-end tests for DaemonService and NDJSON Unix socket server."""

import json
from pathlib import Path
import socket
import stat
import threading

from ytdl.daemon import DaemonService, serve_unix
from ytdl.queue_store import QueueStore


def _rpc(sock_path: Path, req: dict[str, object]) -> dict[str, object]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(str(sock_path))
        s.sendall((json.dumps(req) + "\n").encode("utf-8"))
        data = b""
        while not data.endswith(b"\n"):
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
    return json.loads(data.decode("utf-8"))


def test_unix_daemon_lifecycle_and_permissions(tmp_path: Path) -> None:
    store = QueueStore(tmp_path / "queue.db")
    service = DaemonService(store)
    sock_path = tmp_path / "ytdl.sock"
    server = serve_unix(sock_path, service)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        mode = stat.S_IMODE(sock_path.stat().st_mode)
        assert mode == 0o600

        ping = _rpc(sock_path, {"id": 1, "method": "ping"})
        assert ping["ok"] is True

        added = _rpc(
            sock_path,
            {
                "id": 2,
                "method": "add_job",
                "params": {"url": "https://youtube.com/watch?v=abc", "title": "Clip"},
            },
        )
        assert added["ok"] is True
        job_id = added["result"]["job_id"]  # type: ignore[index]

        paused = _rpc(sock_path, {"id": 3, "method": "pause_job", "params": {"job_id": job_id}})
        assert paused["result"]["status"] == "paused"  # type: ignore[index]

        resumed = _rpc(sock_path, {"id": 4, "method": "resume_job", "params": {"job_id": job_id}})
        assert resumed["result"]["status"] == "queued"  # type: ignore[index]

        listed = _rpc(sock_path, {"id": 5, "method": "list_jobs"})
        assert len(listed["result"]) == 1  # type: ignore[arg-type]

        unknown = _rpc(sock_path, {"id": 6, "method": "does_not_exist"})
        assert unknown["ok"] is False

        cancelled = _rpc(sock_path, {"id": 7, "method": "cancel_job", "params": {"job_id": job_id}})
        assert cancelled["result"]["status"] == "cancelled"  # type: ignore[index]

        removed = _rpc(sock_path, {"id": 8, "method": "remove_job", "params": {"job_id": job_id}})
        assert removed["result"]["removed"] is True  # type: ignore[index]
    finally:
        server.shutdown()
        server.server_close()
        store.close()
