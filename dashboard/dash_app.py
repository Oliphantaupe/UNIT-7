import base64
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime

import dash
from dash import dcc, html, Input, Output, State, callback_context
import plotly.graph_objects as go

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

import bisect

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


# ─── EXACT COLORS (from tailwind.config.js) ───────────────────────────────────
V = {
    900: '#0e0e0f',   # page bg
    800: '#131314',   # sidebar / topbar
    700: '#161617',   # cards
    600: '#1c1c1e',   # elevated / hover
    500: '#262628',   # separator
}
C = {
    'cyan':   '#818cf8',   # indigo-400 — primary accent
    'green':  '#86efac',
    'purple': '#c4b5fd',
    'orange': '#fb923c',
    'red':    '#f87171',
}
S = {
    'white':  '#f0f0f0',
    200:      '#e2e2e2',
    300:      '#c8c8c8',
    400:      '#909090',
    500:      '#606060',
    600:      '#444444',
    700:      '#333333',
}
BORDER  = 'rgba(255,255,255,0.07)'
BORDER2 = 'rgba(255,255,255,0.11)'
FONT    = "'Inter', system-ui, -apple-system, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Fira Code', ui-monospace, monospace"

SEARCH_STYLE = {
    'backgroundColor': V[600],
    'color': '#e0e0e0',
    'border': f'1px solid {BORDER}',
    'borderRadius': '10px',
    'fontFamily': FONT,
    'fontSize': '12px',
    'outline': 'none',
    'padding': '9px 12px 9px 34px',
}
URL_INPUT_STYLE = {
    'flex': '1', 'minWidth': '0',
    'backgroundColor': V[600],
    'color': '#e0e0e0',
    'border': f'1px solid {BORDER}',
    'borderRadius': '10px',
    'fontFamily': FONT_MONO,
    'fontSize': '12px',
    'outline': 'none',
    'padding': '9px 14px',
}
ICON_WRAPPER = {
    'position': 'absolute', 'left': '10px', 'top': '50%',
    'transform': 'translateY(-50%)', 'pointerEvents': 'none',
    'display': 'flex', 'alignItems': 'center', 'zIndex': '2',
}

CHART_LAYOUT = dict(
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(family=FONT_MONO, color=S[500], size=10),
)

TYPE_COLORS = {
    'meme_format': C['cyan'],
    'person':      C['orange'],
    'concept':     C['green'],
    'place':       C['purple'],
    'thing':       C['red'],
}

NAV_ITEMS = [
    ('control',       'Control',       'zap'),
    ('overview',      'Overview',      'dashboard'),
    ('posts',         'Posts',         'file-text'),
    ('observations',  'Observations',  'eye'),
    ('entities',      'Entity Brain',  'brain'),
    ('personality',   'Personality',   'cpu'),
    ('user_profiles', 'User Profiles', 'user'),
    ('reply_log',     'Replies',       'message-square'),
    ('queue',         'Queue',         'inbox'),
    ('corpus',        'Corpus',        'trending'),
]


# ─── HELPERS ──────────────────────────────────────────────────────────────────
def fmt_dt(ts, fmt='%d %b, %H:%M'):
    try:
        clean = str(ts).replace('Z', '').split('+')[0].strip()
        return datetime.fromisoformat(clean).strftime(fmt)
    except Exception:
        return str(ts)

def fmt_date(ts, fmt='%d %b %Y'):
    try:
        clean = str(ts).replace('Z', '').split('+')[0].strip()
        return datetime.fromisoformat(clean).strftime(fmt)
    except Exception:
        return str(ts)


# ─── SVG ICONS (lucide, rendered as base64 data-URL imgs) ────────────────────
def _ico(inner_svg, color, size):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
           f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
           f'{inner_svg}</svg>')
    b64 = base64.b64encode(svg.encode('utf-8')).decode('utf-8')
    return html.Img(src=f'data:image/svg+xml;base64,{b64}',
                    style={'width': f'{size}px', 'height': f'{size}px',
                           'display': 'block', 'flexShrink': '0'})

def icon_dashboard(color, size=14):
    return _ico('<rect width="7" height="9" x="3" y="3" rx="1"/>'
                '<rect width="7" height="5" x="14" y="3" rx="1"/>'
                '<rect width="7" height="9" x="14" y="12" rx="1"/>'
                '<rect width="7" height="5" x="3" y="16" rx="1"/>', color, size)

def icon_file_text(color, size=14):
    return _ico('<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
                '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
                '<path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>', color, size)

def icon_eye(color, size=14):
    return _ico('<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/>'
                '<circle cx="12" cy="12" r="3"/>', color, size)

def icon_brain(color, size=14):
    return _ico('<path d="M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96-.44'
                ' 2.5 2.5 0 0 1-2.96-3.08 3 3 0 0 1-.34-5.58 2.5 2.5 0 0 1 1.32-4.24'
                ' 2.5 2.5 0 0 1 1.98-3A2.5 2.5 0 0 1 9.5 2Z"/>'
                '<path d="M14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96-.44'
                ' 2.5 2.5 0 0 0 2.96-3.08 3 3 0 0 0 .34-5.58 2.5 2.5 0 0 0-1.32-4.24'
                ' 2.5 2.5 0 0 0-1.98-3A2.5 2.5 0 0 0 14.5 2Z"/>', color, size)

def icon_cpu(color, size=14):
    return _ico('<rect width="16" height="16" x="4" y="4" rx="2"/>'
                '<rect width="6" height="6" x="9" y="9" rx="1"/>'
                '<path d="M15 2v2"/><path d="M15 20v2"/>'
                '<path d="M2 15h2"/><path d="M2 9h2"/>'
                '<path d="M20 15h2"/><path d="M20 9h2"/>'
                '<path d="M9 2v2"/><path d="M9 20v2"/>', color, size)

def icon_user(color, size=14):
    return _ico('<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
                '<circle cx="12" cy="7" r="4"/>', color, size)

def icon_message(color, size=14):
    return _ico('<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
                color, size)

def icon_zap(color, size=14):
    return _ico('<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46'
                'l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2'
                'a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>', color, size)

def icon_trending(color, size=14):
    return _ico('<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/>'
                '<polyline points="16 7 22 7 22 13"/>', color, size)

def icon_activity(color, size=14):
    return _ico('<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0'
                'L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>', color, size)

def icon_chevron_down(color, size=10):
    return _ico('<path d="m6 9 6 6 6-6"/>', color, size)

def icon_chevron_up(color, size=10):
    return _ico('<path d="m18 15-6-6-6 6"/>', color, size)

def icon_search(color, size=12):
    return _ico('<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>', color, size)

def icon_inbox(color, size=14):
    return _ico('<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
                '<path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89'
                'A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>', color, size)

ICON_MAP = {
    'zap':            icon_zap,
    'dashboard':      icon_dashboard,
    'file-text':      icon_file_text,
    'eye':            icon_eye,
    'brain':          icon_brain,
    'cpu':            icon_cpu,
    'user':           icon_user,
    'message-square': icon_message,
    'inbox':          icon_inbox,
    'trending':       icon_trending,
}


# ─── SIDEBAR & TOP BAR ────────────────────────────────────────────────────────
def build_sidebar(active_page, stats=None):
    if stats is None:
        stats = {}
    nav_items = []
    for key, label, icon_key in NAV_ITEMS:
        is_active = key == active_page
        icon_color = C['cyan'] if is_active else S[500]
        icon_fn = ICON_MAP[icon_key]
        nav_items.append(
            html.Div([
                icon_fn(icon_color, size=14),
                html.Span(label),
            ], id={'type': 'nav-btn', 'index': key}, n_clicks=0,
               className='nav-item active' if is_active else 'nav-item')
        )

    pers_version = stats.get('pers_version', '?')
    pers_updated = stats.get('pers_updated')
    evolved_label = fmt_date(pers_updated, '%Y-%m-%d') if pers_updated else 'never'

    _assets = os.path.dirname(__file__)
    avatar_src = (
        '/assets/unit7.jpg' if os.path.exists(os.path.join(_assets, 'assets', 'unit7.jpg'))
        else '/assets/unit7.png' if os.path.exists(os.path.join(_assets, 'assets', 'unit7.png'))
        else None
    )

    return html.Aside([
        # Logo — just text
        html.Div([
            html.Span('unit', style={
                'fontSize': '18px', 'fontWeight': '700', 'color': S['white'],
                'fontFamily': FONT_MONO, 'letterSpacing': '-0.03em',
            }),
            html.Span('-7', style={
                'fontSize': '18px', 'fontWeight': '700', 'color': C['cyan'],
                'fontFamily': FONT_MONO, 'letterSpacing': '-0.03em',
            }),
        ], style={
            'height': '48px', 'display': 'flex', 'alignItems': 'center',
            'padding': '0 22px', 'borderBottom': f'1px solid {BORDER}',
            'flexShrink': '0',
        }),

        html.Nav(nav_items, style={
            'flex': '1', 'padding': '14px 12px', 'overflowY': 'auto',
        }),

        html.Div([
            *([html.Img(src=avatar_src, className='sidebar-avatar')] if avatar_src else []),
            html.P(f'v{pers_version}', style={
                'fontSize': '11px', 'fontWeight': '600', 'color': S[400], 'margin': '0',
                'fontFamily': FONT_MONO,
            }),
            html.P(f'evolved {evolved_label}', style={'fontSize': '10px', 'color': S[600], 'marginTop': '3px'}),
        ], style={
            'padding': '18px 22px', 'borderTop': f'1px solid {BORDER}',
        }),
    ], style={
        'width': '232px', 'flexShrink': '0',
        'backgroundColor': V[800],
        'borderRight': f'1px solid {BORDER}',
        'display': 'flex', 'flexDirection': 'column',
        'height': '100vh',
    })


def build_topbar(stats=None):
    if stats is None:
        stats = {}
    uptime    = stats.get('uptime', 'unknown')
    post_count = stats.get('post_count', 0)

    return html.Header([
        html.Div([
            html.Span('uptime', style={'fontSize': '10px', 'color': S[600],
                                       'fontFamily': FONT_MONO, 'marginRight': '6px'}),
            html.Span(uptime, style={'fontSize': '12px', 'color': S[400]}),
        ], style={'display': 'flex', 'alignItems': 'center'}),
        html.Div([
            html.Span('posts', style={'fontSize': '10px', 'color': S[600],
                                      'fontFamily': FONT_MONO, 'marginRight': '6px'}),
            html.Span(str(post_count), style={'fontSize': '12px', 'color': S[400]}),
        ], style={'display': 'flex', 'alignItems': 'center'}),
    ], style={
        'height': '48px', 'display': 'flex', 'alignItems': 'center',
        'justifyContent': 'flex-end', 'gap': '28px', 'padding': '0 32px',
        'borderBottom': f'1px solid {BORDER}',
        'backgroundColor': V[800], 'flexShrink': '0',
    })


# ─── SHARED UI HELPERS ────────────────────────────────────────────────────────
def page_header(title, subtitle, blink=False):
    return html.Div([
        html.H1(title.upper(), style={
            'fontSize': '13px', 'fontWeight': '700', 'color': S['white'],
            'letterSpacing': '0.1em', 'fontFamily': FONT_MONO, 'margin': '0',
        }),
        html.P(subtitle, style={
            'fontSize': '12px', 'color': S[600], 'marginTop': '5px', 'letterSpacing': '0.01em',
        }),
    ], style={'marginBottom': '32px'})

