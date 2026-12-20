"""SQLite persistence for notices, query logs, unanswered questions, and admin settings."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "college.db"

DEFAULT_NOTICES = [
    (
        "Semester I–VIII Academic Calendar & ERP Registration",
        "All students across 1st to Final Year must verify their semester registration, elective choices, and ABC/APAAR ID on the Student ERP.",
        "Academics",
    ),
    (
        "End-Semester Exam Form & Attendance Check (All Semesters)",
        "Students with attendance between 65% and 74% due to medical reasons should submit condonation forms at their Department Office with doctor certificates.",
        "Examinations",
    ),
    (
        "Campus Placement & Internship Drive Registration",
        "Pre-final and final year students (Sem VI–VIII) can register for upcoming summer internships and campus recruitment drives at the Training & Placement Cell.",
        "Placements",
    ),
]


def _hash_password(password: str, salt: str | None = None) -> str:
    effective_salt = salt or os.getenv("ADMIN_SALT", "campusassist_salt")
    return hashlib.sha256(f"{effective_salt}:{password}".encode("utf-8")).hexdigest()


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables and seed initial notices and default professor account."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'General',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS query_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                predicted_intent TEXT,
                confidence REAL NOT NULL,
                decision_tier TEXT NOT NULL,
                module_used TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS unanswered_queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                suggested_intent TEXT,
                confidence REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                resolved_intent TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS admin_users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL
            );
            """
        )

        # Seed or sync professor login (when ADMIN_PASSWORD is set in env, always sync it)
        default_user = os.getenv("ADMIN_USERNAME", "professor").strip() or "professor"
        env_pass = os.getenv("ADMIN_PASSWORD")
        default_pass = env_pass if env_pass else "brainware123"
        pw_hash = _hash_password(default_pass)

        existing_admin = conn.execute(
            "SELECT username FROM admin_users WHERE username = ?", (default_user,)
        ).fetchone()
        if not existing_admin:
            conn.execute(
                "INSERT INTO admin_users (username, password_hash, display_name) VALUES (?, ?, ?)",
                (default_user, pw_hash, "Prof. Admin (CSE)"),
            )
        elif env_pass:
            conn.execute(
                "UPDATE admin_users SET password_hash = ? WHERE username = ?",
                (pw_hash, default_user),
            )

        # Seed sample notices once if table is empty
        notice_count = conn.execute("SELECT COUNT(*) FROM notices").fetchone()[0]
        if notice_count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            for title, content, category in DEFAULT_NOTICES:
                conn.execute(
                    "INSERT INTO notices (title, content, category, created_at) VALUES (?, ?, ?, ?)",
                    (title, content, category, now),
                )


def verify_admin(username: str, password: str) -> dict[str, str] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT username, password_hash, display_name FROM admin_users WHERE username = ?",
            (username,),
        ).fetchone()
    if row and row["password_hash"] == _hash_password(password):
        return {"username": row["username"], "display_name": row["display_name"]}
    return None


def list_notices() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, content, category, created_at FROM notices ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def add_notice(title: str, content: str, category: str = "General") -> dict[str, Any]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO notices (title, content, category, created_at) VALUES (?, ?, ?, ?)",
            (title.strip(), content.strip(), category.strip(), now),
        )
        notice_id = cur.lastrowid
    return {"id": notice_id, "title": title, "content": content, "category": category, "created_at": now}


def delete_notice(notice_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM notices WHERE id = ?", (notice_id,))
        return cur.rowcount > 0


def log_query(
    query: str,
    predicted_intent: str,
    confidence: float,
    decision_tier: str,
    module_used: str,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO query_logs (query, predicted_intent, confidence, decision_tier, module_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (query, predicted_intent, round(confidence, 4), decision_tier, module_used, now),
        )
        if decision_tier == "unknown":
            # Avoid cluttering inbox with exact duplicate pending queries
            dup = conn.execute(
                "SELECT id FROM unanswered_queries WHERE LOWER(query) = LOWER(?) AND status = 'pending'",
                (query.strip(),),
            ).fetchone()
            if not dup:
                conn.execute(
                    """
                    INSERT INTO unanswered_queries (query, suggested_intent, confidence, status, created_at)
                    VALUES (?, ?, ?, 'pending', ?)
                    """,
                    (query.strip(), predicted_intent, round(confidence, 4), now),
                )


def list_unanswered(status: str = "pending") -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, query, suggested_intent, confidence, status, resolved_intent, created_at
            FROM unanswered_queries
            WHERE status = ?
            ORDER BY id DESC
            """,
            (status,),
        ).fetchall()
    return [dict(r) for r in rows]


def resolve_unanswered(query_id: int, resolved_intent: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE unanswered_queries SET status = 'resolved', resolved_intent = ? WHERE id = ?",
            (resolved_intent, query_id),
        )
        return cur.rowcount > 0


def dismiss_unanswered(query_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM unanswered_queries WHERE id = ?", (query_id,))
        return cur.rowcount > 0


def get_analytics() -> dict[str, Any]:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM query_logs").fetchone()[0]
        pending_unanswered = conn.execute(
            "SELECT COUNT(*) FROM unanswered_queries WHERE status = 'pending'"
        ).fetchone()[0]
        avg_conf_row = conn.execute("SELECT AVG(confidence) FROM query_logs").fetchone()[0]
        top_intents = conn.execute(
            """
            SELECT predicted_intent AS intent, COUNT(*) AS count
            FROM query_logs
            WHERE predicted_intent IS NOT NULL AND predicted_intent != ''
            GROUP BY predicted_intent
            ORDER BY count DESC
            LIMIT 6
            """
        ).fetchall()
        tier_counts = conn.execute(
            """
            SELECT decision_tier AS tier, COUNT(*) AS count
            FROM query_logs
            GROUP BY decision_tier
            """
        ).fetchall()
        recent_logs = conn.execute(
            """
            SELECT query, predicted_intent, confidence, decision_tier, module_used, created_at
            FROM query_logs
            ORDER BY id DESC
            LIMIT 12
            """
        ).fetchall()

    return {
        "total_queries": total,
        "pending_unanswered": pending_unanswered,
        "avg_confidence": round(float(avg_conf_row or 0.0) * 100, 1),
        "top_intents": [dict(r) for r in top_intents],
        "tier_breakdown": {r["tier"]: r["count"] for r in tier_counts},
        "recent_logs": [dict(r) for r in recent_logs],
    }
