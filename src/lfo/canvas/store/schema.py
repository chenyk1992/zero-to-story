"""Schema creation and additive migrations for the canvas store."""
from __future__ import annotations

from .connection import _Connection

_SCHEMA_VERSION = 3


class _Schema(_Connection):

    @property
    def schema_version(self) -> int:
        """Return the current additive schema version."""

        with self._lock:
            row = (
                self._conn()
                .execute("SELECT version FROM canvas_schema_meta WHERE singleton = 1")
                .fetchone()
            )
        return _SCHEMA_VERSION if row is None else int(row["version"])

    def _initialize(self) -> None:
        with self._lock, self._transaction():
            had_node_runs = self._table_exists("node_runs")
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS canvases ("
                "id TEXT PRIMARY KEY, "
                "name TEXT NOT NULL, "
                "version INTEGER NOT NULL, "
                "graph_json TEXT NOT NULL, "
                "created_at TEXT NOT NULL, "
                "updated_at TEXT NOT NULL"
                ")"
            )
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS node_runs ("
                "id TEXT PRIMARY KEY, "
                "request_id TEXT NOT NULL UNIQUE, "
                "canvas_id TEXT NOT NULL REFERENCES canvases(id), "
                "node_id TEXT NOT NULL, "
                "canvas_version INTEGER NOT NULL, "
                "status TEXT NOT NULL, "
                "snapshot TEXT NOT NULL, "
                "outputs TEXT NOT NULL, "
                "provider_task_id TEXT, "
                "owner_token TEXT, "
                "error TEXT, "
                "created_at TEXT NOT NULL, "
                "updated_at TEXT NOT NULL, "
                "stage TEXT NOT NULL DEFAULT 'legacy', "
                "stage_updated_at TEXT NOT NULL DEFAULT '', "
                "evidence TEXT NOT NULL DEFAULT '[]', "
                "attention_state TEXT NOT NULL DEFAULT 'active', "
                "attention_reason TEXT, "
                "attention_updated_at TEXT NOT NULL DEFAULT '', "
                "resource_key TEXT NOT NULL DEFAULT 'legacy:unknown', "
                "resource_capacity INTEGER NOT NULL DEFAULT 1, "
                "resource_released INTEGER NOT NULL DEFAULT 0, "
                "review TEXT, "
                "review_owner_token TEXT, "
                "reviewed_at TEXT, "
                "recovery_token TEXT, "
                "recovery_reason TEXT, "
                "recovery_claimed_at TEXT, "
                "recovery_resolved_at TEXT"
                ")"
            )
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS canvas_schema_meta ("
                "singleton INTEGER PRIMARY KEY CHECK(singleton = 1), "
                "version INTEGER NOT NULL"
                ")"
            )
            meta = (
                self._conn()
                .execute("SELECT version FROM canvas_schema_meta WHERE singleton = 1")
                .fetchone()
            )
            if meta is None:
                initial_version = 1 if had_node_runs else _SCHEMA_VERSION
                self._conn().execute(
                    "INSERT INTO canvas_schema_meta(singleton, version) VALUES (1, ?)",
                    (initial_version,),
                )
            self._migrate_node_runs()
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS run_events ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "run_id TEXT NOT NULL REFERENCES node_runs(id), "
                "canvas_id TEXT NOT NULL REFERENCES canvases(id), "
                "event_type TEXT NOT NULL, "
                "payload TEXT NOT NULL, "
                "created_at TEXT NOT NULL"
                ")"
            )
            self._conn().execute(
                "CREATE INDEX IF NOT EXISTS idx_run_events_canvas_id_id "
                "ON run_events(canvas_id, id)"
            )
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS event_cursors ("
                "consumer_id TEXT PRIMARY KEY, "
                "cursor INTEGER NOT NULL DEFAULT 0, "
                "updated_at TEXT NOT NULL"
                ")"
            )
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS continuations ("
                "id TEXT PRIMARY KEY, "
                "canvas_id TEXT NOT NULL REFERENCES canvases(id), "
                "session_id TEXT NOT NULL, "
                "node_ids TEXT NOT NULL, "
                "authorization TEXT NOT NULL, "
                "canvas_version INTEGER NOT NULL, "
                "state TEXT NOT NULL DEFAULT 'active', "
                "revision INTEGER NOT NULL DEFAULT 1, "
                "units TEXT NOT NULL DEFAULT '[]', "
                "stop_fingerprint TEXT, "
                "stop_count INTEGER NOT NULL DEFAULT 0, "
                "stop_warning TEXT, "
                "pause_reason TEXT, "
                "subagent_stops TEXT NOT NULL DEFAULT '[]', "
                "created_at TEXT NOT NULL, "
                "updated_at TEXT NOT NULL, "
                "UNIQUE(canvas_id, session_id)"
                ")"
            )
            self._migrate_continuations()
            self._conn().execute(
                "CREATE INDEX IF NOT EXISTS idx_continuations_session "
                "ON continuations(session_id, updated_at)"
            )
            self._conn().execute(
                "CREATE TABLE IF NOT EXISTS continuation_sessions ("
                "session_id TEXT PRIMARY KEY, "
                "observed_events TEXT NOT NULL DEFAULT '[]', "
                "updated_at TEXT NOT NULL"
                ")"
            )
            self._conn().execute(
                "CREATE INDEX IF NOT EXISTS idx_node_runs_resource_status "
                "ON node_runs(resource_key, status)"
            )
            self._conn().execute(
                "UPDATE canvas_schema_meta SET version = ? WHERE singleton = 1",
                (_SCHEMA_VERSION,),
            )
            self._conn().execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    def _migrate_continuations(self) -> None:
        """Add continuation columns without rewriting existing canvas data."""

        columns = {
            str(row["name"])
            for row in self._conn().execute("PRAGMA table_info(continuations)").fetchall()
        }
        additions: tuple[tuple[str, str], ...] = (
            ("session_id", "TEXT NOT NULL DEFAULT ''"),
            ("node_ids", "TEXT NOT NULL DEFAULT '[]'"),
            ("authorization", "TEXT NOT NULL DEFAULT ''"),
            ("canvas_version", "INTEGER NOT NULL DEFAULT 1"),
            ("state", "TEXT NOT NULL DEFAULT 'active'"),
            ("revision", "INTEGER NOT NULL DEFAULT 1"),
            ("units", "TEXT NOT NULL DEFAULT '[]'"),
            ("stop_fingerprint", "TEXT"),
            ("stop_count", "INTEGER NOT NULL DEFAULT 0"),
            ("stop_warning", "TEXT"),
            ("pause_reason", "TEXT"),
            ("subagent_stops", "TEXT NOT NULL DEFAULT '[]'"),
            ("created_at", "TEXT NOT NULL DEFAULT ''"),
            ("updated_at", "TEXT NOT NULL DEFAULT ''"),
        )
        for name, definition in additions:
            if name not in columns:
                self._conn().execute(f"ALTER TABLE continuations ADD COLUMN {name} {definition}")
        self._conn().execute(
            "UPDATE continuations SET state = CASE WHEN state IN ('active', 'paused') "
            "THEN state ELSE 'active' END, revision = CASE WHEN revision < 1 THEN 1 "
            "ELSE revision END, units = CASE WHEN units IS NULL OR units = '' "
            "THEN '[]' ELSE units END, stop_count = CASE WHEN stop_count < 0 THEN 0 "
            "ELSE stop_count END"
        )

    def _migrate_node_runs(self) -> None:
        """Add missing fields without rewriting historical execution data."""

        columns = {
            str(row["name"])
            for row in self._conn().execute("PRAGMA table_info(node_runs)").fetchall()
        }
        additions: tuple[tuple[str, str], ...] = (
            ("stage", "TEXT NOT NULL DEFAULT 'legacy'"),
            ("stage_updated_at", "TEXT NOT NULL DEFAULT ''"),
            ("evidence", "TEXT NOT NULL DEFAULT '[]'"),
            ("attention_state", "TEXT NOT NULL DEFAULT 'active'"),
            ("attention_reason", "TEXT"),
            ("attention_updated_at", "TEXT NOT NULL DEFAULT ''"),
            ("resource_key", "TEXT NOT NULL DEFAULT 'legacy:unknown'"),
            ("resource_capacity", "INTEGER NOT NULL DEFAULT 1"),
            ("resource_released", "INTEGER NOT NULL DEFAULT 0"),
            ("review", "TEXT"),
            ("review_owner_token", "TEXT"),
            ("reviewed_at", "TEXT"),
            ("review_history", "TEXT NOT NULL DEFAULT '[]'"),
            ("recovery_token", "TEXT"),
            ("recovery_reason", "TEXT"),
            ("recovery_claimed_at", "TEXT"),
            ("recovery_resolved_at", "TEXT"),
        )
        for name, definition in additions:
            if name not in columns:
                self._conn().execute(f"ALTER TABLE node_runs ADD COLUMN {name} {definition}")
        self._conn().execute(
            "UPDATE node_runs SET stage = CASE "
            "WHEN stage IS NULL OR stage = '' THEN 'legacy' ELSE stage END, "
            "stage_updated_at = CASE WHEN stage_updated_at IS NULL OR stage_updated_at = '' "
            "THEN updated_at ELSE stage_updated_at END, "
            "evidence = CASE WHEN evidence IS NULL OR evidence = '' THEN '[]' ELSE evidence END, "
            "attention_state = CASE WHEN attention_state IS NULL OR attention_state = '' "
            "THEN 'active' ELSE attention_state END, "
            "attention_updated_at = CASE WHEN attention_updated_at IS NULL OR attention_updated_at = '' "
            "THEN updated_at ELSE attention_updated_at END, "
            "resource_key = CASE WHEN resource_key IS NULL OR resource_key = '' "
            "THEN 'legacy:unknown' ELSE resource_key END, "
            "resource_capacity = CASE WHEN resource_capacity IS NULL OR resource_capacity < 1 "
            "THEN 1 ELSE resource_capacity END"
        )
