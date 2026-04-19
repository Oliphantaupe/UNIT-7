import bisect
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime

# ─── DB PATH ──────────────────────────────────────────────────────────────────
DB_PATH = os.environ.get(
    'UNIT7_DB_PATH',
    os.path.join(os.path.dirname(__file__), '..', 'db', 'unit7.db')
)


# ─── DB HELPERS ───────────────────────────────────────────────────────────────
def _conn():
    return sqlite3.connect(DB_PATH)

def _rows(sql, params=()):
    try:
        with _conn() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []

def _val(sql, params=(), default=0):
    try:
        with _conn() as conn:
            cur = conn.execute(sql, params)
            row = cur.fetchone()
            return row[0] if row and row[0] is not None else default
    except Exception:
        return default


# ─── CACHE ────────────────────────────────────────────────────────────────────
# Simple in-memory cache. ttl=None means cache forever (good for static corpus).
_CACHE: dict = {}

def _cached(key: str, fn, ttl: float | None = None):
    entry = _CACHE.get(key)
    if entry is not None:
        if ttl is None or (time.time() - entry['ts']) < ttl:
            return entry['val']
    val = fn()
    _CACHE[key] = {'val': val, 'ts': time.time()}
    return val


# ─── BOT RUNNER ───────────────────────────────────────────────────────────────
_BOT_ROOT  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # e:\UNIT-7
_bot_lock  = threading.Lock()
_bot_state = {'running': False, 'log': [], 'last_run': None, 'error': None}


def _bot_thread(replies_only: bool):
    """Run main.py or reply.py as a subprocess and stream its stdout line-by-line."""
    import subprocess
    script = 'reply.py' if replies_only else 'main.py'
    with _bot_lock:
        _bot_state.update(running=True, log=[], error=None)
    try:
        proc = subprocess.Popen(
            [sys.executable, '-u', script],   # -u = unbuffered stdout
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=_BOT_ROOT,
        )
        for raw in proc.stdout:
            line = raw.rstrip()
            if line:
                with _bot_lock:
                    _bot_state['log'].append(line)
        proc.wait()
        if proc.returncode != 0:
            with _bot_lock:
                _bot_state['error'] = f'exit code {proc.returncode}'
    except Exception as e:
        with _bot_lock:
            _bot_state['log'].append(f'ERROR: {e}')
            _bot_state['error'] = str(e)
    finally:
        with _bot_lock:
            _bot_state['running'] = False
            _bot_state['last_run'] = datetime.utcnow().strftime('%d %b %H:%M UTC')


def _start_bot(replies_only=False):
    """Start the bot subprocess in a background thread if not already running."""
    with _bot_lock:
        if _bot_state['running']:
            return False
    t = threading.Thread(target=_bot_thread, args=(replies_only,), daemon=True)
    t.start()
    return True


# ─── CONTENT STRENGTH ─────────────────────────────────────────────────────────
# Estimates content quality based on how the Reddit post's score ranks within
# its subreddit's corpus distribution. No ML — exact percentile math.
# A post in the top 10% of its subreddit has proven it resonates with an
# internet audience, which is the best proxy we have for Instagram performance.
#
# How it works:
#   1. At first call, load all (subreddit, score) pairs from corpus into memory
#      and sort them per subreddit (~1.2M rows, done once).
#   2. For a given score, binary-search the sorted array to find its exact rank.
#   3. rank / total = true percentile.

_sub_scores: dict | None = None  # {subreddit: sorted list of scores}

def _load_sub_scores() -> dict:
    """Load sorted score arrays per subreddit from corpus. Runs once, cached."""
    global _sub_scores
    if _sub_scores is not None:
        return _sub_scores
    try:
        with _conn() as conn:
            rows = conn.execute(
                "SELECT subreddit, score FROM corpus WHERE score IS NOT NULL ORDER BY subreddit, score"
            ).fetchall()
        result: dict = {}
        for sub, score in rows:
            if sub not in result:
                result[sub] = []
            result[sub].append(score)
        _sub_scores = result
    except Exception:
        _sub_scores = {}
    return _sub_scores


def content_strength(reddit_score: float, subreddit: str) -> float | None:
    """
    Return the exact percentile rank (0–1) of this post's Reddit score within
    its subreddit's corpus distribution, via binary search.
    Returns None if the subreddit isn't in the corpus.
    """
    scores = _load_sub_scores()
    arr = scores.get(subreddit)
    if not arr:
        return None
    rank = bisect.bisect_right(arr, reddit_score)
    return rank / len(arr)


def load_posts(limit=None):
    suffix = f" LIMIT {limit}" if limit else ""
    rows = _rows(
        "SELECT id, type, caption, description, subreddit, reddit_score, media_id, timestamp "
        f"FROM posts ORDER BY timestamp DESC{suffix}"
    )
    if not rows:
        # description column may not exist yet — fall back and migrate
        try:
            with _conn() as conn:
                conn.execute("ALTER TABLE posts ADD COLUMN description TEXT")
        except Exception:
            pass
        rows = _rows(
            "SELECT id, type, caption, NULL as description, subreddit, reddit_score, media_id, timestamp "
            f"FROM posts ORDER BY timestamp DESC{suffix}"
        )
    return rows

def load_observations():
    return _rows(
        "SELECT id, post_id, post_title, text, timestamp "
        "FROM observations ORDER BY timestamp DESC"
    )

def load_entities():
    return _rows(
        "SELECT id, name, type, encounter_count, unit7_understanding, "
        "last_updated, first_seen_post_id "
        "FROM entities ORDER BY encounter_count DESC"
    )

def load_personality():
    return _rows(
        "SELECT id, version, text, post_count, updated_at "
        "FROM personality ORDER BY version ASC"
    )

