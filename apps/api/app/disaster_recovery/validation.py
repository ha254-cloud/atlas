"""Read-only validation of a restored Atlas database and document store.

Run against an isolated restore only. It never writes to the database or the
object store, and it reports counts and identifiers, never document content.
"""

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import Engine, MetaData, Table, func, inspect, or_, select, text


@dataclass
class RestoreValidationResult:
    expected_head: str
    migration_revision: str | None = None
    migration_revisions: list[str] = field(default_factory=list)
    tenant_tables_checked: int = 0
    tenant_violations: dict[str, int] = field(default_factory=dict)
    documents_checked: int = 0
    document_failures: list[int] = field(default_factory=list)
    document_failure_reasons: dict[int, str] = field(default_factory=dict)
    measured_restore_seconds: int | None = None
    rto_seconds: int | None = None
    backup_age_seconds: int | None = None
    rpo_seconds: int | None = None
    validation_seconds: float = 0.0

    @property
    def checks(self) -> dict[str, bool]:
        return {
            "migration_head": self.migration_revisions == [self.expected_head],
            "tenant_boundary": not self.tenant_violations,
            "document_checksums": not self.document_failures,
            "rto_met": _within(self.measured_restore_seconds, self.rto_seconds),
            "rpo_met": _within(self.backup_age_seconds, self.rpo_seconds),
        }

    @property
    def passed(self) -> bool:
        return all(self.checks.values())

    def as_dict(self) -> dict:
        return {
            "passed": self.passed,
            "checks": self.checks,
            "expected_head": self.expected_head,
            "migration_revision": self.migration_revision,
            "migration_revisions": self.migration_revisions,
            "tenant_tables_checked": self.tenant_tables_checked,
            "tenant_violations": self.tenant_violations,
            "documents_checked": self.documents_checked,
            "document_failures": self.document_failures,
            "document_failure_reasons": self.document_failure_reasons,
            "measured_restore_seconds": self.measured_restore_seconds,
            "rto_seconds": self.rto_seconds,
            "backup_age_seconds": self.backup_age_seconds,
            "rpo_seconds": self.rpo_seconds,
            "validation_seconds": round(self.validation_seconds, 2),
        }


def _within(measured: int | None, limit: int | None) -> bool:
    # A target that was not supplied cannot be claimed as met.
    return measured is not None and limit is not None and measured <= limit


def validate_restore(
    engine: Engine,
    expected_head: str,
    read_object: Callable[[str], bytes],
    *,
    document_sample_limit: int = 500,
    measured_restore_seconds: int | None = None,
    rto_seconds: int | None = None,
    backup_age_seconds: int | None = None,
    rpo_seconds: int | None = None,
) -> RestoreValidationResult:
    if document_sample_limit < 1:
        raise ValueError("document_sample_limit must be at least 1")

    started = time.monotonic()
    result = RestoreValidationResult(
        expected_head=expected_head,
        measured_restore_seconds=measured_restore_seconds,
        rto_seconds=rto_seconds,
        backup_age_seconds=backup_age_seconds,
        rpo_seconds=rpo_seconds,
    )
    inspector = inspect(engine)
    with engine.connect() as connection:
        if inspector.has_table("alembic_version"):
            result.migration_revisions = list(
                connection.execute(text("SELECT version_num FROM alembic_version")).scalars()
            )
            if len(result.migration_revisions) == 1:
                result.migration_revision = result.migration_revisions[0]

        tenant_table_names = []
        for table in inspector.get_table_names():
            if "organization_id" not in {c["name"] for c in inspector.get_columns(table)}:
                continue
            tenant_table_names.append(table)

        if tenant_table_names and not inspector.has_table("organizations"):
            result.tenant_violations["__organizations_table_missing__"] = 1

        metadata = MetaData()
        organizations = (
            Table("organizations", metadata, autoload_with=connection)
            if inspector.has_table("organizations")
            else None
        )
        for table_name in tenant_table_names:
            result.tenant_tables_checked += 1
            table = Table(table_name, metadata, autoload_with=connection)
            organization_id = table.c.organization_id
            invalid_tenant = organization_id.is_(None)
            if organizations is not None:
                invalid_tenant = or_(
                    invalid_tenant,
                    ~organization_id.in_(select(organizations.c.id)),
                )
            violations = connection.execute(
                select(func.count()).select_from(table).where(invalid_tenant)
            ).scalar_one()
            if violations:
                result.tenant_violations[table_name] = int(violations)

        if inspector.has_table("documents"):
            rows = connection.execute(
                text(
                    "SELECT id, storage_path, checksum FROM documents "
                    "WHERE deleted_at IS NULL ORDER BY id LIMIT :limit"
                ),
                {"limit": document_sample_limit},
            ).all()
            for document_id, storage_path, checksum in rows:
                result.documents_checked += 1
                try:
                    digest = hashlib.sha256(read_object(storage_path)).hexdigest()
                except Exception as exc:
                    result.document_failures.append(document_id)
                    result.document_failure_reasons[document_id] = type(exc).__name__
                    continue
                if digest != checksum:
                    result.document_failures.append(document_id)
                    result.document_failure_reasons[document_id] = "ChecksumMismatch"

    result.validation_seconds = time.monotonic() - started
    return result
