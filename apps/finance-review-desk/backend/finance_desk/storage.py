"""Durable application intents and local effects, independent of Studio storage."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from eva_workflow_sdk import DecisionRequest, EventPage, ReviewRecord

from .web import DeskError


def now() -> str:
    return datetime.now(UTC).isoformat()


def encode(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Store:
    def __init__(self, path: str | Path, release_id: str, release_digest: str):
        self.path = Path(path)
        self.release = (release_id, release_digest)
        with self.write() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS desk_release "
                "(singleton INTEGER PRIMARY KEY CHECK (singleton = 1), id TEXT, digest TEXT)"
            )
            db.execute("INSERT OR IGNORE INTO desk_release VALUES (1, ?, ?)", self.release)
            saved = db.execute("SELECT id, digest FROM desk_release").fetchone()
            if tuple(saved) != self.release:
                raise ValueError("Use a desk database pinned to this generated release.")
            db.execute("""
                CREATE TABLE IF NOT EXISTS assessments (
                    id TEXT PRIMARY KEY, team TEXT NOT NULL, subject TEXT NOT NULL,
                    request_key TEXT NOT NULL, inputs TEXT NOT NULL, supersedes TEXT,
                    created_at TEXT NOT NULL, intent_state TEXT NOT NULL,
                    run_id TEXT, error TEXT, cursor TEXT, has_more INTEGER NOT NULL DEFAULT 0,
                    reconciliation_required INTEGER NOT NULL DEFAULT 0, snapshot TEXT,
                    cursor_sequence INTEGER, last_observed_status TEXT,
                    last_observed_review_status TEXT, observation_started TEXT,
                    UNIQUE (team, request_key), UNIQUE (team, run_id)
                )
                """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    assessment_id TEXT NOT NULL REFERENCES assessments(id),
                    review_id TEXT NOT NULL, request_key TEXT NOT NULL, subject TEXT NOT NULL,
                    packet_digest TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT NOT NULL,
                    created_at TEXT NOT NULL, intent_state TEXT NOT NULL, error TEXT,
                    PRIMARY KEY (assessment_id, request_key)
                )
                """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    assessment_id TEXT NOT NULL REFERENCES assessments(id),
                    event_id TEXT NOT NULL, sequence INTEGER NOT NULL, body TEXT NOT NULL,
                    PRIMARY KEY (assessment_id, event_id), UNIQUE (assessment_id, sequence)
                )
                """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS handoffs (
                    assessment_id TEXT NOT NULL REFERENCES assessments(id),
                    team TEXT NOT NULL, run_id TEXT NOT NULL, body TEXT NOT NULL,
                    PRIMARY KEY (team, run_id), UNIQUE (assessment_id)
                )
                """)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self.connection() as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def get(self, team: str, assessment_id: str) -> sqlite3.Row | None:
        with self.connection() as db:
            return cast(
                sqlite3.Row | None,
                db.execute(
                    "SELECT * FROM assessments WHERE team=? AND id=?", (team, assessment_id)
                ).fetchone(),
            )

    def list(self, team: str) -> list[sqlite3.Row]:
        with self.connection() as db:
            return db.execute(
                "SELECT * FROM assessments WHERE team=? ORDER BY created_at DESC, id LIMIT 200",
                (team,),
            ).fetchall()

    def prepare(
        self, team: str, subject: str, key: str, inputs: dict[str, Any], supersedes: str | None
    ) -> tuple[sqlite3.Row, bool]:
        with self.write() as db:
            inserted = db.execute(
                """
                INSERT INTO assessments
                    (id,team,subject,request_key,inputs,supersedes,created_at,intent_state)
                VALUES (?,?,?,?,?,?,?,'prepared')
                ON CONFLICT(team,request_key) DO NOTHING
                """,
                ("asm_" + uuid4().hex, team, subject, key, encode(inputs), supersedes, now()),
            )
            row = db.execute(
                "SELECT * FROM assessments WHERE team=? AND request_key=?", (team, key)
            ).fetchone()
            assert row is not None
            return row, inserted.rowcount == 1

    def run_outcome(
        self, row: sqlite3.Row, state: str, error: dict[str, str] | None, run_id: str | None = None
    ) -> None:
        with self.write() as db:
            db.execute(
                """
                UPDATE assessments SET intent_state=?, error=?, run_id=?
                WHERE id=? AND run_id IS NULL AND (
                    ? = 'accepted' OR intent_state != 'unknown' OR ? = 'unknown'
                )
                """,
                (state, encode(error) if error else None, run_id, row["id"], state, state),
            )

    def prepare_decision(
        self, row: sqlite3.Row, review_id: str, subject: str, request: DecisionRequest
    ) -> sqlite3.Row:
        with self.write() as db:
            pending = db.execute(
                """
                SELECT 1 FROM decisions WHERE assessment_id=? AND review_id=?
                    AND request_key!=? AND intent_state IN ('prepared','unknown')
                """,
                (row["id"], review_id, request.idempotency_key),
            ).fetchone()
            if pending is not None:
                raise DeskError(
                    409,
                    "decision_unresolved",
                    "Recover the original decision intent before making a new one.",
                )
            db.execute(
                """
                INSERT INTO decisions
                    (assessment_id,review_id,request_key,subject,packet_digest,decision,reason,
                     created_at,intent_state)
                VALUES (?,?,?,?,?,?,?,?,'prepared')
                ON CONFLICT(assessment_id,request_key) DO NOTHING
                """,
                (
                    row["id"],
                    review_id,
                    request.idempotency_key,
                    subject,
                    request.packet_digest,
                    request.decision,
                    request.reason,
                    now(),
                ),
            )
            saved = db.execute(
                "SELECT * FROM decisions WHERE assessment_id=? AND request_key=?",
                (row["id"], request.idempotency_key),
            ).fetchone()
            assert saved is not None
            return cast(sqlite3.Row, saved)

    def decision_outcome(
        self, assessment_id: str, key: str, state: str, error: dict[str, str] | None
    ) -> None:
        with self.write() as db:
            db.execute(
                """
                UPDATE decisions SET intent_state=?, error=?
                WHERE assessment_id=? AND request_key=? AND intent_state!='accepted'
                AND (intent_state != 'unknown' OR ? = 'unknown')
                """,
                (state, encode(error) if error else None, assessment_id, key, state),
            )

    def acknowledge_decision(self, assessment_id: str, review: ReviewRecord) -> None:
        decision = review.decision
        if decision is None:
            return
        with self.write() as db:
            db.execute(
                """
                UPDATE decisions SET intent_state='accepted',error=NULL
                WHERE assessment_id=? AND review_id=? AND request_key=? AND subject=?
                AND packet_digest=? AND decision=? AND reason=? AND intent_state!='accepted'
                """,
                (
                    assessment_id,
                    review.packet.id,
                    decision.idempotency_key,
                    decision.reviewer,
                    decision.packet_digest,
                    decision.decision,
                    decision.reason,
                ),
            )

    def save_handoff(self, row: sqlite3.Row, handoff: dict[str, Any]) -> None:
        with self.write() as db:
            db.execute(
                "INSERT INTO handoffs VALUES (?,?,?,?) ON CONFLICT(team,run_id) DO NOTHING",
                (row["id"], row["team"], row["run_id"], encode(handoff)),
            )

    def expire_events(self, row: sqlite3.Row) -> None:
        with self.write() as db:
            db.execute(
                "UPDATE assessments SET reconciliation_required=1 WHERE id=? AND cursor IS ?",
                (row["id"], row["cursor"]),
            )

    def save_events(
        self, row: sqlite3.Row, page: EventPage, snapshot: dict[str, Any] | None
    ) -> bool:
        with self.write() as db:
            current = db.execute(
                "SELECT cursor,reconciliation_required FROM assessments WHERE id=?", (row["id"],)
            ).fetchone()
            if tuple(current) != (row["cursor"], row["reconciliation_required"]):
                return False
            sequence = row["cursor_sequence"]
            if page.events and snapshot is None and sequence is not None:
                if page.events[0].sequence > sequence + 1:
                    raise ValueError("Event page skipped a sequence.")
                if page.events[-1].sequence <= sequence:
                    for event in page.events:
                        prior = db.execute(
                            "SELECT body FROM events WHERE assessment_id=? AND event_id=?",
                            (row["id"], event.event_id),
                        ).fetchone()
                        if prior is None or prior["body"] != encode(event.model_dump(mode="json")):
                            raise ValueError("Event history changed.")
                    return True
            if page.events:
                sequence = page.events[-1].sequence
            elif snapshot is not None:
                sequence = None
            for event in page.events:
                body = encode(event.model_dump(mode="json"))
                prior = db.execute(
                    "SELECT body FROM events WHERE assessment_id=? AND event_id=?",
                    (row["id"], event.event_id),
                ).fetchone()
                if prior is None:
                    db.execute(
                        "INSERT INTO events VALUES (?,?,?,?)",
                        (row["id"], event.event_id, event.sequence, body),
                    )
                elif prior["body"] != body:
                    raise ValueError("Event identity changed.")
            db.execute(
                """
                UPDATE assessments SET cursor=?,has_more=?,reconciliation_required=0,
                    snapshot=COALESCE(?,snapshot),cursor_sequence=? WHERE id=?
                """,
                (
                    page.next_cursor,
                    page.has_more,
                    encode(snapshot) if snapshot else None,
                    sequence,
                    row["id"],
                ),
            )
            return True

    def record_observation(
        self, row: sqlite3.Row, status: str, review_status: str | None, started: str
    ) -> None:
        with self.write() as db:
            db.execute(
                """
                UPDATE assessments
                SET last_observed_status=?,last_observed_review_status=?,observation_started=?
                WHERE id=? AND (observation_started IS NULL OR observation_started<=?)
                """,
                (status, review_status, started, row["id"], started),
            )

    def view(self, row: sqlite3.Row, *, subject: str | None = None) -> dict[str, Any]:
        summary = subject is None
        assessment_id = row["id"]
        with self.connection() as db, db:
            db.execute("BEGIN")
            latest = db.execute("SELECT * FROM assessments WHERE id=?", (assessment_id,)).fetchone()
            assert latest is not None
            handoff = db.execute(
                "SELECT body FROM handoffs WHERE assessment_id=?", (assessment_id,)
            ).fetchone()
            count = db.execute(
                "SELECT COUNT(*) FROM events WHERE assessment_id=?", (assessment_id,)
            ).fetchone()[0]
            events = (
                []
                if summary
                else db.execute(
                    "SELECT body FROM events WHERE assessment_id=? ORDER BY sequence DESC LIMIT 100",
                    (assessment_id,),
                ).fetchall()
            )
            decisions = (
                []
                if summary
                else db.execute(
                    """
                SELECT request_key,packet_digest,decision,reason,subject,intent_state,error,created_at
                FROM decisions WHERE assessment_id=? AND subject=? ORDER BY created_at DESC LIMIT 100
                """,
                    (assessment_id, subject),
                ).fetchall()
            )
        body = {
            key: latest[key]
            for key in (
                "id",
                "request_key",
                "subject",
                "team",
                "intent_state",
                "run_id",
                "created_at",
                "supersedes",
                "last_observed_status",
                "last_observed_review_status",
            )
        }
        return {
            **body,
            "inputs": json.loads(latest["inputs"]),
            "release_id": self.release[0],
            "release_digest": self.release[1],
            "run": None,
            "review": None,
            "review_summary": None,
            "handoff": json.loads(handoff[0]) if handoff else None,
            "error": json.loads(latest["error"]) if latest["error"] else None,
            "decision_intents": [
                {**dict(d), "error": json.loads(d["error"]) if d["error"] else None}
                for d in decisions
            ],
            "events": {
                "cursor": latest["cursor"],
                "count": count,
                "has_more": bool(latest["has_more"]),
                "reconciliation_required": bool(latest["reconciliation_required"]),
                "items": [json.loads(event[0]) for event in reversed(events)],
                "snapshot": json.loads(latest["snapshot"]) if latest["snapshot"] else None,
            },
        }
