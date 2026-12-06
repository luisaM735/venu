"""NFR-01 retention: diner input older than the window is deleted on schedule, and each run is recorded."""

import time
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.retention import RetentionJob
from app.sessions import SessionStore
from app.translation import Translation, TranslationService

DAY = 24 * 3600


class Recorder:
    def translate(self, text, target):
        return Translation(text, "it", target, f"<{text}>", "high", "translated")


def test_old_sessions_are_deleted_new_ones_kept():
    sessions = SessionStore()
    sessions.get("old-session")
    sessions.get("new-session")
    sessions.get("old-session").created = time.time() - DAY - 60
    assert sessions.purge(time.time() - DAY) == 1
    assert len(sessions) == 1


def test_translation_cache_forgets_menu_text_after_window():
    service = TranslationService(Recorder())
    service.translate("Pollo alla cacciatora", "en")
    assert len(service) == 1
    assert service.purge(time.time() - DAY) == 0  # still inside the window
    assert service.purge(time.time() + 1) == 1  # past the window
    assert len(service) == 0


def test_job_purges_every_target_and_records_the_run():
    sessions = SessionStore()
    service = TranslationService(Recorder())
    sessions.get("a")
    service.translate("Pulpo a la gallega", "en")
    job = RetentionJob({"sessions": sessions, "translation_cache": service}, retention_hours=24, interval_seconds=600)

    run = job.run_once(now=time.time() + DAY + 60)
    assert run.deleted == {"sessions": 1, "translation_cache": 1}
    status = job.status()
    assert status["runs_recorded"] == 1
    assert status["window_hours"] == 24
    assert status["last_run"]["deleted"] == {"sessions": 1, "translation_cache": 1}


def test_run_record_has_no_content():
    service = TranslationService(Recorder())
    service.translate("Bacalhau à Brás", "en")
    job = RetentionJob({"translation_cache": service}, retention_hours=24, interval_seconds=600)
    job.run_once(now=time.time() + DAY + 60)
    assert "Bacalhau" not in str(job.status())


def test_job_runs_on_its_own_schedule():
    sessions = SessionStore()
    job = RetentionJob({"sessions": sessions}, retention_hours=24, interval_seconds=0.05)
    job.start()
    time.sleep(0.2)
    job.stop()
    assert job.status()["runs_recorded"] >= 2


def test_server_starts_the_job():
    with TestClient(app) as client:  # runs the startup hook
        body = client.get("/api/health").json()
    assert body["retention"]["last_run"] is not None
    assert body["retention"]["window_hours"] == 24


def test_result_promises_deletion_within_the_window():
    body = TestClient(app).post(
        "/api/identify", json={"session_id": uuid.uuid4().hex, "input_type": "text", "text": "Pad Thai"}
    ).json()
    from datetime import datetime
    made = datetime.fromisoformat(body["generated_at"])
    gone = datetime.fromisoformat(body["delete_after"])
    assert (gone - made).total_seconds() == DAY
