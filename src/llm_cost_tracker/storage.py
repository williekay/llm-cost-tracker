"""SQLite repository: usage records and monthly budgets."""
from __future__ import annotations

import sqlite3
import threading

from .errors import ValidationError
from .tracker import UsageRecord

_SCHEMA = """
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    day TEXT NOT NULL,
    cost REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_usage_project_day ON usage(project, day);
CREATE TABLE IF NOT EXISTS budgets (
    project TEXT PRIMARY KEY,
    monthly_budget_usd REAL NOT NULL
);
"""


class UsageRepository:
    def __init__(self, path=":memory:"):
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    def add_record(self, record):
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO usage (project, model, input_tokens,"
                " output_tokens, day, cost) VALUES (?, ?, ?, ?, ?, ?)",
                (record.project, record.model, record.input_tokens,
                 record.output_tokens, record.day, record.cost))
            self._conn.commit()
            return cur.lastrowid

    def list_records(self, limit=50, offset=0, project=None, model=None,
                     day_from=None, day_to=None):
        if limit <= 0 or offset < 0:
            raise ValidationError("limit must be positive and offset non-negative")
        clauses, params = [], []
        for column, value in (("project", project), ("model", model)):
            if value:
                clauses.append(f"{column} = ?")
                params.append(value)
        if day_from:
            clauses.append("day >= ?")
            params.append(day_from)
        if day_to:
            clauses.append("day <= ?")
            params.append(day_to)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            total = self._conn.execute(
                f"SELECT COUNT(*) FROM usage {where}", params).fetchone()[0]
            rows = self._conn.execute(
                f"SELECT * FROM usage {where} ORDER BY day, id"
                f" LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
        items = [{"id": r["id"], "project": r["project"], "model": r["model"],
                  "input_tokens": r["input_tokens"],
                  "output_tokens": r["output_tokens"], "day": r["day"],
                  "cost": r["cost"]} for r in rows]
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def all_records(self):
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM usage ORDER BY day, id").fetchall()
        return [UsageRecord(r["project"], r["model"], r["input_tokens"],
                            r["output_tokens"], r["day"], r["cost"])
                for r in rows]

    def set_budget(self, project, monthly_budget_usd):
        with self._lock:
            self._conn.execute(
                "INSERT INTO budgets (project, monthly_budget_usd) VALUES (?, ?)"
                " ON CONFLICT(project) DO UPDATE SET"
                " monthly_budget_usd = excluded.monthly_budget_usd",
                (project, monthly_budget_usd))
            self._conn.commit()

    def budgets(self):
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM budgets ORDER BY project").fetchall()
        return {r["project"]: r["monthly_budget_usd"] for r in rows}

    def counts(self):
        with self._lock:
            records = self._conn.execute("SELECT COUNT(*) FROM usage").fetchone()[0]
            total = self._conn.execute(
                "SELECT COALESCE(SUM(cost), 0) FROM usage").fetchone()[0]
            projects = self._conn.execute(
                "SELECT COUNT(DISTINCT project) FROM usage").fetchone()[0]
        return {"records": records, "projects": projects,
                "total_cost_usd": round(total, 6)}
