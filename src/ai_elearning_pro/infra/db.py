"""SQLite cho từng dự án (project.db). Lược đồ theo tài liệu kiến trúc mục 4."""
from __future__ import annotations

import json
import functools
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS project (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    source_pptx TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    source_ispring_dir TEXT,
    work_pptx TEXT NOT NULL,
    ispring_version TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slide (
    idx INTEGER PRIMARY KEY,
    ppt_slide_id INTEGER NOT NULL,
    ispring_slide_id TEXT,
    title_ppt TEXT,
    ispring_title TEXT,
    text TEXT,
    notes TEXT,
    preview_path TEXT,
    summary TEXT
);
CREATE TABLE IF NOT EXISTS source_doc (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL,
    hash TEXT NOT NULL,
    kind TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS segment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id INTEGER NOT NULL REFERENCES source_doc(id),
    ordinal INTEGER NOT NULL,
    char_start INTEGER NOT NULL,
    char_end INTEGER NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'chua_phan_tich'
);
CREATE TABLE IF NOT EXISTS media_asset (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('audio','video')),
    hash TEXT NOT NULL,
    duration_ms INTEGER,
    probe_json TEXT,
    has_speech INTEGER,
    transcript_json TEXT
);
CREATE TABLE IF NOT EXISTS proposal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slide_idx INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('title','notes','audio','video')),
    value_json TEXT NOT NULL,
    confidence REAL,
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'da_de_xuat',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS write_op (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch TEXT NOT NULL,
    kind TEXT NOT NULL,
    target TEXT NOT NULL,
    before_hash TEXT,
    after_hash TEXT,
    result TEXT NOT NULL,
    detail TEXT,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, level TEXT NOT NULL, module TEXT, message TEXT
);
"""


def _locked(fn):
    """Cho phép dùng chung một kết nối giữa luồng giao diện và luồng nền một cách an toàn."""
    @functools.wraps(fn)
    def wrapper(self, *a, **kw):
        with self._lock:
            return fn(self, *a, **kw)
    return wrapper


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class ProjectDB:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        self.conn.commit()

    @_locked
    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- project ---
    @_locked
    def set_project(self, **fields: Any) -> None:
        fields.setdefault("created_at", now())
        cols = ", ".join(fields)
        qs = ", ".join("?" * len(fields))
        self.conn.execute(f"INSERT OR REPLACE INTO project (id, {cols}) VALUES (1, {qs})", tuple(fields.values()))
        self.conn.commit()

    @_locked
    def get_project(self) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM project WHERE id = 1").fetchone()

    # --- slides ---
    @_locked
    def replace_slides(self, rows: Iterable[dict]) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM slide")
            for r in rows:
                cols = ", ".join(r)
                self.conn.execute(f"INSERT INTO slide ({cols}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))

    @_locked
    def slides(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM slide ORDER BY idx").fetchall()

    # --- proposals ---
    @_locked
    def add_proposal(self, slide_idx: int, kind: str, value: Any, confidence: float | None,
                     reason: str = "", status: str = "da_de_xuat") -> int:
        cur = self.conn.execute(
            "INSERT INTO proposal (slide_idx, kind, value_json, confidence, reason, status, updated_at) VALUES (?,?,?,?,?,?,?)",
            (slide_idx, kind, json.dumps(value, ensure_ascii=False), confidence, reason, status, now()))
        self.conn.commit()
        return cur.lastrowid

    @_locked
    def set_proposal_status(self, pid: int, status: str) -> None:
        self.conn.execute("UPDATE proposal SET status = ?, updated_at = ? WHERE id = ?", (status, now(), pid))
        self.conn.commit()

    @_locked
    def proposals(self, kind: str | None = None) -> list[sqlite3.Row]:
        if kind:
            return self.conn.execute("SELECT * FROM proposal WHERE kind = ? ORDER BY slide_idx, id", (kind,)).fetchall()
        return self.conn.execute("SELECT * FROM proposal ORDER BY slide_idx, id").fetchall()

    # --- write log ---
    @_locked
    def log_write(self, batch: str, kind: str, target: str, result: str,
                  before_hash: str | None = None, after_hash: str | None = None, detail: str = "") -> None:
        self.conn.execute(
            "INSERT INTO write_op (batch, kind, target, before_hash, after_hash, result, detail, at) VALUES (?,?,?,?,?,?,?,?)",
            (batch, kind, target, before_hash, after_hash, result, detail, now()))
        self.conn.commit()

    @_locked
    def write_ops(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM write_op ORDER BY id").fetchall()
