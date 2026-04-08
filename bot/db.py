import json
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
                description TEXT,
                subreddit TEXT,
                reddit_score INTEGER,
                media_id TEXT,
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

            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                type TEXT,
                first_seen_post_id TEXT,
                encounter_count INTEGER DEFAULT 1,
                unit7_understanding TEXT,
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS entity_encounters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_id INTEGER NOT NULL,
                post_id TEXT NOT NULL,
                context TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS corpus (
                id TEXT PRIMARY KEY,
                subreddit TEXT NOT NULL,
                title TEXT NOT NULL,
                score REAL,
                created_utc INTEGER
            );

            CREATE TABLE IF NOT EXISTS corpus_neighbors (
                post_id TEXT PRIMARY KEY,
                neighbor_titles TEXT NOT NULL,
                neighbor_subreddits TEXT NOT NULL,
                similarity_scores TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS personality (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version INTEGER NOT NULL,
                text TEXT NOT NULL,
                post_count INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS replied_comments (
                comment_id TEXT PRIMARY KEY,
                post_id TEXT NOT NULL,
                username TEXT,
                comment_text TEXT,
                reply_text TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS user_profiles (
                username TEXT PRIMARY KEY,
                interaction_count INTEGER DEFAULT 1,
                last_reply DATETIME,
                notes TEXT,
                name_guess TEXT
            );

            CREATE TABLE IF NOT EXISTS repost_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'url',
                status TEXT NOT NULL DEFAULT 'pending',
                added_at TEXT NOT NULL,
                posted_at TEXT
            );
        """)
        # Migrations for existing DBs
        try:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN name_guess TEXT")
        except Exception:
            pass
        try:
            conn.execute("ALTER TABLE posts ADD COLUMN description TEXT")
        except Exception:
            pass


def get_seen_ids():
    with get_conn() as conn:
        rows = conn.execute("SELECT post_id FROM seen_ids").fetchall()
    return {r['post_id'] for r in rows}


def log_post(post_id, post_type, caption, subreddit=None, reddit_score=None, media_id=None, description=None):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO posts (id, type, caption, description, subreddit, reddit_score, media_id, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (post_id, post_type, caption, description, subreddit, reddit_score, media_id, datetime.utcnow().isoformat())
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


def get_personality():
    """Return the latest personality state, or None if none exists yet."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM personality ORDER BY version DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def save_personality(text, post_count):
    """Insert a new personality version. Returns the new version number."""
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        row = conn.execute("SELECT MAX(version) as v FROM personality").fetchone()
        version = (row['v'] or 0) + 1
        conn.execute(
            "INSERT INTO personality (version, text, post_count, updated_at) VALUES (?, ?, ?, ?)",
            (version, text, post_count, now)
        )
    return version


def get_observations_for_evolution(n=14):
    """Return the last N observations for personality evolution."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT text FROM observations ORDER BY timestamp DESC LIMIT ?", (n,)
        ).fetchall()
    return [r['text'] for r in reversed(rows)]


def get_top_entities(limit=10):
    """Return top entities by encounter count, excluding unencountered seeds."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT name, encounter_count, unit7_understanding FROM entities "
            "WHERE first_seen_post_id != 'seed' OR encounter_count > 1 "
            "ORDER BY encounter_count DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_entity_names():
    """Return a set of all known entity names for scoring use."""
    with get_conn() as conn:
        rows = conn.execute("SELECT name FROM entities").fetchall()
    return {r['name'] for r in rows}


def get_entity(name):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM entities WHERE name = ?", (name.lower(),)
        ).fetchone()


def get_entities_by_names(title_text):
    """
    Return known entities whose name appears in the title text.
    Handles multi-word entity names (e.g. 'elon musk', 'dark souls')
    by checking the full title string rather than individual words.
    """
    if not title_text:
        return []
    padded = f' {title_text.lower()} '
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM entities").fetchall()
    return [dict(r) for r in rows if f' {r["name"]} ' in padded]


def upsert_entity(name, entity_type, post_id, understanding):
    """Insert or update an entity. Increments encounter_count on update."""
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id, encounter_count FROM entities WHERE name = ?", (name.lower(),)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE entities SET encounter_count = ?, unit7_understanding = ?, last_updated = ? WHERE name = ?",
                (existing['encounter_count'] + 1, understanding, now, name.lower())
            )
            return existing['id']
        else:
            cur = conn.execute(
                "INSERT INTO entities (name, type, first_seen_post_id, encounter_count, unit7_understanding, last_updated) "
                "VALUES (?, ?, ?, 1, ?, ?)",
                (name.lower(), entity_type, post_id, understanding, now)
            )
            return cur.lastrowid