def card(children, style=None, border_color=None, hover=True, extra_class=''):
    cls = 'card-border' + (' ' + extra_class if extra_class else '')
    base = {'borderRadius': '8px', 'padding': '20px'}
    if border_color:
        base['border'] = f'1px solid {border_color}'
        base['backgroundColor'] = V[700]
    if style:
        base.update(style)
    return html.Div(children, className=cls, style=base)

def type_badge(post_type):
    cls_map = {'reddit_video': 'badge-cursed', 'thought_card': 'badge-thought', 'system_log': 'badge-syslog', 'repost': 'badge-repost'}
    label_map = {'reddit_video': 'VID', 'thought_card': 'THT', 'system_log': 'SYS', 'repost': 'RPT'}
    return html.Span(label_map.get(post_type, post_type[:3].upper()), className=cls_map.get(post_type, 'badge-repost'))

def _strength_badge(strength: float | None):
    """Small inline badge showing content strength percentile."""
    if strength is None:
        return html.Span()
    pct   = round(strength * 100)
    rank  = 100 - pct
    color = C['green'] if pct >= 75 else (C['orange'] if pct >= 40 else C['red'])
    label = f'top {rank}%' if rank > 0 else 'top 1%'
    return html.Span(label, style={
        'fontSize': '10px', 'padding': '2px 6px', 'borderRadius': '3px',
        'color': color, 'backgroundColor': color + '18',
        'border': f'1px solid {color}33', 'fontFamily': FONT_MONO,
        'flexShrink': '0',
    })


def stat_card(icon_el, label, value, sub=None, color=C['cyan'], trend=None):
    trend_el = html.Span(
        f'+{trend}%' if trend >= 0 else f'{trend}%',
        style={'fontSize': '12px', 'color': C['green'] if trend >= 0 else C['red']}
    ) if trend is not None else html.Span()

    return html.Div([
        html.Div([
            html.Div(icon_el, style={
                'width': '36px', 'height': '36px', 'borderRadius': '6px',
                'backgroundColor': color + '1a',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            }),
            trend_el,
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '12px'}),
        html.P(str(value), style={
            'fontSize': '22px', 'fontWeight': '600', 'color': S['white'],
            'margin': '0 0 4px 0', 'lineHeight': '1',
        }),
        html.P(label, style={'fontSize': '11px', 'color': S[500], 'margin': '0', 'fontWeight': '500'}),
        html.P(sub, style={'fontSize': '11px', 'color': S[600], 'marginTop': '3px'}) if sub else html.Span(),
    ], className='card-border', style={
        'borderRadius': '10px', 'padding': '18px',
        'border': f'1px solid {BORDER}',
        'backgroundColor': V[700],
    })

def filter_button(label, key, active_key, color=C['cyan']):
    is_active = key == active_key
    return html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
        'fontFamily': FONT, 'fontSize': '10px',
        'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
        'border': f'1px solid {color + "4d" if is_active else BORDER}',
        'backgroundColor': color + '1a' if is_active else 'transparent',
        'color': color if is_active else S[400],
        'transition': 'all 150ms',
    })


# ─── INLINE LIST HELPERS ──────────────────────────────────────────────────────
def _sub_list_html(data):
    """Render top subreddits as ranked HTML rows (name / mini-bar / count)."""
    if not data:
        return html.P('no data', style={'fontSize': '11px', 'color': S[600]})
    max_count = max(d['count'] for d in data) if data else 1
    rows = []
    for i, d in enumerate(data, 1):
        pct = (d['count'] / max_count) * 100
        rows.append(html.Div([
            html.Span(str(i), className='sub-row-rank'),
            html.Span(f'r/{d["name"]}', style={'fontSize': '12px', 'color': S[300], 'flex': '1', 'minWidth': '0'}),
            html.Div(html.Div(className='sub-row-bar', style={'width': f'{pct}%'}),
                     className='sub-row-bar-wrap'),
            html.Span(f'{d["count"]:,}', style={
                'fontSize': '10px', 'color': S[500], 'fontFamily': FONT_MONO, 'flexShrink': '0',
            }),
        ], className='sub-row'))
    return html.Div(rows, className='sub-row-list')


def _corpus_sub_list_html(data):
    """Render corpus subreddit distribution as HTML bar rows."""
    if not data:
        return html.P('no data', style={'fontSize': '11px', 'color': S[600]})
    max_posts = max(d['posts'] for d in data) if data else 1
    rows = []
    for d in data:
        pct = (d['posts'] / max_posts) * 100
        rows.append(html.Div([
            html.Div([
                html.Span(f'r/{d["subreddit"]}', style={'fontSize': '12px', 'color': S[300]}),
                html.Span(f'{d["posts"]:,}', style={'fontSize': '11px', 'color': C['cyan'], 'fontFamily': FONT_MONO}),
            ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '6px'}),
            html.Div(html.Div(style={
                'height': '100%', 'width': f'{pct}%',
                'backgroundColor': C['cyan'], 'borderRadius': '2px', 'opacity': '0.6',
            }), style={'height': '4px', 'backgroundColor': BORDER, 'borderRadius': '2px'}),
        ], style={'padding': '8px 0', 'borderBottom': f'1px solid {BORDER}'}))
    return html.Div(rows)


# ─── CHARTS ───────────────────────────────────────────────────────────────────
def make_activity_chart(activity_data):
    dates = [d['date'] for d in activity_data]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=dates, y=[d['posts'] for d in activity_data],        name='posts',        line=dict(color=C['cyan'],   width=2), mode='lines'))
    fig.add_trace(go.Scatter(x=dates, y=[d['observations'] for d in activity_data], name='observations', line=dict(color=C['green'],  width=2), mode='lines'))
    fig.add_trace(go.Scatter(x=dates, y=[d['entities'] for d in activity_data],     name='entities',     line=dict(color=C['purple'], width=2), mode='lines'))
    fig.update_layout(**CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER, tickangle=0, showgrid=True),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER, showgrid=True),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1,
                    font=dict(size=9, color=S[400], family=FONT), bgcolor='rgba(0,0,0,0)'),
        margin=dict(l=0, r=8, t=28, b=0),
    )
    return fig

