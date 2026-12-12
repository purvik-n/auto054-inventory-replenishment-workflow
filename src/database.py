"""SQLite persistence layer for processed events, replenishment drafts, and logs."""

from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from src.models import (
    LOG_DRAFT_APPROVED,
    LOG_DRAFT_REJECTED,
    LOG_SYSTEM,
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
)

def get_default_db_path() -> Path:
    """Resolve the active SQLite database path from INVENTORY_DB_PATH or default data dir."""
    return Path(
        os.environ.get(
            "INVENTORY_DB_PATH",
            Path(__file__).resolve().parent.parent / "data" / "inventory_workflow.db",
        )
    )


DEFAULT_DB_PATH = get_default_db_path()


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted in ISO-8601 with Z suffix."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class SimulatedProcessingError(RuntimeError):
    """Raised intentionally inside a DB transaction when simulate_failure is enabled."""


class InventoryRepository:
    """SQLite repository encapsulating atomic workflow persistence and queries."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self) -> None:
        """Create schema tables and indexes if they do not already exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS processed_events (
                    event_id TEXT PRIMARY KEY,
                    payload_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    processed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS replenishment_drafts (
                    draft_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    sku TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    threshold INTEGER NOT NULL,
                    reorder_quantity INTEGER NOT NULL,
                    draft_summary TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT
                );

                CREATE TABLE IF NOT EXISTS event_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    source_file TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_drafts_status ON replenishment_drafts(status);
                CREATE INDEX IF NOT EXISTS idx_logs_category ON event_logs(category);
                CREATE INDEX IF NOT EXISTS idx_logs_event_id ON event_logs(event_id);
                """
            )

    def get_processed_event(self, event_id: str) -> Optional[dict[str, Any]]:
        """Return stored processed event record if event_id was previously completed."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT event_id, payload_hash, payload_json, outcome, processed_at "
                "FROM processed_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return dict(row) if row else None

    def record_healthy_event(
        self,
        *,
        event_id: str,
        payload_hash: str,
        payload_json: str,
        log_category: str,
        log_reason: str,
        source_file: str,
        simulate_failure: bool = False,
    ) -> None:
        """Persist a healthy event atomically (or roll back cleanly on simulated failure)."""
        now = utc_now_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO processed_events (event_id, payload_hash, payload_json, outcome, processed_at) "
                "VALUES (?, ?, ?, 'HEALTHY', ?)",
                (event_id, payload_hash, payload_json, now),
            )
            if simulate_failure:
                raise SimulatedProcessingError(
                    "Simulated failure triggered before commit; transaction rolled back so event can be retried."
                )
            conn.execute(
                "INSERT INTO event_logs (timestamp, event_id, category, reason, source_file) "
                "VALUES (?, ?, ?, ?, ?)",
                (now, event_id, log_category, log_reason, source_file),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def create_draft_atomically(
        self,
        *,
        event_id: str,
        sku: str,
        product_name: str,
        quantity: int,
        threshold: int,
        reorder_quantity: int,
        draft_summary: str,
        payload_hash: str,
        payload_json: str,
        log_category: str,
        log_reason: str,
        source_file: str,
        simulate_failure: bool = False,
    ) -> int:
        """Create a PENDING draft and mark event processed inside one atomic transaction.

        If simulate_failure is True, the transaction is rolled back after staging inserts
        so neither a partial draft nor a processed_events record remains.
        """
        now = utc_now_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.execute(
                "INSERT INTO replenishment_drafts "
                "(event_id, sku, product_name, quantity, threshold, reorder_quantity, "
                "draft_summary, status, created_at, reviewed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                (
                    event_id,
                    sku,
                    product_name,
                    quantity,
                    threshold,
                    reorder_quantity,
                    draft_summary,
                    STATUS_PENDING,
                    now,
                ),
            )
            draft_id = int(cursor.lastrowid)
            conn.execute(
                "INSERT INTO processed_events (event_id, payload_hash, payload_json, outcome, processed_at) "
                "VALUES (?, ?, ?, 'DRAFT_CREATED', ?)",
                (event_id, payload_hash, payload_json, now),
            )
            if simulate_failure:
                raise SimulatedProcessingError(
                    "Simulated failure triggered after staging draft; transaction rolled back cleanly so event can be retried."
                )
            conn.execute(
                "INSERT INTO event_logs (timestamp, event_id, category, reason, source_file) "
                "VALUES (?, ?, ?, ?, ?)",
                (now, event_id, log_category, log_reason, source_file),
            )
            conn.commit()
            return draft_id
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def log_event(
        self,
        *,
        event_id: str,
        category: str,
        reason: str,
        source_file: str = "",
    ) -> int:
        """Append a structured log record with UTC timestamp, event_id, and reason."""
        now = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO event_logs (timestamp, event_id, category, reason, source_file) "
                "VALUES (?, ?, ?, ?, ?)",
                (now, event_id, category, reason, source_file),
            )
            return int(cursor.lastrowid)

    def review_draft(self, draft_id: int, decision: str) -> bool:
        """Approve or reject a PENDING draft, recording status and review timestamp.

        No external purchase, email, or webhook is triggered.
        Returns True if the draft transitioned from PENDING, False otherwise.
        """
        if decision not in (STATUS_APPROVED, STATUS_REJECTED):
            raise ValueError(f"Unsupported review decision: {decision}")

        now = utc_now_iso()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT event_id, sku, reorder_quantity, status "
                "FROM replenishment_drafts WHERE draft_id = ?",
                (draft_id,),
            ).fetchone()
            if row is None or row["status"] != STATUS_PENDING:
                conn.rollback()
                return False

            conn.execute(
                "UPDATE replenishment_drafts SET status = ?, reviewed_at = ? "
                "WHERE draft_id = ? AND status = ?",
                (decision, now, draft_id, STATUS_PENDING),
            )
            category = LOG_DRAFT_APPROVED if decision == STATUS_APPROVED else LOG_DRAFT_REJECTED
            reason = (
                f"Human reviewer marked draft #{draft_id} ({row['sku']}, reorder {row['reorder_quantity']} units) "
                f"as {decision}. No purchase or external message sent."
            )
            conn.execute(
                "INSERT INTO event_logs (timestamp, event_id, category, reason, source_file) "
                "VALUES (?, ?, ?, ?, 'human_review')",
                (now, row["event_id"], category, reason),
            )
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_drafts(self, status_filter: Optional[str] = None) -> list[dict[str, Any]]:
        """Return replenishment drafts ordered newest first, optionally filtered by status."""
        with self._connect() as conn:
            if status_filter and status_filter != "ALL":
                rows = conn.execute(
                    "SELECT * FROM replenishment_drafts WHERE status = ? ORDER BY draft_id DESC",
                    (status_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM replenishment_drafts ORDER BY draft_id DESC"
                ).fetchall()
            return [dict(r) for r in rows]

    def list_logs(
        self,
        category_filter: Optional[str] = None,
        search_text: str = "",
    ) -> list[dict[str, Any]]:
        """Return log entries newest first, filtered by category and optional text."""
        clauses: list[str] = []
        params: list[Any] = []

        if category_filter and category_filter != "ALL":
            clauses.append("category = ?")
            params.append(category_filter)

        if search_text.strip():
            pattern = f"%{search_text.strip()}%"
            clauses.append("(event_id LIKE ? OR reason LIKE ? OR source_file LIKE ?)")
            params.extend([pattern, pattern, pattern])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM event_logs {where_sql} ORDER BY log_id DESC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_metrics(self) -> dict[str, int]:
        """Return summary counts for dashboard KPIs."""
        with self._connect() as conn:
            draft_counts = {STATUS_PENDING: 0, STATUS_APPROVED: 0, STATUS_REJECTED: 0}
            for row in conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM replenishment_drafts GROUP BY status"
            ).fetchall():
                draft_counts[row["status"]] = int(row["cnt"])

            processed_count = int(
                conn.execute("SELECT COUNT(*) FROM processed_events").fetchone()[0]
            )
            log_count = int(
                conn.execute("SELECT COUNT(*) FROM event_logs").fetchone()[0]
            )
            error_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM event_logs WHERE category IN ('INVALID_INPUT', 'SIMULATED_FAILURE', 'CONFLICT', 'FILE_ERROR')"
                ).fetchone()[0]
            )
            return {
                "pending": draft_counts[STATUS_PENDING],
                "approved": draft_counts[STATUS_APPROVED],
                "rejected": draft_counts[STATUS_REJECTED],
                "total_drafts": sum(draft_counts.values()),
                "processed_events": processed_count,
                "total_logs": log_count,
                "issues_logged": error_count,
            }

    def export_drafts_csv(self, status_filter: Optional[str] = None) -> str:
        """Serialize replenishment drafts into CSV format for download."""
        drafts = self.list_drafts(status_filter=status_filter)
        output = io.StringIO()
        fieldnames = [
            "draft_id",
            "event_id",
            "sku",
            "product_name",
            "quantity",
            "threshold",
            "reorder_quantity",
            "status",
            "created_at",
            "reviewed_at",
            "draft_summary",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for draft in drafts:
            writer.writerow({key: draft.get(key, "") for key in fieldnames})
        return output.getvalue()

    def reset_all_data(self) -> None:
        """Clear all workflow tables and log the reset action."""
        with self._connect() as conn:
            conn.execute("DELETE FROM replenishment_drafts;")
            conn.execute("DELETE FROM processed_events;")
            conn.execute("DELETE FROM event_logs;")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('replenishment_drafts', 'event_logs');")
        self.log_event(
            event_id="SYSTEM",
            category=LOG_SYSTEM,
            reason="Demo database reset by user.",
            source_file="ui_reset",
        )

    @staticmethod
    def describe_conflict(existing_payload_json: str, new_payload_json: str) -> str:
        """Identify exact field differences between an existing processed event and a conflicting one."""
        old_data = json.loads(existing_payload_json)
        new_data = json.loads(new_payload_json)
        diffs = []
        for field in ("sku", "product_name", "quantity", "threshold"):
            if old_data.get(field) != new_data.get(field):
                diffs.append(f"{field}: was {old_data.get(field)!r}, got {new_data.get(field)!r}")
        return "; ".join(diffs) if diffs else "payload mismatch"