def get_entity_encounters(entity_id, limit=3):
    """Return the last N encounter contexts for a specific entity."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT context FROM entity_encounters WHERE entity_id = ? "
            "ORDER BY timestamp DESC LIMIT ?",
            (entity_id, limit)
        ).fetchall()
    return [r['context'] for r in rows]


def log_entity_encounter(entity_id, post_id, context):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO entity_encounters (entity_id, post_id, context, timestamp) VALUES (?, ?, ?, ?)",
            (entity_id, post_id, context, datetime.utcnow().isoformat())
        )


def get_recent_posts(limit=10):
    """Return recent posts that have a media_id (i.e. were posted to Instagram)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT p.id as post_id, p.media_id, p.caption, p.description, "
            "  (SELECT o.post_title FROM observations o WHERE o.post_id = p.id LIMIT 1) as post_title "
            "FROM posts p "
            "WHERE p.media_id IS NOT NULL ORDER BY p.timestamp DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_replied_comment_ids():
    """Return set of comment_ids already replied to."""
    with get_conn() as conn:
        rows = conn.execute("SELECT comment_id FROM replied_comments").fetchall()
    return {r['comment_id'] for r in rows}


def log_comment_reply(comment_id, post_id, username, comment_text, reply_text):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO replied_comments "
            "(comment_id, post_id, username, comment_text, reply_text) VALUES (?, ?, ?, ?, ?)",
            (comment_id, post_id, username, comment_text, reply_text)
        )


def get_user_profile(username):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE username = ?", (username,)
        ).fetchone()
    return dict(row) if row else None


def upsert_user_profile(username, notes, name_guess=None):
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT interaction_count, name_guess FROM user_profiles WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            # Keep existing name_guess unless a new one is provided
            resolved_name = name_guess if name_guess is not None else existing['name_guess']
            conn.execute(
                "UPDATE user_profiles SET interaction_count = ?, last_reply = ?, notes = ?, name_guess = ? "
                "WHERE username = ?",
                (existing['interaction_count'] + 1, now, notes, resolved_name, username)
            )
        else:
            conn.execute(
                "INSERT INTO user_profiles (username, interaction_count, last_reply, notes, name_guess) "
                "VALUES (?, 1, ?, ?, ?)",
                (username, now, notes, name_guess)
            )


def get_user_comment_history(username, limit=3):
    """Return recent comment+reply exchanges for a user, oldest first."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT comment_text, reply_text FROM replied_comments "
            "WHERE username = ? ORDER BY timestamp DESC LIMIT ?",
            (username, limit)
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


def get_corpus_neighbors(post_id, subreddit, limit=5):
    """
    Return top-N similar posts for a given post_id.
    First tries exact match in corpus_neighbors (precomputed embeddings).
    Falls back to top posts by score from same subreddit in corpus table.
    Returns {"titles": [...], "subreddits": [...]} or None.
    """
    with get_conn() as conn:
        row = conn.execute(
            "SELECT neighbor_titles, neighbor_subreddits FROM corpus_neighbors WHERE post_id = ?",
            (post_id,)
        ).fetchone()
        if row:
            titles = json.loads(row['neighbor_titles'])[:limit]
            subs = json.loads(row['neighbor_subreddits'])[:limit]
            return {'titles': titles, 'subreddits': subs}

        # Fallback: top posts from same subreddit
        rows = conn.execute(
            "SELECT title, subreddit FROM corpus WHERE subreddit = ? AND id != ? ORDER BY score DESC LIMIT ?",
            (subreddit.lower(), post_id, limit)
        ).fetchall()
    if not rows:
        return None
    return {
        'titles': [r['title'] for r in rows],
        'subreddits': [r['subreddit'] for r in rows],
    }


def queue_add(source, source_type='url'):
    """Add a URL or file path to the repost queue. Skips if already pending."""
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM repost_queue WHERE source = ? AND status = 'pending'", (source,)
        ).fetchone()
        if existing:
            print(f"  already in queue (id={existing['id']}): {source}")
            return
        conn.execute(
            "INSERT INTO repost_queue (source, source_type, status, added_at) VALUES (?, ?, 'pending', ?)",
            (source, source_type, datetime.utcnow().isoformat())
        )
    print(f"  queued: {source}")


def queue_next():
    """Return the next pending item from the repost queue, or None."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, source, source_type FROM repost_queue WHERE status = 'pending' ORDER BY added_at ASC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def queue_mark_done(item_id):
    """Mark a queued item as posted."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE repost_queue SET status = 'done', posted_at = ? WHERE id = ?",
            (datetime.utcnow().isoformat(), item_id)
        )
