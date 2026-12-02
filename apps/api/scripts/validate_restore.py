"""Validate an isolated restore rehearsal and print a JSON evidence record.

Usage (from apps/api, pointing at the RESTORED database, never production):

    python -m scripts.validate_restore --database-url postgresql+psycopg2://... \
        --restore-seconds 1800 --rto-seconds 14400 \
        --backup-age-seconds 3600 --rpo-seconds 86400
"""

import argparse
import json
import sys

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError

from app.disaster_recovery.validation import validate_restore
from app.documents.storage import read_file


def _expected_head() -> str:
    heads = ScriptDirectory.from_config(Config("alembic.ini")).get_heads()
    if len(heads) != 1:
        raise ValueError(f"Expected exactly one Alembic head, found {len(heads)}")
    return heads[0]


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def _non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--restore-seconds", type=_non_negative_int, required=True)
    parser.add_argument("--rto-seconds", type=_non_negative_int, required=True)
    parser.add_argument("--backup-age-seconds", type=_non_negative_int, required=True)
    parser.add_argument("--rpo-seconds", type=_non_negative_int, required=True)
    parser.add_argument("--document-sample", type=_positive_int, default=500)
    args = parser.parse_args()
    engine: Engine | None = None
    try:
        engine = create_engine(args.database_url)
        result = validate_restore(
            engine,
            _expected_head(),
            read_file,
            document_sample_limit=args.document_sample,
            measured_restore_seconds=args.restore_seconds,
            rto_seconds=args.rto_seconds,
            backup_age_seconds=args.backup_age_seconds,
            rpo_seconds=args.rpo_seconds,
        )
    except (OSError, SQLAlchemyError, ValueError) as exc:
        print(
            json.dumps({"error": type(exc).__name__, "message": str(exc)}),
            file=sys.stderr,
        )
        return 2
    finally:
        if engine is not None:
            engine.dispose()
    print(json.dumps(result.as_dict(), indent=2, sort_keys=True))
    return 0 if result.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
