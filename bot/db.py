import sqlite3
import os
from datetime import datetime

DB_PATH = os.environ.get('UNIT7_DB_PATH', 'db/unit7.db')


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS posts (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                caption TEXT,
                subreddit TEXT,
                reddit_score INTEGER,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT NOT NULL,
                post_title TEXT,
                text TEXT NOT NULL,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS seen_ids (
                post_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL
            );
        """)


def get_seen_ids():
    with get_conn() as conn:
        rows = conn.execute("SELECT post_id FROM seen_ids").fetchall()
    return {r['post_id'] for r in rows}


def log_post(post_id, post_type, caption, subreddit=None, reddit_score=None):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO posts (id, type, caption, subreddit, reddit_score, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (post_id, post_type, caption, subreddit, reddit_score, datetime.utcnow().isoformat())
        )
        conn.execute(
            "INSERT OR IGNORE INTO seen_ids (post_id, timestamp) VALUES (?, ?)",
            (post_id, datetime.utcnow().isoformat())
        )


def log_observation(post_id, post_title, text):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO observations (post_id, post_title, text, timestamp) VALUES (?, ?, ?, ?)",
            (post_id, post_title, text, datetime.utcnow().isoformat())
        )


def get_recent_observations(n=12):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT text FROM observations ORDER BY timestamp DESC LIMIT ?", (n,)
        ).fetchall()
    return [r['text'] for r in reversed(rows)]


def get_total_post_count():
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM posts").fetchone()
    return row['cnt'] if row else 0
