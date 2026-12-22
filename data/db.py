"""SQLite persistence for notices, query logs, unanswered questions, and admin settings."""

from __future__ import annotations

import hashlib
import json
import os
import re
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

            CREATE TABLE IF NOT EXISTS chat_sessions (
                session_id TEXT PRIMARY KEY,
                semester TEXT,
                last_intent TEXT,
                last_location TEXT,
                pending_rule_json TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS learning_buffer (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                confirmed_intent TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                batch_id INTEGER,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS model_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_label TEXT NOT NULL,
                num_intents INTEGER NOT NULL,
                num_samples INTEGER NOT NULL,
                train_accuracy REAL NOT NULL,
                val_accuracy REAL NOT NULL,
                previous_val_accuracy REAL NOT NULL DEFAULT 0.0,
                new_samples_added INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                scope TEXT NOT NULL DEFAULT 'session',
                session_id TEXT NOT NULL DEFAULT 'official',
                title TEXT NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 1,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS doc_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id INTEGER NOT NULL,
                scope TEXT NOT NULL DEFAULT 'session',
                session_id TEXT NOT NULL DEFAULT 'official',
                filename TEXT NOT NULL,
                page_num INTEGER NOT NULL DEFAULT 1,
                chunk_index INTEGER NOT NULL DEFAULT 0,
                content TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS feedback_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL DEFAULT 'default',
                query TEXT NOT NULL,
                predicted_intent TEXT,
                feedback_type TEXT NOT NULL,
                corrected_intent TEXT,
                created_at TEXT NOT NULL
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


# --- Conversational Session Memory ---
def get_chat_session(session_id: str) -> dict[str, Any]:
    sid = (session_id or "default").strip()[:80] or "default"
    with get_connection() as conn:
        row = conn.execute(
            "SELECT session_id, semester, last_intent, last_location, pending_rule_json, updated_at "
            "FROM chat_sessions WHERE session_id = ?",
            (sid,),
        ).fetchone()
    if not row:
        return {
            "session_id": sid,
            "semester": None,
            "last_intent": None,
            "last_location": None,
            "pending_rule": None,
        }
    pending_rule = None
    if row["pending_rule_json"]:
        try:
            pending_rule = json.loads(row["pending_rule_json"])
        except Exception:
            pending_rule = None
    return {
        "session_id": row["session_id"],
        "semester": row["semester"],
        "last_intent": row["last_intent"],
        "last_location": row["last_location"],
        "pending_rule": pending_rule,
    }


def update_chat_session(
    session_id: str,
    semester: str | None = None,
    last_intent: str | None = None,
    last_location: str | None = None,
    pending_rule: dict[str, Any] | None = None,
    clear_pending_rule: bool = False,
) -> dict[str, Any]:
    current = get_chat_session(session_id)
    new_semester = semester if semester is not None else current["semester"]
    new_intent = last_intent if last_intent is not None else current["last_intent"]
    new_loc = last_location if last_location is not None else current["last_location"]
    if clear_pending_rule:
        new_rule = None
    elif pending_rule is not None:
        new_rule = pending_rule
    else:
        new_rule = current["pending_rule"]

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rule_json = json.dumps(new_rule) if new_rule is not None else None
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO chat_sessions (session_id, semester, last_intent, last_location, pending_rule_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                semester = excluded.semester,
                last_intent = excluded.last_intent,
                last_location = excluded.last_location,
                pending_rule_json = excluded.pending_rule_json,
                updated_at = excluded.updated_at
            """,
            (current["session_id"], new_semester, new_intent, new_loc, rule_json, now),
        )
    return {
        "session_id": current["session_id"],
        "semester": new_semester,
        "last_intent": new_intent,
        "last_location": new_loc,
        "pending_rule": new_rule,
    }


def reset_chat_session(session_id: str) -> None:
    sid = (session_id or "default").strip()[:80] or "default"
    with get_connection() as conn:
        conn.execute("DELETE FROM chat_sessions WHERE session_id = ?", (sid,))


# --- Continuous Self-Learning Buffer & Model Versions ---
def is_valid_learning_query(query: str) -> bool:
    q = (query or "").strip()
    if len(q) < 3 or len(q) > 300:
        return False
    alpha_chars = sum(1 for ch in q if ch.isalpha())
    return alpha_chars >= 3


def record_feedback(
    session_id: str,
    query: str,
    predicted_intent: str | None,
    feedback_type: str,
    corrected_intent: str | None = None,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO feedback_logs (session_id, query, predicted_intent, feedback_type, corrected_intent, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id[:80], query.strip(), predicted_intent, feedback_type, corrected_intent, now),
        )


def record_learning_signal(query: str, confirmed_intent: str, source: str) -> bool:
    """Store a verified (query -> intent) training signal if valid and non-duplicate."""
    if not is_valid_learning_query(query) or not confirmed_intent:
        return False
    q_clean = re.sub(r"\s+", " ", query.strip())
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        dup = conn.execute(
            """
            SELECT id FROM learning_buffer
            WHERE LOWER(query) = LOWER(?) AND confirmed_intent = ? AND status = 'pending'
            """,
            (q_clean, confirmed_intent),
        ).fetchone()
        if dup:
            return False
        conn.execute(
            """
            INSERT INTO learning_buffer (query, confirmed_intent, source, status, created_at)
            VALUES (?, ?, ?, 'pending', ?)
            """,
            (q_clean, confirmed_intent, source, now),
        )
    return True


def list_pending_learning_samples() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, query, confirmed_intent, source, status, created_at "
            "FROM learning_buffer WHERE status = 'pending' ORDER BY id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def count_pending_learning_samples() -> int:
    with get_connection() as conn:
        return int(
            conn.execute("SELECT COUNT(*) FROM learning_buffer WHERE status = 'pending'").fetchone()[0]
        )


def mark_learning_samples(sample_ids: list[int], status: str, batch_id: int | None = None) -> None:
    if not sample_ids:
        return
    placeholders = ",".join("?" for _ in sample_ids)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE learning_buffer SET status = ?, batch_id = ? WHERE id IN ({placeholders})",
            [status, batch_id, *sample_ids],
        )


def get_next_version_label() -> str:
    with get_connection() as conn:
        promoted_count = int(
            conn.execute(
                "SELECT COUNT(*) FROM model_versions WHERE status IN ('active', 'promoted')"
            ).fetchone()[0]
        )
    return f"v1.{promoted_count}"


def log_model_version(
    version_label: str,
    num_intents: int,
    num_samples: int,
    train_accuracy: float,
    val_accuracy: float,
    previous_val_accuracy: float,
    new_samples_added: int,
    status: str,
    notes: str = "",
) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO model_versions (
                version_label, num_intents, num_samples, train_accuracy,
                val_accuracy, previous_val_accuracy, new_samples_added,
                status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                version_label,
                num_intents,
                num_samples,
                round(train_accuracy, 2),
                round(val_accuracy, 2),
                round(previous_val_accuracy, 2),
                new_samples_added,
                status,
                notes,
                now,
            ),
        )
        return int(cur.lastrowid)


def list_model_versions(limit: int = 15) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, version_label, num_intents, num_samples, train_accuracy,
                   val_accuracy, previous_val_accuracy, new_samples_added,
                   status, notes, created_at
            FROM model_versions
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_learning_summary(threshold: int = 5) -> dict[str, Any]:
    pending = list_pending_learning_samples()
    versions = list_model_versions(10)
    active = next((v for v in versions if v["status"] in ("active", "promoted")), None)
    with get_connection() as conn:
        total_promoted = int(
            conn.execute("SELECT COUNT(*) FROM learning_buffer WHERE status = 'promoted'").fetchone()[0]
        )
        total_feedback = int(conn.execute("SELECT COUNT(*) FROM feedback_logs").fetchone()[0])
    return {
        "threshold": threshold,
        "pending_count": len(pending),
        "pending_samples": pending,
        "total_promoted_samples": total_promoted,
        "total_feedback_events": total_feedback,
        "active_version": active["version_label"] if active else "v1.0",
        "versions": versions,
    }


# --- Document Storage for Local RAG ---
def save_document_with_chunks(
    filename: str,
    scope: str,
    session_id: str,
    title: str,
    page_count: int,
    chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    sid = "official" if scope == "official" else (session_id or "default")[:80]
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO documents (filename, scope, session_id, title, page_count, chunk_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (filename, scope, sid, title, page_count, len(chunks), now),
        )
        doc_id = int(cur.lastrowid)
        conn.executemany(
            """
            INSERT INTO doc_chunks (doc_id, scope, session_id, filename, page_num, chunk_index, content)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (doc_id, scope, sid, filename, c["page_num"], c["chunk_index"], c["content"])
                for c in chunks
            ],
        )
    return {
        "id": doc_id,
        "filename": filename,
        "scope": scope,
        "session_id": sid,
        "title": title,
        "page_count": page_count,
        "chunk_count": len(chunks),
        "created_at": now,
    }


def list_documents(session_id: str | None = None, include_official: bool = True) -> list[dict[str, Any]]:
    with get_connection() as conn:
        if include_official and session_id:
            rows = conn.execute(
                """
                SELECT id, filename, scope, session_id, title, page_count, chunk_count, created_at
                FROM documents
                WHERE scope = 'official' OR (scope = 'session' AND session_id = ?)
                ORDER BY id DESC
                """,
                (session_id[:80],),
            ).fetchall()
        elif include_official:
            rows = conn.execute(
                """
                SELECT id, filename, scope, session_id, title, page_count, chunk_count, created_at
                FROM documents
                WHERE scope = 'official'
                ORDER BY id DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, filename, scope, session_id, title, page_count, chunk_count, created_at
                FROM documents
                WHERE scope = 'session' AND session_id = ?
                ORDER BY id DESC
                """,
                ((session_id or "default")[:80],),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_document(doc_id: int, session_id: str | None = None, is_admin: bool = False) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, scope, session_id FROM documents WHERE id = ?",
            (doc_id,),
        ).fetchone()
        if not row:
            return False
        if not is_admin:
            if row["scope"] != "session" or row["session_id"] != (session_id or "default")[:80]:
                return False
        conn.execute("DELETE FROM doc_chunks WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return True


def get_searchable_chunks(session_id: str | None = None) -> list[dict[str, Any]]:
    sid = (session_id or "default")[:80]
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, doc_id, scope, filename, page_num, chunk_index, content
            FROM doc_chunks
            WHERE scope = 'official' OR (scope = 'session' AND session_id = ?)
            ORDER BY id ASC
            """,
            (sid,),
        ).fetchall()
    return [dict(r) for r in rows]
