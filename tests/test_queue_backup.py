import json

import pytest

from queue_backup import restore_jobs, team_context


ROLES = {"writer": "write", "title": "title", "description": "describe"}


def record(**changes):
    return {"title": "Konu", "brief": "Onaylı metin", "roles": list(ROLES),
            "outputs": {"writer": "Senaryo"}, **changes}


def test_restore_preserves_outputs_and_recovers_interrupted_status():
    jobs = restore_jobs(json.dumps([record(status="Çalışıyor", credentials="ignored")]), ROLES)
    job = next(iter(jobs.values()))
    assert job["outputs"] == {"writer": "Senaryo"}
    assert job["status"] == "Kısmen tamamlandı"
    assert job["failed"] == ["title", "description"]
    assert "credentials" not in job
    assert jobs == restore_jobs(json.dumps(list(jobs.values())), ROLES)


def test_retry_context_only_includes_earlier_roles():
    job = record(outputs={"writer": "Senaryo", "description": "Sonraki sonuç"})
    assert "writer: Senaryo" in team_context(job, "title")
    assert "Sonraki sonuç" not in team_context(job, "title")
    assert "Önceki ekip" not in team_context(job, "writer")


@pytest.mark.parametrize("data", [None, {}, [], [record(roles=["unknown"])],
    [record(roles=["writer", "writer"])], [record(outputs={"unknown": "x"})],
    [record(outputs={"writer": ""})], [record(title=" ")], [record()] * 21])
def test_restore_rejects_bad_backups(data):
    with pytest.raises(ValueError):
        restore_jobs(json.dumps(data), ROLES)


def test_restore_limits_input_before_parsing():
    with pytest.raises(ValueError):
        restore_jobs(b" " * 2_000_001, ROLES)