def make_pie_chart(type_distribution):
    fig = go.Figure(go.Pie(
        labels=[d['name'] for d in type_distribution],
        values=[d['value'] for d in type_distribution],
        marker_colors=[d['color'] for d in type_distribution],
        hole=0.55,
        textfont=dict(family=FONT, size=9, color='white'),
        hovertemplate='%{label}: %{value}%<extra></extra>',
        opacity=0.85,
    ))
    fig.update_layout(**CHART_LAYOUT, height=140,
                      margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    return fig

def make_subreddits_chart(top_subreddits):
    names  = [d['name']  for d in reversed(top_subreddits)]
    counts = [d['count'] for d in reversed(top_subreddits)]
    fig = go.Figure(go.Bar(
        x=counts, y=names, orientation='h',
        marker=dict(color=C['cyan'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{y}: %{x}<extra></extra>',
    ))
    fig.update_layout(**CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT), gridcolor=BORDER,
                   zerolinecolor=BORDER),
        yaxis=dict(tickfont=dict(size=9, color=S[400], family=FONT),
                   gridcolor='rgba(0,0,0,0)', zerolinecolor='rgba(0,0,0,0)'),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig


# ─── PAGE: OVERVIEW ───────────────────────────────────────────────────────────
def _stat_cell(label, value, sub=None, color=C['cyan']):
    return html.Div([
        html.Div(label, className='stat-cell-label'),
        html.Div(str(value), className='stat-cell-value', style={'color': color}),
        html.Div(sub, className='stat-cell-sub') if sub else html.Span(),
    ], className='stat-cell')


def page_overview():
    activity_data  = load_activity_data()
    top_subreddits = load_top_subreddits()
    stats          = load_stats()

    hero_jpg = os.path.join(os.path.dirname(__file__), 'assets', 'unit7.jpg')
    hero_png = os.path.join(os.path.dirname(__file__), 'assets', 'unit7.png')
    hero_src = '/assets/unit7.jpg' if os.path.exists(hero_jpg) else ('/assets/unit7.png' if os.path.exists(hero_png) else None)

    return html.Div([
        *([html.Img(src=hero_src, className='image-hero')] if hero_src else []),

        page_header('System Overview', 'real-time monitoring · unit-7 autonomous posting system'),

        # 4-stat connected row
        html.Div([
            _stat_cell('Total posts',  stats['post_count'],
                       f'uptime {stats["uptime"]}', color=C['cyan']),
            _stat_cell('Observations', stats['obs_count'],
                       'last 12 active in prompts', color=C['green']),
            _stat_cell('Entities',     stats['entity_count'],
                       'seeded + discovered', color=C['purple']),
            _stat_cell('Replies sent', stats['reply_count'],
                       'unique comments', color=C['orange']),
        ], className='stat-row'),

        # Activity chart (full width)
        card([
            html.Div([
                html.P('Post activity', style={'fontSize': '13px', 'fontWeight': '600',
                                               'color': S['white'], 'margin': '0'}),
                html.P(f'last {len(activity_data)} days · posts / observations / entities',
                       style={'fontSize': '11px', 'color': S[500], 'marginTop': '3px'}),
            ], style={'marginBottom': '16px'}),
            dcc.Graph(figure=make_activity_chart(activity_data), config={'displayModeBar': False},
                      style={'height': '200px'}),
        ], style={'padding': '22px', 'marginBottom': '16px'}),

        # Two columns: top subreddits + personality snapshot
        html.Div([
            card([
                html.P('Top subreddits', style={'fontSize': '13px', 'fontWeight': '600',
                                                 'color': S['white'], 'margin': '0 0 14px 0'}),
                _sub_list_html(top_subreddits),
            ], style={'padding': '22px'}),

            card([
                html.P('Personality', style={'fontSize': '13px', 'fontWeight': '600',
                                              'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P(f'v{stats["pers_version"]} · evolves every 14 posts',
                       style={'fontSize': '11px', 'color': S[500], 'marginBottom': '16px'}),
                html.Div([
                    html.Span('avg reddit score', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        f'{stats["avg_score"]:,} pts' if stats['avg_score'] else '—',
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center',
                          'borderBottom': f'1px solid {BORDER}', 'paddingBottom': '12px', 'marginBottom': '12px'}),
                html.Div([
                    html.Span('corpus size', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        f'{stats["corpus_count"]:,} posts',
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center',
                          'borderBottom': f'1px solid {BORDER}', 'paddingBottom': '12px', 'marginBottom': '12px'}),
                html.Div([
                    html.Span('across subreddits', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        str(stats['corpus_subs']),
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center'}),
            ], style={'padding': '22px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}),
    ])


# ─── PAGE: POSTS ──────────────────────────────────────────────────────────────
def page_posts():
    posts = load_posts()
    return html.Div([
        page_header('Posts', f'{len(posts)} total posts // instagram feed log'),

        html.Div([
            html.Div(id='posts-buttons-row', children=_render_post_filter_buttons('ALL')),
            html.Div([
                html.Div(icon_search('#909090', 14), style=ICON_WRAPPER),
                dcc.Input(id='posts-search', type='text',
                          placeholder='search captions, subreddits...',
                          debounce=True, style={**SEARCH_STYLE, 'width': '100%'}),
            ], style={'position': 'relative', 'flex': '1', 'maxWidth': '420px', 'marginLeft': 'auto'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '12px',
                  'flexWrap': 'wrap', 'marginBottom': '24px'}),

        dcc.Store(id='posts-filter-state', data='ALL'),
        dcc.Store(id='posts-expanded', data=None),
        html.Div(id='posts-grid'),
    ])

def _render_post_filter_buttons(active):
    items = [('ALL', 'All'), ('reddit_video', 'Video'), ('repost', 'Repost'), ('thought_card', 'Thought card'), ('system_log', 'System log')]
    return html.Div([
        html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px',
            'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "4d" if key == active else BORDER}',
            'backgroundColor': C['cyan'] + '1a' if key == active else 'transparent',
            'color': C['cyan'] if key == active else S[400],
            'transition': 'all 150ms',
        }) for key, label in items
    ], style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_posts_grid(filter_type, search, expanded_id=None):
    posts = load_posts()
    filtered = [
        p for p in posts
        if (filter_type == 'ALL' or p['type'] == filter_type)
        and (not search or search.lower() in (p['caption'] or '').lower()
             or search.lower() in (p.get('description') or '').lower()
             or (p.get('subreddit') and search.lower() in p['subreddit'].lower()))
    ]
    if not filtered:
        return html.Div([
            html.P('no posts match this filter', style={'fontSize': '14px', 'color': S[500]}),
            html.P('unit-7 has not posted this type. or it is hidden. one of these.',
                   style={'fontSize': '12px', 'color': S[700], 'marginTop': '4px'}),
        ], style={'textAlign': 'center', 'padding': '64px 0'})

    cards = []
    for p in filtered:
        is_open = str(p['id']) == str(expanded_id)
        strength = content_strength(p['reddit_score'], p['subreddit']) if p.get('reddit_score') and p.get('subreddit') else None

        # Collapsed summary row
        summary = html.Div([
            html.Div([
                type_badge(p['type']),
                html.Span(
                    f'r/{p["subreddit"]}' if p.get('subreddit') else '',
                    style={'fontSize': '11px', 'color': S[500], 'marginLeft': '8px'},
                ),
            ], style={'display': 'flex', 'alignItems': 'center', 'flex': '1', 'minWidth': '0'}),
            html.Span(fmt_dt(p['timestamp']), style={'fontSize': '10px', 'color': S[600], 'flexShrink': '0'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px', 'marginBottom': '10px'})

        caption_el = html.P(
            p['caption'] or '—',
            className='caption-clamp',
            style={'marginBottom': '10px'},
        )

        expand_btn = html.Button(
            '↑ hide' if is_open else '↓ details',
            id={'type': 'post-expand-btn', 'index': str(p['id'])},
            n_clicks=0,
            className='expand-btn open' if is_open else 'expand-btn',
        )

        # Detail section (shown when expanded)
        detail_children = [
            html.P(p['caption'] or '—', style={
                'fontSize': '13px', 'color': S[200], 'lineHeight': '1.7', 'marginBottom': '12px',
            }),
        ]
        if p.get('description'):
            detail_children.append(html.Div([
                html.Span('what it shows: ', style={'fontSize': '10px', 'color': S[600], 'fontFamily': FONT_MONO}),
                html.Span(p['description'], style={'fontSize': '11px', 'color': S[400], 'fontStyle': 'italic'}),
            ], style={'marginBottom': '12px'}))
        if p.get('subreddit'):
            detail_children.append(html.Div([
                html.Span(f'r/{p["subreddit"]}', style={'fontSize': '12px', 'color': S[300], 'fontWeight': '500'}),
                html.Span(f' · {p["reddit_score"]:,} pts', style={'fontSize': '12px', 'color': C['green']}),
                *([html.Span(' · '), _strength_badge(strength)] if strength else []),
            ], style={'marginBottom': '8px'}))
        if p.get('id'):
            detail_children.append(html.P(
                str(p['id']), style={'fontSize': '10px', 'color': S[600], 'fontFamily': FONT_MONO, 'margin': '0'},
            ))

        detail_el = html.Div(detail_children,
                             className='post-detail' if is_open else 'post-detail post-detail-hidden')

        cards.append(html.Div([
            summary,
            caption_el,
            html.Div([expand_btn], style={'display': 'flex', 'justifyContent': 'flex-end'}),
            detail_el,
        ], className='card-border', style={
            'borderRadius': '10px', 'padding': '16px',
            'backgroundColor': V[700],
        }))

    return html.Div(cards, style={
        'display': 'grid',
        'gridTemplateColumns': 'repeat(auto-fill, minmax(300px, 1fr))',
        'gap': '12px',
    })


# ─── PAGE: OBSERVATIONS ───────────────────────────────────────────────────────
def page_observations():
    observations = load_observations()
    posts        = load_posts()
    post_map     = {p['id']: p for p in posts}

    items = []
    for i, obs in enumerate(observations):
        post = post_map.get(obs['post_id'])
        is_active = i < 12
        dot_color = C['cyan'] if is_active else BORDER2

        dot_bg    = C['cyan'] + '33' if is_active else BORDER + '80'
        dot_inner = C['cyan'] if is_active else S[600]

        items.append(html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '-32px', 'top': '6px',
                'width': '14px', 'height': '14px', 'borderRadius': '50%',
                'border': f'2px solid {dot_color}',
                'backgroundColor': dot_bg,
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            }, children=[
                html.Div(style={'width': '6px', 'height': '6px', 'borderRadius': '50%',
                                'backgroundColor': dot_inner})
            ]),
            html.Div([
                html.Div([
                    html.Div([
                        html.Span('active', className='badge-cursed', style={'marginRight': '8px'}) if is_active else html.Span(),
                        html.Span(f'OBS #{str(obs["id"]).zfill(3)}', style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                    html.Span(fmt_dt(obs['timestamp']), style={'fontSize': '10px', 'color': S[700]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '8px'}),

                html.P(f'"{obs["text"]}"', style={
                    'fontSize': '14px', 'color': S[200], 'lineHeight': '1.6',
                    'marginBottom': '12px' if post else '0',
                }),

                html.Div([
                    html.P('Source post', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '4px'}),
                    html.Div([
                        type_badge(post['type']),
                        html.Span(obs.get('post_title') or post['id'],
                                  style={'fontSize': '10px', 'color': S[500], 'marginLeft': '8px'}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}'}) if post else html.Span(),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {C["cyan"] + "26" if is_active else BORDER}',
                'backgroundColor': V[700],
            }),
        ], style={'position': 'relative', 'marginBottom': '16px'}))

    return html.Div([
        page_header('Observations', f'{len(observations)} logged // last 12 injected into every caption prompt'),

        html.Div([
            html.Div(className='pulse-slow', style={
                'width': '6px', 'height': '6px', 'borderRadius': '50%',
                'backgroundColor': C['cyan'], 'marginTop': '5px', 'flexShrink': '0',
            }),
            html.P(
                'each post triggers an observation — a single-sentence assessment of what unit-7 noticed. '
                'the 12 most recent are injected into every future gemini prompt, building an accumulated memory layer.',
                style={'fontSize': '11px', 'color': S[400], 'lineHeight': '1.6', 'margin': '0'},
            ),
        ], style={
            'display': 'flex', 'gap': '12px', 'alignItems': 'flex-start',
            'border': f'1px solid {C["cyan"]}33', 'backgroundColor': C['cyan'] + '0d',
            'borderRadius': '8px', 'padding': '12px 16px', 'marginBottom': '28px',
        }),

        html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '7px', 'top': '0', 'bottom': '0',
                'width': '1px',
                'background': f'linear-gradient(to bottom, {C["cyan"]}66, {BORDER}, transparent)',
            }),
            html.Div(items, style={'paddingLeft': '32px'}),
        ], style={'position': 'relative'}),
    ])


# ─── PAGE: ENTITIES ───────────────────────────────────────────────────────────
def page_entities():
    entities = load_entities()
    type_counts = {}
    for e in entities:
        type_counts[e['type']] = type_counts.get(e['type'], 0) + 1
    total_encounters = sum(e['encounter_count'] for e in entities)

    return html.Div([
        page_header('Entity Brain', f'{len(entities)} entities known // accumulated understanding over {total_encounters} encounters'),

        html.Div([
            html.Div([
                html.P(str(type_counts.get(t, 0)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': col,
                    'margin': '0 0 2px 0', 'textAlign': 'center',
                }),
                html.P(t, style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '12px',
                'border': f'1px solid {col}33',
                'backgroundColor': V[700],
            })
            for t, col in TYPE_COLORS.items()
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(5, 1fr)', 'gap': '8px', 'marginBottom': '20px'}),

        dcc.Store(id='entities-filter-state', data='ALL'),
        dcc.Store(id='entities-sort-state', data={'by': 'encounter_count', 'desc': True}),

        html.Div([
            html.Div(id='entities-type-buttons', children=_render_entity_type_buttons('ALL')),
            html.Div([
                html.Span('sort:', style={'fontSize': '10px', 'color': S[500]}),
                html.Div(id='entities-sort-buttons', children=_render_entity_sort_buttons('encounter_count', True)),
            ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px', 'marginLeft': 'auto'}),
            html.Div([
                html.Div(icon_search('#909090', 14), style=ICON_WRAPPER),
                dcc.Input(id='entities-search', type='text', placeholder='search entities...',
                          debounce=True, style={**SEARCH_STYLE, 'width': '220px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px',
                  'flexWrap': 'wrap', 'marginBottom': '16px'}),

        html.Div(id='entities-list', children=_render_entities('ALL', 'encounter_count', True, '')),
    ])

def _render_entity_type_buttons(active):
    types = [('ALL', None)] + list(TYPE_COLORS.items())
    btns = []
    for t, col in types:
        is_active = t == active
        c = col or C['cyan']
        btns.append(html.Button(t, id={'type': 'entity-type-btn', 'index': t}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 10px',
            'borderRadius': '4px', 'cursor': 'pointer', 'transition': 'all 150ms',
            'border': f'1px solid {c + "4d" if is_active else BORDER}',
            'backgroundColor': c + '1a' if is_active else 'transparent',
            'color': c if is_active else S[400],
        }))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_entity_sort_buttons(sort_by, sort_desc):
    opts = [('encounter_count', 'encounter count'), ('name', 'name'), ('last_updated', 'last updated')]
    btns = []
    for s, label in opts:
        is_active = s == sort_by
        arrow = icon_chevron_down(C['cyan']) if (is_active and sort_desc) else (icon_chevron_up(C['cyan']) if is_active else None)
        btns.append(html.Button(
            [label] + ([html.Span(style={'marginLeft': '4px', 'display': 'inline-flex'}), arrow] if arrow else []),
            id={'type': 'entity-sort-btn', 'index': s}, n_clicks=0,
            style={
                'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 8px',
                'borderRadius': '4px', 'cursor': 'pointer', 'display': 'inline-flex',
                'alignItems': 'center', 'gap': '4px', 'transition': 'all 150ms',
                'border': f'1px solid {C["cyan"] + "4d" if is_active else BORDER}',
                'backgroundColor': C['cyan'] + '1a' if is_active else 'transparent',
                'color': C['cyan'] if is_active else S[400],
            }
        ))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px'})

def _render_entities(filter_type, sort_by, sort_desc, search):
    entities = load_entities()
    filtered = [
        e for e in entities
        if (filter_type == 'ALL' or e['type'] == filter_type)
        and (not search or search.lower() in e['name'].lower()
             or search.lower() in (e['unit7_understanding'] or '').lower())
    ]
    if sort_by == 'name':
        filtered.sort(key=lambda e: e['name'], reverse=sort_desc)
    elif sort_by == 'last_updated':
        filtered.sort(key=lambda e: e['last_updated'] or '', reverse=sort_desc)
    else:
        filtered.sort(key=lambda e: e['encounter_count'], reverse=sort_desc)

    max_count = max((e['encounter_count'] for e in entities), default=1)
    items = []
    for e in filtered:
        col = TYPE_COLORS.get(e['type'], C['cyan'])
        pct = (e['encounter_count'] / max_count) * 100
        items.append(html.Div([
            html.Div([
                html.Div([
                    html.Div([
                        html.Span(e['name'], style={'fontSize': '14px', 'fontWeight': '600',
                                                     'color': S['white'], 'marginRight': '8px'}),
                        html.Span(e['type'], style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': col, 'backgroundColor': col + '1a', 'border': f'1px solid {col}33',
                        }),
                        html.Span('seeded', style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': S[600], 'backgroundColor': BORDER + '80',
                            'border': f'1px solid {BORDER}', 'marginLeft': '6px',
                        }) if e['first_seen_post_id'] == 'seed' else html.Span(),
                    ], style={'display': 'flex', 'alignItems': 'center', 'marginBottom': '6px'}),
                    html.Div([
                        html.Div([
                            html.Div(style={
                                'height': '100%', 'width': f'{pct}%',
                                'backgroundColor': col, 'borderRadius': '2px',
                                'transition': 'width 500ms',
                            })
                        ], style={'flex': '1', 'height': '4px', 'backgroundColor': V[900],
                                  'borderRadius': '2px', 'overflow': 'hidden'}),
                        html.Span(f'×{e["encounter_count"]}', style={
                            'fontSize': '12px', 'fontWeight': '700', 'color': col, 'marginLeft': '8px',
                        }),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'flex': '1'}),
                html.Div([
                    html.P('last seen', style={'fontSize': '9px', 'color': S[700], 'margin': '0'}),
                    html.P(fmt_date(e['last_updated'], '%d %b') if e.get('last_updated') else '—',
                           style={'fontSize': '10px', 'color': S[400], 'margin': '0'}),
                ], style={'textAlign': 'right', 'flexShrink': '0'}),
            ], style={'display': 'flex', 'gap': '16px', 'alignItems': 'flex-start'}),

            html.Div([
                html.P('unit-7 understanding', style={
                    'fontSize': '9px', 'color': S[500], 'margin': '0 0 4px 0',
                }),
                html.P(f'"{e["unit7_understanding"]}"', style={
                    'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                    'fontStyle': 'italic', 'margin': '0',
                }),
            ], style={'marginTop': '12px', 'paddingTop': '12px', 'borderTop': f'1px solid {BORDER}'}),

        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px',
            'border': f'1px solid {col}33',
            'backgroundColor': V[700],
        }))
    return html.Div(items)


# ─── PAGE: PERSONALITY ────────────────────────────────────────────────────────
def page_personality():
    all_pers = load_personality()
    if not all_pers:
        return html.Div([
            page_header('Personality', 'no personality data yet'),
            html.P('unit-7 has not evolved yet. run the bot first.',
                   style={'fontSize': '12px', 'color': S[500]}),
        ])

    current  = all_pers[-1]
    previous = list(reversed(all_pers[:-1]))

    post_count = _val("SELECT COUNT(*) FROM posts")
    next_evo   = ((post_count // 14) + 1) * 14
    evo_pct    = ((post_count % 14) / 14) * 100

    return html.Div([
        page_header('Personality', f'evolves every 14 posts // current version: v{current["version"]}'),

        html.Div([
            html.Div(className='scanline', style={
                'position': 'absolute', 'inset': '0', 'pointerEvents': 'none', 'borderRadius': '8px',
            }),
            html.Div([
                html.Div([
                    html.Div([
                        html.Div(icon_cpu(C['cyan'], 15), className='glow-cyan', style={
                            'width': '32px', 'height': '32px', 'borderRadius': '6px',
                            'backgroundColor': C['cyan'] + '26', 'border': f'1px solid {C["cyan"]}4d',
                            'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                        }),
                        html.Div([
                            html.P('Active personality state', style={
                                'fontSize': '12px', 'fontWeight': '600', 'color': C['cyan'], 'margin': '0',
                            }),
                            html.P(f'version {current["version"]} // {current["post_count"]} posts at evolution time',
                                   style={'fontSize': '10px', 'color': S[500]}),
                        ]),
                    ], style={'display': 'flex', 'gap': '12px', 'alignItems': 'flex-start'}),

                    html.Div([
                        html.Span([
                            html.Span(className='pulse-slow', style={
                                'display': 'inline-block', 'width': '6px', 'height': '6px',
                                'borderRadius': '50%', 'backgroundColor': C['green'],
                                'marginRight': '6px',
                            }),
                            'active',
                        ], style={
                            'display': 'inline-flex', 'alignItems': 'center',
                            'fontSize': '10px', 'color': C['green'],
                            'backgroundColor': C['green'] + '1a', 'border': f'1px solid {C["green"]}40',
                            'padding': '4px 10px', 'borderRadius': '4px',
                        }),
                        html.P(fmt_date(current['updated_at']),
                               style={'fontSize': '9px', 'color': S[700], 'marginTop': '4px', 'textAlign': 'right'}),
                    ], style={'textAlign': 'right'}),
                ], style={'display': 'flex', 'justifyContent': 'space-between',
                          'alignItems': 'flex-start', 'marginBottom': '16px'}),

                html.Div([
                    html.P('// personality.text', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '8px'}),
                    html.P(current['text'], style={
                        'fontSize': '14px', 'color': S[200], 'lineHeight': '1.7', 'margin': '0',
                    }),
                ], style={
                    'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                    'borderRadius': '6px', 'padding': '16px', 'marginBottom': '16px',
                }),

                html.Div([
                    html.Div([
                        html.P(f'v{current["version"]}', style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['cyan'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('Version', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P(str(current['post_count']), style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['green'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('Posts at evolution', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P('14', style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['purple'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('Posts per cycle', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(3, 1fr)', 'gap': '12px'}),
            ]),
        ], className='card-border glow-cyan', style={
            'borderRadius': '8px', 'padding': '24px', 'marginBottom': '16px',
            'border': f'1px solid {C["cyan"]}4d', 'position': 'relative', 'overflow': 'hidden',
            'backgroundColor': V[700],
        }),

        html.Div([
            html.Div([
                html.Div([
                    icon_trending(C['purple'], 14),
                    html.Div([
                        html.P('Next evolution', style={'fontSize': '12px', 'color': S[300], 'margin': '0'}),
                        html.P(f'triggers at {next_evo} posts // {next_evo - post_count} remaining',
                               style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'marginLeft': '12px'}),
                ], style={'display': 'flex', 'alignItems': 'center'}),
                html.Div([
                    html.Div([
                        html.Div(style={
                            'height': '100%', 'width': f'{evo_pct:.0f}%',
                            'background': f'linear-gradient(to right, {C["purple"]}, {C["cyan"]})',
                            'borderRadius': '3px',
                        }),
                    ], style={'width': '160px', 'height': '6px', 'backgroundColor': V[900],
                              'borderRadius': '3px', 'overflow': 'hidden', 'marginBottom': '4px'}),
                    html.P(f'{post_count} / {next_evo} posts', style={'fontSize': '9px', 'color': S[700], 'textAlign': 'right'}),
                ]),
            ], style={'display': 'flex', 'justifyContent': 'space-between', 'alignItems': 'center'}),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '24px',
            'backgroundColor': V[700],
        }),

        html.P('Evolution history', style={'fontSize': '12px', 'color': S['white'], 'marginBottom': '16px'}),

        html.Div([
            html.Div(style={
                'position': 'absolute', 'left': '7px', 'top': '0', 'bottom': '0', 'width': '1px',
                'background': f'linear-gradient(to bottom, {C["purple"]}66, {BORDER}, transparent)',
            }),
            html.Div([
                html.Div([
                    html.Div(style={
                        'position': 'absolute', 'left': '-32px', 'top': '6px',
                        'width': '14px', 'height': '14px', 'borderRadius': '50%',
                        'border': f'2px solid {C["purple"]}66', 'backgroundColor': C['purple'] + '1a',
                        'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                    }, children=[
                        html.Div(style={'width': '6px', 'height': '6px', 'borderRadius': '50%',
                                        'backgroundColor': C['purple'] + 'aa'})
                    ]),
                    html.Div([
                        html.Div([
                            html.Span(f'v{p["version"]}', style={
                                'fontSize': '10px', 'fontWeight': '700', 'color': C['purple'],
                                'backgroundColor': C['purple'] + '1a', 'border': f'1px solid {C["purple"]}33',
                                'padding': '2px 8px', 'borderRadius': '3px',
                            }),
                            html.Span(f'{p["post_count"]} posts', style={
                                'fontSize': '10px', 'color': S[500], 'marginLeft': '8px',
                            }),
                        ], style={'display': 'flex', 'alignItems': 'center'}),
                        html.Span(fmt_date(p['updated_at']), style={'fontSize': '10px', 'color': S[700]}),
                    ], style={'display': 'flex', 'justifyContent': 'space-between',
                              'alignItems': 'center', 'marginBottom': '8px'}),
                    html.P(p['text'], style={
                        'fontSize': '12px', 'color': S[400], 'lineHeight': '1.6', 'margin': '0',
                    }),
                ], className='card-border', style={
                    'position': 'relative', 'borderRadius': '8px', 'padding': '16px', 'marginBottom': '12px',
                    'backgroundColor': V[700],
                })
                for p in previous
            ], style={'paddingLeft': '32px'}),
        ], style={'position': 'relative'}),
    ])


# ─── PAGE: USER PROFILES ──────────────────────────────────────────────────────
def page_user_profiles():
    profiles  = load_user_profiles()
    replies   = load_replied_comments()
    return html.Div([
        html.Div([
            html.Div([
                html.H1('User profiles', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'margin': '0'}),
                html.P(f'{len(profiles)} tracked commenters // {len(replies)} total replies sent',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search('#909090', 14), style=ICON_WRAPPER),
                dcc.Input(id='profiles-search', type='text', placeholder='search users...',
                          debounce=True, style={**SEARCH_STYLE, 'width': '220px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '24px'}),

        dcc.Store(id='selected-profile', data=None),

        html.Div([
            html.Div(id='profile-list', style={'gridColumn': 'span 2'}),
            html.Div(id='profile-detail', style={'gridColumn': 'span 3'}),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(5, 1fr)', 'gap': '16px'}),
    ])

def _interaction_badge(count):
    if count >= 10:
        return html.Span('power user', style={
            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['green'], 'backgroundColor': C['green'] + '1a', 'border': f'1px solid {C["green"]}40',
        })
    elif count >= 5:
        return html.Span('regular', style={
            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['cyan'], 'backgroundColor': C['cyan'] + '1a', 'border': f'1px solid {C["cyan"]}4d',
        })
    return html.Span('occasional', style={
        'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
        'color': S[600], 'backgroundColor': BORDER + '80', 'border': f'1px solid {BORDER}',
    })

def _render_profile_list(search, selected):
    profiles = load_user_profiles()
    filtered = [u for u in profiles
                if not search or search.lower() in u['username'].lower()
                or search.lower() in (u['notes'] or '').lower()]
    items = []
    for u in filtered:
        is_sel = u['username'] == selected
        items.append(html.Div([
            html.Div([
                html.Div(u['username'][0].upper(), style={
                    'width': '36px', 'height': '36px', 'borderRadius': '50%',
                    'border': f'2px solid {C["cyan"] + "66" if is_sel else BORDER}',
                    'backgroundColor': C['cyan'] + '1a' if is_sel else V[700],
                    'color': C['cyan'] if is_sel else S[500],
                    'fontSize': '14px', 'fontWeight': '700',
                    'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                    'flexShrink': '0',
                }),
                html.Div([
                    html.Div([
                        html.Span(f'@{u["username"]}', style={
                            'fontSize': '12px', 'fontWeight': '600',
                            'color': C['cyan'] if is_sel else S[200],
                        }),
                        _interaction_badge(u['interaction_count']),
                    ], style={'display': 'flex', 'justifyContent': 'space-between',
                              'alignItems': 'center', 'marginBottom': '4px'}),
                    html.P(u['notes'] or '—', style={
                        'fontSize': '10px', 'color': S[500], 'lineHeight': '1.5', 'margin': '0 0 8px 0',
                        'display': '-webkit-box', 'WebkitLineClamp': '2',
                        'WebkitBoxOrient': 'vertical', 'overflow': 'hidden',
                    }),
                    html.Div([
                        html.Span(f'{u["interaction_count"]} replies',
                                  style={'fontSize': '9px', 'color': S[700]}),
                        html.Span(fmt_date(u['last_reply'], '%d %b') if u.get('last_reply') else '—',
                                  style={'fontSize': '9px', 'color': S[700]}),
                    ], style={'display': 'flex', 'gap': '12px'}),
                ], style={'flex': '1', 'minWidth': '0'}),
            ], style={'display': 'flex', 'gap': '12px'}),
        ], id={'type': 'profile-card', 'index': u['username']}, n_clicks=0,
           className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "4d" if is_sel else BORDER}',
            'backgroundColor': C['cyan'] + '08' if is_sel else 'transparent',
            'backgroundColor': V[700],
        }))
    return html.Div(items)

def _render_profile_detail(selected):
    if not selected:
        return html.Div([
            html.Div([
                icon_user(S[700], 24),
                html.P('select a profile to view details',
                       style={'fontSize': '12px', 'color': S[600], 'marginTop': '8px'}),
            ], style={'textAlign': 'center'}),
        ], className='card-border', style={
            'borderRadius': '8px', 'height': '192px',
            'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
            'backgroundColor': V[700],
        })

    profiles = load_user_profiles()
    u = next((x for x in profiles if x['username'] == selected), None)
    if not u:
        return html.Span()

    replied_comments = load_replied_comments()
    user_comments = [c for c in replied_comments if c['username'] == selected]

    return html.Div([
        html.Div([
            html.Div(u['username'][0].upper(), style={
                'width': '56px', 'height': '56px', 'borderRadius': '50%',
                'border': f'2px solid {C["cyan"]}66', 'backgroundColor': C['cyan'] + '1a',
                'color': C['cyan'], 'fontSize': '22px', 'fontWeight': '700',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center', 'flexShrink': '0',
            }),
            html.Div([
                html.P(f'@{u["username"]}', style={
                    'fontSize': '14px', 'fontWeight': '600', 'color': S['white'], 'margin': '0 0 4px 0',
                }),
                _interaction_badge(u['interaction_count']),
                html.Div([
                    html.Span(f'{u["interaction_count"]} interactions',
                              style={'fontSize': '10px', 'color': S[500]}),
                    html.Span(f'last: {fmt_date(u["last_reply"])}' if u.get('last_reply') else '',
                              style={'fontSize': '10px', 'color': S[500]}),
                ], style={'display': 'flex', 'gap': '16px', 'marginTop': '8px'}),
            ]),
        ], style={'display': 'flex', 'gap': '16px', 'marginBottom': '16px'}),

        html.Div([
            html.P('// unit7_assessment', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '6px'}),
            html.P(f'"{u["notes"]}"' if u.get('notes') else '— no notes yet —', style={
                'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6', 'fontStyle': 'italic', 'margin': '0',
            }),
        ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                  'borderRadius': '6px', 'padding': '12px', 'marginBottom': '16px'}),

        html.Div([
            html.P('Interaction history', style={
                'fontSize': '10px', 'color': S[500], 'marginBottom': '12px',
            }),
            html.Div([
                html.Div([
                    html.Div([
                        html.Span('user', style={'fontSize': '9px', 'color': S[600],
                                  'flexShrink': '0', 'marginTop': '8px', 'width': '32px'}),
                        html.Div(f'"{c["comment_text"]}"', style={
                            'fontSize': '11px', 'color': S[400], 'flex': '1',
                            'backgroundColor': V[700], 'border': f'1px solid {BORDER}',
                            'borderRadius': '4px', 'padding': '8px 12px',
                        }),
                    ], style={'display': 'flex', 'gap': '8px', 'alignItems': 'flex-start', 'marginBottom': '6px'}),
                    html.Div([
                        html.Span('U-7', style={'fontSize': '9px', 'color': C['cyan'],
                                  'flexShrink': '0', 'marginTop': '8px', 'width': '32px'}),
                        html.Div(f'"{c["reply_text"]}"', style={
                            'fontSize': '11px', 'color': S[200], 'fontStyle': 'italic', 'flex': '1',
                            'backgroundColor': C['cyan'] + '0d', 'border': f'1px solid {C["cyan"]}33',
                            'borderRadius': '4px', 'padding': '8px 12px',
                        }),
                    ], style={'display': 'flex', 'gap': '8px', 'alignItems': 'flex-start', 'marginBottom': '4px'}),
                    html.P(fmt_dt(c['timestamp']), style={
                        'fontSize': '9px', 'color': S[700], 'textAlign': 'right', 'margin': '0 0 12px 0',
                    }),
                ]) for c in user_comments
            ]) if user_comments else html.P('no replies in log', style={'fontSize': '11px', 'color': S[600]}),
        ]) if user_comments else html.Span(),

    ], className='card-border', style={
        'borderRadius': '8px', 'padding': '20px',
        'border': f'1px solid {C["cyan"]}40',
        'backgroundColor': V[700],
        'position': 'sticky', 'top': '0',
    })


# ─── PAGE: REPLY LOG ──────────────────────────────────────────────────────────
def page_comments():
    replied_comments = load_replied_comments()
    user_profiles    = load_user_profiles()
    n_users = len({c['username'] for c in replied_comments})

    return html.Div([
        html.Div([
            html.Div([
                html.H1('Reply log', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'margin': '0'}),
                html.P(f'{len(replied_comments)} replied comments // {n_users} unique users',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search('#909090', 14), style=ICON_WRAPPER),
                dcc.Input(id='comments-search', type='text', placeholder='search comments...',
                          debounce=True, style={**SEARCH_STYLE, 'width': '240px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '24px'}),

        html.Div([
            html.Div([
                html.P(str(len(replied_comments)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['cyan'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('Total replies', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'backgroundColor': V[700]}),
            html.Div([
                html.P(str(n_users), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['green'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('Unique users', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'backgroundColor': V[700]}),
            html.Div([
                html.P(f'{len(replied_comments)/n_users:.1f}' if n_users else '—', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['purple'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('Avg per user', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'backgroundColor': V[700]}),
            html.Div([
                html.P('100%', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['orange'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('Deduplication', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'backgroundColor': V[700]}),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)',
                  'gap': '12px', 'marginBottom': '24px'}),

        html.Div(id='comments-list', children=_render_comments('')),
    ])

def _render_comments(search):
    replied_comments = load_replied_comments()
    user_profiles    = load_user_profiles()
    profile_map      = {u['username']: u for u in user_profiles}

    filtered = [
        c for c in replied_comments
        if not search or search.lower() in (c['username'] or '').lower()
        or search.lower() in (c['comment_text'] or '').lower()
        or search.lower() in (c['reply_text'] or '').lower()
    ]
    if not filtered:
        return html.Div([
            html.Div(icon_message(S[700], 24), style={'display': 'flex', 'justifyContent': 'center', 'marginBottom': '12px'}),
            html.P('no comments match your search', style={'fontSize': '14px', 'color': S[500]}),
            html.P('unit-7 awaits engagement.', style={'fontSize': '12px', 'color': S[700], 'marginTop': '4px'}),
        ], style={'textAlign': 'center', 'padding': '64px 0'})

    items = []
    for c in filtered:
        profile = profile_map.get(c['username'])
        items.append(html.Div([
            html.Div([
                html.Div([
                    html.Div((c['username'] or '?')[0].upper(), style={
                        'width': '28px', 'height': '28px', 'borderRadius': '50%',
                        'border': f'1px solid {BORDER}', 'backgroundColor': V[700],
                        'color': S[400], 'fontSize': '11px', 'fontWeight': '700',
                        'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                        'flexShrink': '0',
                    }),
                    html.Span(f'@{c["username"]}', style={'fontSize': '12px', 'fontWeight': '600', 'color': S[200]}),
                    html.Span(f'({profile["interaction_count"]} total interactions)',
                              style={'fontSize': '9px', 'color': S[700]}) if profile else html.Span(),
                ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px'}),
                html.Div([
                    html.Span(f'post/{str(c["post_id"])[-6:]}', style={'fontSize': '9px', 'color': S[700]}),
                    html.Span(fmt_dt(c['timestamp']), style={'fontSize': '9px', 'color': S[700]}),
                ], style={'display': 'flex', 'gap': '12px'}),
            ], style={'display': 'flex', 'justifyContent': 'space-between',
                      'alignItems': 'center', 'marginBottom': '12px'}),

            html.Div([
                html.Div([
                    html.Div([
                        html.Div(icon_message(S[500], 10), style={'display': 'flex'}),
                        html.Span('user', style={'fontSize': '9px', 'color': S[500], 'width': '40px'}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'gap': '6px', 'flexShrink': '0', 'paddingTop': '8px'}),
                    html.Div(f'"{c["comment_text"]}"', style={
                        'fontSize': '12px', 'color': S[300], 'flex': '1',
                        'backgroundColor': V[700], 'border': f'1px solid {BORDER}',
                        'borderRadius': '4px', 'padding': '8px 12px',
                    }),
                ], style={'display': 'flex', 'gap': '12px', 'marginBottom': '6px'}),

                html.Div(style={
                    'width': '1px', 'height': '12px', 'backgroundColor': C['cyan'] + '33',
                    'marginLeft': '52px', 'marginBottom': '6px',
                }),

                html.Div([
                    html.Div([
                        html.Div(style={
                            'width': '10px', 'height': '10px', 'borderRadius': '50%',
                            'border': f'1px solid {C["cyan"]}99', 'backgroundColor': C['cyan'] + '33',
                        }),
                        html.Span('U-7', style={'fontSize': '9px', 'color': C['cyan'], 'width': '32px'}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'gap': '6px',
                              'flexShrink': '0', 'paddingTop': '8px'}),
                    html.Div(f'"{c["reply_text"]}"', style={
                        'fontSize': '12px', 'color': S[200], 'fontStyle': 'italic', 'flex': '1',
                        'backgroundColor': C['cyan'] + '0d', 'border': f'1px solid {C["cyan"]}33',
                        'borderRadius': '4px', 'padding': '8px 12px',
                    }),
                ], style={'display': 'flex', 'gap': '12px'}),
            ]),

            html.Div([
                html.Span(f'comment_id: {c["comment_id"]}', style={'fontSize': '9px', 'color': S[700]}),
                html.Span('deduplication: ✓ logged', style={'fontSize': '9px', 'color': S[700]}),
            ], style={
                'display': 'flex', 'justifyContent': 'space-between',
                'marginTop': '12px', 'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}',
            }),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '12px',
            'backgroundColor': V[700],
            'transition': 'border-color 150ms',
        }))
    return html.Div(items)


# ─── DATA: CORPUS ─────────────────────────────────────────────────────────────
# Corpus is a static dataset — cache results forever for the session lifetime.

def load_corpus_by_subreddit():
    return _cached('corpus_by_sub', lambda: _rows(
        "SELECT subreddit, COUNT(*) as posts, ROUND(AVG(score),1) as avg_score "
        "FROM corpus GROUP BY subreddit ORDER BY posts DESC"
    ))

def load_corpus_score_buckets():
    return _cached('corpus_score_buckets', lambda: _rows(
        "SELECT CASE WHEN score < 100 THEN '<100' "
        "            WHEN score < 500 THEN '100-500' "
        "            WHEN score < 2000 THEN '500-2k' "
        "            ELSE '2k+' END as bucket, "
        "COUNT(*) as n "
        "FROM corpus GROUP BY bucket"
    ))

def load_corpus_temporal():
    return _cached('corpus_temporal', lambda: _rows(
        "SELECT strftime('%Y-%m', datetime(created_utc,'unixepoch')) as month, "
        "COUNT(*) as posts, ROUND(AVG(score),1) as avg_score "
        "FROM corpus WHERE created_utc > 0 GROUP BY month ORDER BY month"
    ))

def load_corpus_top_posts(subreddit):
    # Per-subreddit — cache each one separately, forever.
    return _cached(f'corpus_top_{subreddit}', lambda: _rows(
        "SELECT c.title, CAST(c.score AS INTEGER) as score, "
        "strftime('%Y-%m-%d', datetime(c.created_utc,'unixepoch')) as date, "
        "p.actual_pct, p.predicted_pct "
        "FROM corpus c "
        "LEFT JOIN corpus_predictions p ON c.id = p.id "
        "WHERE c.subreddit = ? ORDER BY c.score DESC LIMIT 15",
        (subreddit,)
    ))

def load_corpus_date_range():
    row = _cached('corpus_date_range', lambda: _rows(
        "SELECT strftime('%Y', datetime(MIN(created_utc),'unixepoch')) as min_year, "
        "strftime('%Y', datetime(MAX(created_utc),'unixepoch')) as max_year "
        "FROM corpus WHERE created_utc > 0"
    ))
    return row[0] if row else {'min_year': '?', 'max_year': '?'}


# ─── CHARTS: CORPUS ───────────────────────────────────────────────────────────
def make_corpus_sub_chart(data):
    subs       = [d['subreddit'] for d in reversed(data)]
    posts      = [d['posts'] for d in reversed(data)]
    avg_scores = [d['avg_score'] for d in reversed(data)]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=posts, y=subs, orientation='h', name='posts',
        marker=dict(color=C['cyan'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{y}: %{x:,} posts<extra></extra>',
    ))
    fig.add_trace(go.Scatter(
        x=avg_scores, y=subs, mode='markers', name='avg score',
        marker=dict(color=C['orange'], size=7, symbol='diamond'),
        xaxis='x2',
        hovertemplate='%{y}: avg %{x:,}<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        height=max(300, len(data) * 22),
        xaxis=dict(title='posts', tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        xaxis2=dict(title='avg score', overlaying='x', side='top',
                    tickfont=dict(size=9, color=C['orange'], family=FONT),
                    showgrid=False),
        legend=dict(orientation='h', y=1.06, x=1, xanchor='right',
                    font=dict(size=9, color=S[400], family=FONT), bgcolor='rgba(0,0,0,0)'),
        margin=dict(l=10, r=16, t=32, b=0),
        barmode='overlay',
    )
    return fig

def make_corpus_score_chart(data):
    order = ['<100', '100-500', '500-2k', '2k+']
    bucket_map = {d['bucket']: d['n'] for d in data}
    labels = [b for b in order if b in bucket_map]
    values = [bucket_map[b] for b in labels]
    fig = go.Figure(go.Bar(
        x=labels, y=values,
        marker=dict(color=C['green'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{x}: %{y:,}<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=10, color=S[400], family=FONT),
                   gridcolor='rgba(0,0,0,0)', zerolinecolor='rgba(0,0,0,0)'),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig

def make_corpus_temporal_chart(data):
    months = [d['month'] for d in data]
    posts  = [d['posts'] for d in data]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=months, y=posts, fill='tozeroy',
        line=dict(color=C['purple'], width=2),
        fillcolor='rgba(196,181,253,0.1)',
        hovertemplate='%{x}: %{y:,} posts<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER, nticks=12),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig


# ─── PAGE: CORPUS ─────────────────────────────────────────────────────────────
def page_corpus():
    stats_row     = load_stats()
    by_sub        = load_corpus_by_subreddit()
    score_buckets = load_corpus_score_buckets()
    temporal      = load_corpus_temporal()
    date_range    = load_corpus_date_range()
    subs_list     = [d['subreddit'] for d in by_sub]

    corpus_count = stats_row['corpus_count']
    corpus_subs  = stats_row['corpus_subs']

    return html.Div([
        page_header('Corpus', f'reddit corpus — {corpus_count:,} posts across {corpus_subs} subreddits'),

        # Stat cards
        html.Div([
            stat_card(icon_trending(C['cyan'],   16), 'Total posts',    f'{corpus_count:,}',
                      sub='pushshift 2016–2018 + reddit api', color=C['cyan']),
            stat_card(icon_brain(C['purple'],    16), 'Subreddits',     corpus_subs,
                      sub='absurdist / surreal / horror', color=C['purple']),
            stat_card(icon_activity(C['green'],  16), 'Year range',
                      f'{date_range["min_year"]}–{date_range["max_year"]}',
                      sub='post creation dates', color=C['green']),
            stat_card(icon_eye(C['orange'],      16), 'Avg score',
                      f'{int(_val("SELECT ROUND(AVG(score),0) FROM corpus") or 0):,}',
                      sub='upvotes across all subs', color=C['orange']),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)',
                  'gap': '16px', 'marginBottom': '16px'}),

        # Score distribution + temporal
        html.Div([
            card([
                html.P('Score distribution', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P('post count by engagement bucket', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_corpus_score_chart(score_buckets),
                          config={'displayModeBar': False}, style={'height': '200px'}),
            ], style={'padding': '20px'}),

            card([
                html.P('Post volume over time', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P('monthly post count in corpus', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_corpus_temporal_chart(temporal),
                          config={'displayModeBar': False}, style={'height': '200px'}),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px', 'marginBottom': '16px'}),

        # Subreddit breakdown (inline bar list)
        card([
            html.P('Posts per subreddit', style={'fontSize': '13px', 'fontWeight': '600',
                                                  'color': S['white'], 'margin': '0 0 14px 0'}),
            _corpus_sub_list_html(by_sub),
        ], style={'padding': '22px', 'marginBottom': '16px'}),

        # Drill-down: top posts per subreddit
        card([
            html.P('Top posts by subreddit', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 12px 0'}),
            html.Div([
                dcc.Dropdown(
                    id='corpus-sub-dropdown',
                    options=[{'label': s, 'value': s} for s in subs_list],
                    value=subs_list[0] if subs_list else None,
                    clearable=False,
                    searchable=False,
                    className='corpus-dropdown',
                ),
            ], style={'marginBottom': '16px'}),
            html.Div(id='corpus-top-posts'),
        ], style={'padding': '20px'}),
    ])


# ─── PAGE: QUEUE ─────────────────────────────────────────────────────────────
def _render_queue_list():
    items = load_queue()
    pending = [i for i in items if i['status'] == 'pending']
    done    = [i for i in items if i['status'] == 'done']

    def _row(item, removable=False):
        is_pending = item['status'] == 'pending'
        src = item['source']
        label = (src[:72] + '…') if len(src) > 72 else src
        ts = fmt_dt(item['added_at']) if is_pending else fmt_dt(item.get('posted_at') or item['added_at'])
        ts_label = 'added' if is_pending else 'posted'
        type_pill = html.Span(item['source_type'].upper(), style={
            'fontSize': '9px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['cyan'], 'backgroundColor': C['cyan'] + '18',
            'border': f'1px solid {C["cyan"]}33', 'flexShrink': '0',
        })
        status_pill = html.Span(item['status'], style={
            'fontSize': '9px', 'padding': '2px 6px', 'borderRadius': '3px',
            'color': C['green'] if is_pending else S[600],
            'backgroundColor': (C['green'] + '18') if is_pending else BORDER,
            'border': f'1px solid {(C["green"] + "40") if is_pending else BORDER2}',
            'flexShrink': '0',
        })
        remove_btn = html.Button('×', id={'type': 'queue-remove-btn', 'index': item['id']},
            n_clicks=0, style={
                'background': 'none', 'border': f'1px solid {BORDER2}',
                'color': C['red'], 'borderRadius': '4px',
                'cursor': 'pointer', 'fontSize': '14px', 'lineHeight': '1',
                'padding': '2px 7px', 'flexShrink': '0',
            }) if removable else html.Span('✓', style={'fontSize': '12px', 'color': S[600], 'flexShrink': '0'})

        return html.Div([
            html.Div([type_pill, status_pill], style={'display': 'flex', 'gap': '6px', 'alignItems': 'center'}),
            html.P(label, style={
                'fontSize': '11px', 'color': S[300] if is_pending else S[500],
                'margin': '0', 'fontFamily': FONT_MONO, 'wordBreak': 'break-all', 'flex': '1',
            }),
            html.Div([
                html.Span(f'{ts_label}: {ts}', style={'fontSize': '9px', 'color': S[600]}),
                remove_btn,
            ], style={'display': 'flex', 'flexDirection': 'column', 'alignItems': 'flex-end',
                      'gap': '6px', 'flexShrink': '0'}),
        ], style={
            'display': 'flex', 'gap': '12px', 'alignItems': 'center',
            'padding': '12px 16px',
            'borderBottom': f'1px solid {BORDER}',
            'backgroundColor': (C['cyan'] + '06') if is_pending else 'transparent',
        })

    sections = []

    # Pending section
    sections.append(html.Div([
        html.Div([
            html.Span(className='pulse-slow', style={
                'display': 'inline-block', 'width': '7px', 'height': '7px',
                'borderRadius': '50%', 'backgroundColor': C['green'],
            }) if pending else html.Span(),
            html.Span(f'Pending — {len(pending)} item{"s" if len(pending) != 1 else ""}',
                      style={'fontSize': '11px', 'fontWeight': '600', 'color': S[300]}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px',
                  'padding': '10px 16px', 'borderBottom': f'1px solid {BORDER}',
                  'backgroundColor': V[600]}),
        html.Div([_row(i, removable=True) for i in pending]) if pending else html.P(
            'queue is empty — nothing waiting to post',
            style={'fontSize': '11px', 'color': S[600], 'padding': '20px 16px', 'margin': '0'}
        ),
    ], className='card-border', style={
        'borderRadius': '8px', 'overflow': 'hidden',
        'border': f'1px solid {C["green"] + "40" if pending else BORDER}',
        'marginBottom': '16px',
    }))

    # Done section
    if done:
        sections.append(html.Div([
            html.Div(
                html.Span(f'Done — {len(done)} posted',
                          style={'fontSize': '11px', 'fontWeight': '600', 'color': S[500]}),
                style={'padding': '10px 16px', 'borderBottom': f'1px solid {BORDER}',
                       'backgroundColor': V[600]},
            ),
            html.Div([_row(i, removable=False) for i in done]),
        ], className='card-border', style={
            'borderRadius': '8px', 'overflow': 'hidden', 'border': f'1px solid {BORDER}',
        }))

    return html.Div(sections)


def _render_queue_type_buttons(active):
    opts = [('url', 'URL'), ('file', 'File')]
    btns = []
    for val, label in opts:
        is_active = val == active
        btns.append(html.Button(label, id={'type': 'queue-type-btn', 'index': val}, n_clicks=0, style={
            'fontFamily': FONT_MONO, 'fontSize': '10px',
            'padding': '7px 12px', 'borderRadius': '6px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "40" if is_active else BORDER2}',
            'backgroundColor': C['cyan'] + '18' if is_active else 'transparent',
            'color': C['cyan'] if is_active else S[500],
            'transition': 'all 150ms', 'flexShrink': '0',
        }))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px'})


def page_queue():
    items   = load_queue()
    pending = sum(1 for i in items if i['status'] == 'pending')
    done    = sum(1 for i in items if i['status'] == 'done')

    return html.Div([
        page_header('Queue', f'{pending} pending // {done} posted // manual repost queue'),

        # Stats row
        html.Div([
            html.Div([
                html.P(str(pending), style={
                    'fontSize': '28px', 'fontWeight': '700', 'color': C['green'],
                    'margin': '0 0 4px 0', 'lineHeight': '1',
                }),
                html.P('waiting to post', style={'fontSize': '10px', 'color': S[500], 'margin': '0'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {C["green"] + "40" if pending else BORDER}',
                'backgroundColor': V[700],
            }),
            html.Div([
                html.P(str(done), style={
                    'fontSize': '28px', 'fontWeight': '700', 'color': S[500],
                    'margin': '0 0 4px 0', 'lineHeight': '1',
                }),
                html.P('already posted', style={'fontSize': '10px', 'color': S[500], 'margin': '0'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {BORDER}', 'backgroundColor': V[700],
            }),
            html.Div([
                html.P(str(len(items)), style={
                    'fontSize': '28px', 'fontWeight': '700', 'color': S[400],
                    'margin': '0 0 4px 0', 'lineHeight': '1',
                }),
                html.P('total queue entries', style={'fontSize': '10px', 'color': S[500], 'margin': '0'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {BORDER}', 'backgroundColor': V[700],
            }),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(3, 1fr)',
                  'gap': '12px', 'marginBottom': '24px'}),

        # Add to queue form
        html.Div([
            html.P('Add to queue', style={
                'fontSize': '12px', 'fontWeight': '600', 'color': S[300],
                'margin': '0 0 14px 0', 'letterSpacing': '0.02em',
            }),
            # Input row
            html.Div([
                dcc.Input(
                    id='queue-url-input',
                    type='text',
                    placeholder='paste a url or enter a local file path…',
                    debounce=False,
                    style=URL_INPUT_STYLE),
                # URL / File toggle
                dcc.Store(id='queue-type-state', data='url'),
                html.Div(id='queue-type-buttons', children=_render_queue_type_buttons('url')),
                html.Button('+ add', id='queue-add-btn', n_clicks=0, style={
                    'padding': '8px 18px', 'borderRadius': '6px', 'cursor': 'pointer',
                    'backgroundColor': C['cyan'] + '18', 'color': C['cyan'],
                    'border': f'1px solid {C["cyan"]}40',
                    'fontFamily': FONT_MONO, 'fontSize': '11px', 'fontWeight': '600',
                    'transition': 'all 150ms', 'flexShrink': '0', 'whiteSpace': 'nowrap',
                }),
            ], style={'display': 'flex', 'gap': '8px', 'alignItems': 'center'}),
            # Status line
            html.Div(id='queue-status-msg', style={'marginTop': '10px', 'minHeight': '16px'}),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '20px', 'marginBottom': '24px',
            'border': f'1px solid {BORDER}', 'backgroundColor': V[700],
        }),

        # Queue list
        html.Div(id='queue-list', children=_render_queue_list()),
    ])


# ─── PAGE: CONTROL ────────────────────────────────────────────────────────────
def _control_status_row():
    with _bot_lock:
        running  = _bot_state['running']
        last_run = _bot_state['last_run']
        error    = _bot_state['error']

    if running:
        dot_color, label, label_color = C['green'], 'RUNNING', C['green']
    elif error:
        dot_color, label, label_color = C['red'], 'ERROR', C['red']
    else:
        dot_color, label, label_color = S[600], 'IDLE', S[500]

    return html.Div([
        html.Div([
            html.Div(className='pulse-slow' if running else '', style={
                'width': '8px', 'height': '8px', 'borderRadius': '50%',
                'backgroundColor': dot_color, 'flexShrink': '0',
            }),
            html.Span(label, style={
                'fontSize': '11px', 'fontWeight': '700', 'color': label_color,
                'fontFamily': FONT_MONO, 'letterSpacing': '0.08em',
            }),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px'}),
        html.Span(
            f'last run: {last_run}' if last_run else 'never run this session',
            style={'fontSize': '11px', 'color': S[600], 'fontFamily': FONT_MONO},
        ),
    ], style={'display': 'flex', 'alignItems': 'center', 'justifyContent': 'space-between'})


def _control_log_panel():
    with _bot_lock:
        lines = list(_bot_state['log'])
        running = _bot_state['running']

    if not lines and not running:
        content = html.P(
            'no run yet this session.',
            style={'fontSize': '12px', 'color': S[600], 'fontStyle': 'italic', 'margin': '0'},
        )
    else:
        # Newest entries at top so no scrolling needed
        content = html.Div([
            html.P(line, style={
                'fontSize': '11px',
                'color': C['red'] if line.startswith('ERROR') else (C['green'] if line.startswith('---') else S[300]),
                'margin': '0 0 3px 0', 'fontFamily': FONT_MONO, 'lineHeight': '1.6',
            })
            for line in reversed(lines)
        ])

    return html.Div(content, style={
        'backgroundColor': V[900], 'border': f'1px solid {BORDER}',
        'borderRadius': '10px', 'padding': '18px 20px',
        'minHeight': '320px', 'maxHeight': '480px', 'overflowY': 'auto',
    })


def page_control():
    return html.Div([
        page_header('Control Panel', 'trigger bot runs · monitor live output'),

        # Action buttons + status
        card([
            html.Div(id='ctrl-status-row', children=_control_status_row()),
            html.Div(style={'height': '1px', 'backgroundColor': BORDER, 'margin': '18px 0'}),
            html.Div([
                html.Div([
                    html.Button('▶  post now', id='ctrl-run-btn', n_clicks=0, style={
                        'padding': '10px 24px', 'borderRadius': '8px', 'cursor': 'pointer',
                        'backgroundColor': C['cyan'] + '18', 'color': C['cyan'],
                        'border': f'1px solid {C["cyan"]}40',
                        'fontFamily': FONT_MONO, 'fontSize': '12px', 'fontWeight': '600',
                        'transition': 'all 150ms', 'letterSpacing': '0.04em',
                    }),
                    html.P('pick + post next item from queue or reddit',
                           style={'fontSize': '10px', 'color': S[600], 'fontFamily': FONT_MONO,
                                  'margin': '5px 0 0 0'}),
                ]),
                html.Div([
                    html.Button('↩  reply now', id='ctrl-replies-btn', n_clicks=0, style={
                        'padding': '10px 24px', 'borderRadius': '8px', 'cursor': 'pointer',
                        'backgroundColor': 'transparent', 'color': S[400],
                        'border': f'1px solid {BORDER}',
                        'fontFamily': FONT_MONO, 'fontSize': '12px',
                        'transition': 'all 150ms', 'letterSpacing': '0.04em',
                    }),
                    html.P('scan recent posts and generate comment replies',
                           style={'fontSize': '10px', 'color': S[600], 'fontFamily': FONT_MONO,
                                  'margin': '5px 0 0 0'}),
                ]),
                html.Div(id='ctrl-action-msg', style={'marginLeft': '4px'}),
            ], style={'display': 'flex', 'alignItems': 'flex-start', 'gap': '18px'}),
        ], style={'padding': '22px', 'marginBottom': '16px'}),

        # Live log
        card([
            html.Div([
                html.P('Live log', style={'fontSize': '13px', 'fontWeight': '600',
                                          'color': S['white'], 'margin': '0'}),
                html.P('stdout — newest entries at top · auto-refreshes every second',
                       style={'fontSize': '11px', 'color': S[600], 'marginTop': '2px'}),
            ], style={'marginBottom': '14px'}),
            html.Div(id='ctrl-log-panel', children=_control_log_panel()),
        ], style={'padding': '22px'}),

    ])


# ─── APP ──────────────────────────────────────────────────────────────────────
app = dash.Dash(__name__, suppress_callback_exceptions=True)
app.title = 'unit-7 — control panel'

app.layout = html.Div([
    dcc.Store(id='current-page', data='overview'),
    dcc.Store(id='ctrl-run-state', data={'run': 0, 'replies': 0}),
    # Always in DOM so interval fires regardless of active tab
    dcc.Interval(id='ctrl-interval', interval=900, disabled=False),

    html.Div([
        html.Div(id='sidebar-container'),

        html.Div([
            html.Div(id='topbar-container'),
            html.Div([
                html.Div(id='page-content', style={'maxWidth': '1280px', 'margin': '0 auto'}),
            ], style={'flex': '1', 'overflowY': 'auto', 'padding': '24px'}),
        ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'overflow': 'hidden'}),
    ], style={
        'display': 'flex', 'height': '100vh', 'overflow': 'hidden',
        'backgroundColor': V[900],
    }),
], style={'backgroundColor': V[900]})


# ─── CALLBACKS ────────────────────────────────────────────────────────────────
@app.callback(
    Output('current-page', 'data'),
    [Input({'type': 'nav-btn', 'index': key}, 'n_clicks') for key, _, __ in NAV_ITEMS],
    prevent_initial_call=True,
)
def switch_page(*args):
    ctx = callback_context
    if not ctx.triggered:
        return 'overview'
    return ctx.triggered_id['index']


@app.callback(
    [Output('page-content', 'children'),
     Output('sidebar-container', 'children'),
     Output('topbar-container', 'children')],
    Input('current-page', 'data'),
)
def render_view(page):
    stats = load_stats()
    pages = {
        'control':       page_control,
        'overview':      page_overview,
        'posts':         page_posts,
        'observations':  page_observations,
        'entities':      page_entities,
        'personality':   page_personality,
        'user_profiles': page_user_profiles,
        'reply_log':     page_comments,
        'queue':         page_queue,
        'corpus':        page_corpus,
    }
    return (
        pages.get(page, page_overview)(),
        build_sidebar(page, stats),
        build_topbar(stats),
    )


# Corpus callbacks
@app.callback(
    Output('corpus-top-posts', 'children'),
    Input('corpus-sub-dropdown', 'value'),
)
def update_corpus_top_posts(sub):
    if not sub:
        return html.Div('Select a subreddit to see top posts.', style={'color': S[400], 'padding': '16px 0'})
    rows = load_corpus_top_posts(sub)
    if not rows:
        return html.Div('No posts found.', style={'color': S[400], 'padding': '16px 0'})

    has_preds = any(r.get('predicted_pct') is not None for r in rows)

    def pct_badge(pct):
        if pct is None:
            return html.Td('—', style={'padding': '6px 12px', 'color': S[600], 'text-align': 'right'})
        val  = round(pct * 100)
        color = C['green'] if val >= 70 else ('#facc15' if val >= 40 else C['red'])
        return html.Td(
            html.Div([
                html.Div(style={
                    'width': f'{val}%', 'height': '4px',
                    'backgroundColor': color, 'borderRadius': '2px',
                }),
                html.Span(f'top {100 - val}%', style={
                    'fontSize': '10px', 'color': color,
                    'fontFamily': 'monospace', 'marginTop': '2px',
                    'display': 'block',
                }),
            ], style={'width': '80px'}),
            style={'padding': '6px 12px', 'text-align': 'right'},
        )

    header_cells = [
        html.Th('Title',     style={'text-align': 'left',  'padding': '6px 12px', 'color': S[400], 'font-weight': '500', 'border-bottom': f'1px solid {BORDER}'}),
        html.Th('Score',     style={'text-align': 'right', 'padding': '6px 12px', 'color': S[400], 'font-weight': '500', 'border-bottom': f'1px solid {BORDER}'}),
        html.Th('Date',      style={'text-align': 'right', 'padding': '6px 12px', 'color': S[400], 'font-weight': '500', 'border-bottom': f'1px solid {BORDER}'}),
    ]
    if has_preds:
        header_cells.append(
            html.Th('Predicted', style={'text-align': 'right', 'padding': '6px 12px', 'color': S[400], 'font-weight': '500', 'border-bottom': f'1px solid {BORDER}'})
        )

    body_rows = []
    for r in rows:
        cells = [
            html.Td(r['title'], style={'padding': '6px 12px', 'color': S[200], 'max-width': '540px', 'overflow': 'hidden', 'text-overflow': 'ellipsis', 'white-space': 'nowrap'}),
            html.Td(f'{int(r["score"]):,}', style={'padding': '6px 12px', 'color': C['cyan'], 'text-align': 'right', 'fontFamily': 'monospace'}),
            html.Td(r.get('date') or '—', style={'padding': '6px 12px', 'color': S[400], 'text-align': 'right'}),
        ]
        if has_preds:
            cells.append(pct_badge(r.get('predicted_pct')))
        body_rows.append(html.Tr(cells, style={'border-bottom': f'1px solid {BORDER}'}))

    return html.Table(
        [html.Thead(html.Tr(header_cells)), html.Tbody(body_rows)],
        style={'width': '100%', 'border-collapse': 'collapse', 'font-size': '13px'},
    )


# Posts callbacks
@app.callback(
    [Output('posts-buttons-row', 'children'), Output('posts-filter-state', 'data')],
    Input({'type': 'post-filter-btn', 'index': dash.ALL}, 'n_clicks'),
    State('posts-filter-state', 'data'),
    prevent_initial_call=True,
)
def update_post_filter(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_post_filter_buttons(current), current
    new_filter = ctx.triggered_id['index']
    return _render_post_filter_buttons(new_filter), new_filter

@app.callback(
    Output('posts-grid', 'children'),
    [Input('posts-filter-state', 'data'), Input('posts-search', 'value'),
     Input('posts-expanded', 'data')],
)
def update_posts_grid(filter_type, search, expanded_id):
    return _render_posts_grid(filter_type or 'ALL', search or '', expanded_id)

@app.callback(
    Output('posts-expanded', 'data'),
    Input({'type': 'post-expand-btn', 'index': dash.ALL}, 'n_clicks'),
    State('posts-expanded', 'data'),
    prevent_initial_call=True,
)
def toggle_post_expand(_, current_expanded):
    ctx = callback_context
    if not ctx.triggered:
        return current_expanded
    clicked_id = ctx.triggered_id['index']
    return None if str(clicked_id) == str(current_expanded) else clicked_id


# Entities callbacks
@app.callback(
    [Output('entities-type-buttons', 'children'), Output('entities-filter-state', 'data')],
    Input({'type': 'entity-type-btn', 'index': dash.ALL}, 'n_clicks'),
    State('entities-filter-state', 'data'),
    prevent_initial_call=True,
)
def update_entity_filter(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_entity_type_buttons(current), current
    new_filter = ctx.triggered_id['index']
    return _render_entity_type_buttons(new_filter), new_filter

@app.callback(
    [Output('entities-sort-buttons', 'children'), Output('entities-sort-state', 'data')],
    Input({'type': 'entity-sort-btn', 'index': dash.ALL}, 'n_clicks'),
    State('entities-sort-state', 'data'),
    prevent_initial_call=True,
)
def update_entity_sort(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_entity_sort_buttons(current['by'], current['desc']), current
    clicked = ctx.triggered_id['index']
    new_state = {'by': clicked, 'desc': not current['desc'] if clicked == current['by'] else True}
    return _render_entity_sort_buttons(new_state['by'], new_state['desc']), new_state

@app.callback(
    Output('entities-list', 'children'),
    [Input('entities-filter-state', 'data'), Input('entities-sort-state', 'data'),
     Input('entities-search', 'value')],
)
def update_entities(filter_type, sort_state, search):
    s = sort_state or {'by': 'encounter_count', 'desc': True}
    return _render_entities(filter_type or 'ALL', s['by'], s['desc'], search or '')


# User profiles callbacks
@app.callback(
    Output('selected-profile', 'data'),
    Input({'type': 'profile-card', 'index': dash.ALL}, 'n_clicks'),
    State('selected-profile', 'data'),
    prevent_initial_call=True,
)
def select_profile(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return current
    clicked = ctx.triggered_id['index']
    return None if clicked == current else clicked

@app.callback(
    [Output('profile-list', 'children'), Output('profile-detail', 'children')],
    [Input('profiles-search', 'value'), Input('selected-profile', 'data')],
)
def update_profiles(search, selected):
    ctx = callback_context
    # Skip list re-render only when a profile is explicitly selected (not on initial mount)
    if ctx.triggered and ctx.triggered_id == 'selected-profile' and selected is not None:
        return dash.no_update, _render_profile_detail(selected)
    return _render_profile_list(search or '', selected), _render_profile_detail(selected)


# Comments callback
@app.callback(
    Output('comments-list', 'children'),
    Input('comments-search', 'value'),
)
def update_comments(search):
    return _render_comments(search or '')


# Queue callbacks
@app.callback(
    [Output('queue-type-buttons', 'children'), Output('queue-type-state', 'data')],
    Input({'type': 'queue-type-btn', 'index': dash.ALL}, 'n_clicks'),
    State('queue-type-state', 'data'),
    prevent_initial_call=True,
)
def update_queue_type(_, current):
    ctx = callback_context
    if not ctx.triggered:
        return _render_queue_type_buttons(current), current
    new_type = ctx.triggered_id['index']
    return _render_queue_type_buttons(new_type), new_type


@app.callback(
    [Output('queue-list', 'children'), Output('queue-status-msg', 'children')],
    [Input('queue-add-btn', 'n_clicks'),
     Input({'type': 'queue-remove-btn', 'index': dash.ALL}, 'n_clicks')],
    [State('queue-url-input', 'value'), State('queue-type-state', 'data')],
    prevent_initial_call=True,
)
def update_queue(add_clicks, remove_clicks, url, source_type):
    ctx = callback_context
    if not ctx.triggered:
        return _render_queue_list(), html.Span()

    tid = ctx.triggered_id
    status_el = html.Span()

    if tid == 'queue-add-btn':
        src = (url or '').strip()
        if not src:
            status_el = html.Span('enter a url or file path first',
                                  style={'fontSize': '11px', 'color': C['red'],
                                         'fontFamily': FONT_MONO})
        else:
            ok, err = queue_add_db(src, source_type or 'url')
            if ok:
                status_el = html.Span(
                    f'> queued: {src[:64]}{"…" if len(src) > 64 else ""}',
                    style={'fontSize': '11px', 'color': C['green'], 'fontFamily': FONT_MONO})
            else:
                status_el = html.Span(f'> error: {err}',
                                      style={'fontSize': '11px', 'color': C['red'],
                                             'fontFamily': FONT_MONO})

    elif isinstance(tid, dict) and tid.get('type') == 'queue-remove-btn':
        queue_remove_db(tid['index'])
        status_el = html.Span('> item removed',
                              style={'fontSize': '11px', 'color': C['orange'],
                                     'fontFamily': FONT_MONO})

    return _render_queue_list(), status_el


# Control callbacks
@app.callback(
    [Output('ctrl-run-state', 'data'), Output('ctrl-action-msg', 'children')],
    [Input('ctrl-run-btn', 'n_clicks'), Input('ctrl-replies-btn', 'n_clicks')],
    State('ctrl-run-state', 'data'),
    prevent_initial_call=True,
)
def ctrl_trigger(run_clicks, replies_clicks, state):
    ctx = callback_context
    if not ctx.triggered:
        return state, html.Span()
    tid = ctx.triggered_id

    with _bot_lock:
        already_running = _bot_state['running']

    if already_running:
        return state, html.Span('already running', style={
            'fontSize': '11px', 'color': C['orange'], 'fontFamily': FONT_MONO,
        })

    replies_only = (tid == 'ctrl-replies-btn')
    _start_bot(replies_only=replies_only)
    new_state = dict(state)
    new_state['replies' if replies_only else 'run'] += 1
    label = 'reply run started' if replies_only else 'full run started'
    return new_state, html.Span(f'> {label}', style={
        'fontSize': '11px', 'color': C['green'], 'fontFamily': FONT_MONO,
    })


@app.callback(
    [Output('ctrl-log-panel', 'children'), Output('ctrl-status-row', 'children')],
    Input('ctrl-interval', 'n_intervals'),
)
def ctrl_refresh_log(_):
    return _control_log_panel(), _control_status_row()


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False, port=8050)