def load_user_profiles():
    return _rows(
        "SELECT username, interaction_count, last_reply, notes, name_guess "
        "FROM user_profiles ORDER BY interaction_count DESC"
    )

def load_replied_comments():
    return _rows(
        "SELECT comment_id, post_id, username, comment_text, reply_text, timestamp "
        "FROM replied_comments ORDER BY timestamp DESC"
    )

def load_queue():
    return _rows(
        "SELECT id, source, source_type, status, added_at, posted_at "
        "FROM repost_queue ORDER BY added_at DESC"
    )

def queue_add_db(source, source_type='url'):
    try:
        with _conn() as conn:
            existing = conn.execute(
                "SELECT id FROM repost_queue WHERE source = ? AND status = 'pending'", (source,)
            ).fetchone()
            if existing:
                return False, 'already in queue (pending)'
            conn.execute(
                "INSERT INTO repost_queue (source, source_type, status, added_at) VALUES (?, ?, 'pending', ?)",
                (source, source_type, datetime.utcnow().isoformat())
            )
        return True, None
    except Exception as e:
        return False, str(e)

def queue_remove_db(item_id):
    try:
        with _conn() as conn:
            conn.execute(
                "DELETE FROM repost_queue WHERE id = ? AND status = 'pending'", (item_id,)
            )
        return True
    except Exception:
        return False

def load_activity_data(days=20):
    rows = _rows(
        "SELECT date(timestamp) as day, COUNT(*) as posts "
        "FROM posts GROUP BY day ORDER BY day DESC LIMIT ?",
        (days,)
    )
    rows = list(reversed(rows))

    obs_by_day = {r['day']: r['count'] for r in _rows(
        "SELECT date(timestamp) as day, COUNT(*) as count "
        "FROM observations GROUP BY day"
    )}
    enc_by_day = {r['day']: r['count'] for r in _rows(
        "SELECT date(timestamp) as day, COUNT(*) as count "
        "FROM entity_encounters GROUP BY day"
    )}

    result = []
    for r in rows:
        day = r['day']
        try:
            dt = datetime.strptime(day, '%Y-%m-%d')
            label = dt.strftime('%b %d')
        except Exception:
            label = day
        result.append({
            'date': label,
            'posts': r['posts'],
            'observations': obs_by_day.get(day, 0),
            'entities': enc_by_day.get(day, 0),
        })
    return result

def load_type_distribution():
    rows = _rows(
        "SELECT type, COUNT(*) as count FROM posts "
        "WHERE type != 'milestone' GROUP BY type ORDER BY count DESC"
    )
    color_map = {
        'reddit_video': '#4ecdc4',
        'thought_card':  '#86efac',
        'system_log':    '#c4b5fd',
        'repost':        '#fb923c',
    }
    total = sum(r['count'] for r in rows) or 1
    return [
        {
            'name': r['type'],
            'value': round(r['count'] / total * 100),
            'color': color_map.get(r['type'], '#00d4ff'),
        }
        for r in rows
    ]

def load_top_subreddits(limit=8):
    return _rows(
        "SELECT subreddit as name, COUNT(*) as count "
        "FROM posts WHERE subreddit IS NOT NULL "
        "GROUP BY subreddit ORDER BY count DESC LIMIT ?",
        (limit,)
    )

def load_stats():
    return _cached('stats', _load_stats_raw, ttl=30)

def _load_stats_raw():
    post_count    = _val("SELECT COUNT(*) FROM posts")
    reply_count   = _val("SELECT COUNT(*) FROM replied_comments")
    entity_count  = _val("SELECT COUNT(*) FROM entities")
    profile_count = _val("SELECT COUNT(*) FROM user_profiles")
    obs_count     = _val("SELECT COUNT(*) FROM observations")
    avg_score     = _val("SELECT AVG(reddit_score) FROM posts WHERE reddit_score IS NOT NULL", default=0)
    max_score     = _val("SELECT MAX(reddit_score) FROM posts WHERE reddit_score IS NOT NULL", default=0)

    first_ts = _val("SELECT MIN(timestamp) FROM posts", default=None)
    uptime_str = 'unknown'
    if first_ts:
        try:
            clean = str(first_ts).replace('Z', '').split('+')[0].strip()
            first_dt = datetime.fromisoformat(clean)
            delta = datetime.utcnow() - first_dt
            uptime_str = f'{delta.days}d {delta.seconds // 3600:02d}h'
        except Exception:
            pass

    pers = load_personality()
    pers_version = pers[-1]['version'] if pers else 1
    pers_updated = pers[-1]['updated_at'] if pers else None

    next_evo      = ((post_count // 14) + 1) * 14
    posts_to_next = next_evo - post_count
    evo_pct       = ((post_count % 14) / 14) * 100

    corpus_count = _cached('corpus_count', lambda: _val("SELECT COUNT(*) FROM corpus"))
    corpus_subs  = _cached('corpus_subs',  lambda: _val("SELECT COUNT(DISTINCT subreddit) FROM corpus"))

    return {
        'post_count':    post_count,
        'reply_count':   reply_count,
        'entity_count':  entity_count,
        'profile_count': profile_count,
        'obs_count':     obs_count,
        'avg_score':     int(avg_score) if avg_score else 0,
        'max_score':     int(max_score) if max_score else 0,
        'uptime':        uptime_str,
        'pers_version':  pers_version,
        'pers_updated':  pers_updated,
        'next_evo':      next_evo,
        'posts_to_next': posts_to_next,
        'evo_pct':       evo_pct,
        'corpus_count':  corpus_count,
        'corpus_subs':   corpus_subs,
    }
