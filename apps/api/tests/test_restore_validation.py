import hashlib
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, text

from app.disaster_recovery.validation import validate_restore
from scripts import validate_restore as restore_script

GOOD = b"evidence"


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    with engine.begin() as c:
        c.execute(text("CREATE TABLE alembic_version (version_num TEXT)"))
        c.execute(text("INSERT INTO alembic_version VALUES ('head1')"))
        c.execute(text("CREATE TABLE organizations (id INTEGER PRIMARY KEY)"))
        c.execute(text("INSERT INTO organizations VALUES (1)"))
        c.execute(text("CREATE TABLE claims (id INTEGER, organization_id INTEGER)"))
        c.execute(
            text(
                "CREATE TABLE documents (id INTEGER, organization_id INTEGER, "
                "storage_path TEXT, checksum TEXT, deleted_at TEXT)"
            )
        )
        c.execute(text("INSERT INTO claims VALUES (1, 1)"))
        c.execute(
            text("INSERT INTO documents VALUES (1, 1, 'a', :sum, NULL)"),
            {"sum": hashlib.sha256(GOOD).hexdigest()},
        )
    return engine


def _run(engine, read=lambda _p: GOOD, **targets):
    kwargs = {
        "measured_restore_seconds": 10,
        "rto_seconds": 60,
        "backup_age_seconds": 10,
        "rpo_seconds": 60,
    }
    kwargs.update(targets)
    return validate_restore(engine, "head1", read, **kwargs)


def test_clean_restore_passes(engine):
    result = _run(engine)

    assert result.passed
    assert result.documents_checked == 1
    assert result.tenant_tables_checked == 2


def test_checksum_mismatch_and_missing_object_fail(engine):
    mismatch = _run(engine, read=lambda _p: b"tampered")
    assert mismatch.document_failures == [1]
    assert mismatch.document_failure_reasons == {1: "ChecksumMismatch"}

    def missing(_path):
        raise FileNotFoundError

    missing_result = _run(engine, read=missing)
    assert not missing_result.passed
    assert missing_result.document_failure_reasons == {1: "FileNotFoundError"}


def test_orphaned_tenant_row_and_wrong_head_fail(engine):
    with engine.begin() as c:
        c.execute(text("INSERT INTO claims VALUES (2, NULL)"))
        c.execute(text("INSERT INTO claims VALUES (3, 999)"))
        c.execute(text("UPDATE alembic_version SET version_num = 'old'"))

    result = _run(engine)

    assert result.tenant_violations == {"claims": 2}
    assert result.checks["migration_head"] is False


def test_targets_missed_or_unsupplied_are_not_reported_as_met(engine):
    assert _run(engine, measured_restore_seconds=120).checks["rto_met"] is False
    assert _run(engine, rpo_seconds=None).checks["rpo_met"] is False


def test_multiple_database_heads_fail(engine):
    with engine.begin() as c:
        c.execute(text("INSERT INTO alembic_version VALUES ('head2')"))

    result = _run(engine)

    assert result.migration_revision is None
    assert result.migration_revisions == ["head1", "head2"]
    assert result.checks["migration_head"] is False


def test_document_sample_limit_must_be_positive(engine):
    with pytest.raises(ValueError, match="at least 1"):
        validate_restore(engine, "head1", lambda _path: GOOD, document_sample_limit=0)


def test_restore_cli_disposes_database_engine(monkeypatch):
    database_engine = MagicMock()
    monkeypatch.setattr(restore_script, "create_engine", lambda _url: database_engine)
    monkeypatch.setattr(restore_script, "_expected_head", lambda: "head1")
    monkeypatch.setattr(
        restore_script,
        "validate_restore",
        lambda *_args, **_kwargs: SimpleNamespace(
            passed=True,
            as_dict=lambda: {"passed": True},
        ),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "validate_restore",
            "--database-url",
            "sqlite://",
            "--restore-seconds",
            "10",
            "--rto-seconds",
            "60",
            "--backup-age-seconds",
            "10",
            "--rpo-seconds",
            "60",
        ],
    )

    assert restore_script.main() == 0
    database_engine.dispose.assert_called_once_with()
