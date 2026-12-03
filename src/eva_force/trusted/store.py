"""Versioned SQLite fixture storage; every transaction owns its connection."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from pathlib import Path

type EffectGuard = Callable[[], AbstractContextManager[Callable[[], None]]]


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._authorization: ContextVar[EffectGuard | None] = ContextVar(
            "effect_authorization", default=None
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as connection:
            directory = Path(__file__).with_name("migrations")
            versions = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
            ).fetchone()
            if versions is not None:
                current = connection.execute("SELECT MAX(version) FROM schema_version").fetchone()
                if current is not None and current[0] > 7:
                    raise ValueError("unsupported_schema_version")
            for migration in sorted(directory.glob("*.sql")):
                current_version = (
                    connection.execute("SELECT MAX(version) FROM schema_version").fetchone()
                    if versions is not None
                    else None
                )
                number = int(migration.name.split("_", 1)[0])
                if current_version is not None and current_version[0] >= number:
                    continue
                for statement in migration.read_text().split(";"):
                    if statement.strip():
                        connection.execute(statement)
                versions = True

    @contextmanager
    def authorized(self, guard: EffectGuard | None) -> Iterator[None]:
        """Scope a trusted HTTP authorization to this execution, never shared mutable state."""
        token = self._authorization.set(guard)
        try:
            yield
        finally:
            self._authorization.reset(token)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            guard = self._authorization.get()
            # With rollback journaling, IMMEDIATE can still wait for readers at COMMIT.
            # Acquire that lock before checking credentials, rather than letting an
            # already-validated request wait through its expiry at the commit boundary.
            connection.execute("BEGIN EXCLUSIVE" if guard is not None else "BEGIN IMMEDIATE")
            if guard is None:
                yield connection
                connection.commit()
            else:
                # Acquire SQLite first; never prevent revocation while waiting for its lock.
                # The guard checks on entry and again immediately before commit. Revocation
                # serializes with commit; expiry during the transaction rolls it back.
                with guard() as validate:
                    yield connection
                    validate()
                    connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def count(self, table: str) -> int:
        allowed = {
            "apps",
            "grants",
            "runs",
            "dispatch_intents",
            "invocations",
            "receipts",
            "candidates",
            "results",
            "events",
            "audit_events",
            "worker_launches",
            "review_packets",
            "decisions",
            "packet_views",
            "releases",
            "shared_budgets",
            "app_claims",
        }
        if table not in allowed:
            raise ValueError("unknown_table")
        with self.transaction() as connection:
            row = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            assert row is not None
            return int(row[0])
