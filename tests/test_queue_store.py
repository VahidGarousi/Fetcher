"""Tests for WAL SQLite QueueStore, segments, archive dedup, and crash recovery."""

from pathlib import Path

from ytdl.queue_store import QueueStore, SegmentRecord


def test_queue_store_crash_recovery_and_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "queue.db"
    store = QueueStore(db_path)
    job = store.add_job(
        url="https://youtube.com/watch?v=abc",
        title="Test Video",
        output_dir=str(tmp_path),
        sub_langs=("fa", "en"),
        dual_subs=True,
        media_id="abc",
    )
    store.update_job(job.job_id, status="downloading", downloaded_bytes=1024, total_bytes=4096)
    store.upsert_segment(
        SegmentRecord(
            job_id=job.job_id,
            segment_index=0,
            start_byte=0,
            end_byte=2047,
            downloaded_bytes=1024,
            completed=False,
        )
    )
    store.mark_archived("abc", title="Test Video", source_url=job.url)
    store.update_settings({"speed_limit_bps": 500_000, "language": "fa"})
    store.close()

    reopened = QueueStore(db_path, recover_inflight=True)
    recovered = reopened.get_job(job.job_id)
    assert recovered is not None
    assert recovered.status == "paused"
    assert recovered.downloaded_bytes == 1024
    assert recovered.sub_langs == ("fa", "en")
    assert recovered.dual_subs is True

    segs = reopened.list_segments(job.job_id)
    assert len(segs) == 1 and segs[0].downloaded_bytes == 1024
    assert reopened.is_archived("abc") is True
    assert reopened.is_archived("xyz") is False
    assert reopened.get_settings()["speed_limit_bps"] == 500_000
    assert reopened.get_settings()["language"] == "fa"
    reopened.close()


def test_queue_store_filter_and_remove(tmp_path: Path) -> None:
    store = QueueStore(tmp_path / "queue.db")
    a = store.add_job(url="https://a", category="audio", output_dir=str(tmp_path))
    b = store.add_job(url="https://b", category="video", output_dir=str(tmp_path))
    store.update_job(a.job_id, status="completed")

    assert [j.job_id for j in store.list_jobs(category="audio")] == [a.job_id]
    assert [j.job_id for j in store.list_jobs(status="queued")] == [b.job_id]
    assert store.remove_job(a.job_id) is True
    assert store.remove_job(a.job_id) is False
    store.close()
