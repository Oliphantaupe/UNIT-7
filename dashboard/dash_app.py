import base64
import os
import sqlite3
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


def load_posts(limit=None):
    sql = ("SELECT id, type, caption, subreddit, reddit_score, media_id, timestamp "
           "FROM posts ORDER BY timestamp DESC")
    if limit:
        sql += f" LIMIT {limit}"
    return _rows(sql)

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
        'cursed_image': '#4ecdc4',
        'thought_card':  '#86efac',
        'system_log':    '#c4b5fd',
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
    }


# ─── EXACT COLORS (from tailwind.config.js) ───────────────────────────────────
V = {
    900: '#111111',   # page bg
    800: '#1a1a1a',   # sidebar / topbar
    700: '#1c1c1c',   # cards
    600: '#242424',   # elevated / hover
    500: '#2e2e2e',   # separator
}
C = {
    'cyan':   '#4ecdc4',
    'green':  '#86efac',
    'purple': '#c4b5fd',
    'orange': '#fb923c',
    'red':    '#f87171',
}
S = {
    'white':  '#f5f5f5',
    200:      '#e5e5e5',
    300:      '#d4d4d4',
    400:      '#a3a3a3',
    500:      '#737373',
    600:      '#525252',
    700:      '#3f3f3f',
}
BORDER  = '#2a2a2a'
BORDER2 = '#3a3a3a'
FONT    = "'Inter', system-ui, -apple-system, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Fira Code', ui-monospace, monospace"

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
    ('overview',      'OVERVIEW',      'dashboard'),
    ('posts',         'POSTS',         'file-text'),
    ('observations',  'OBSERVATIONS',  'eye'),
    ('entities',      'ENTITY BRAIN',  'brain'),
    ('personality',   'PERSONALITY',   'cpu'),
    ('user_profiles', 'USER PROFILES', 'user'),
    ('reply_log',     'REPLIES',       'message-square'),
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

ICON_MAP = {
    'dashboard':     icon_dashboard,
    'file-text':     icon_file_text,
    'eye':           icon_eye,
    'brain':         icon_brain,
    'cpu':           icon_cpu,
    'user':          icon_user,
    'message-square':icon_message,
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

    return html.Aside([
        html.Div([
            html.Div([
                html.Div(icon_zap(C['cyan'], size=14), className='glow-cyan', style={
                    'width': '28px', 'height': '28px', 'borderRadius': '4px',
                    'border': f'1px solid rgba(0,212,255,0.4)',
                    'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                }),
                html.Div([
                    html.P('UNIT-7', style={
                        'fontSize': '14px', 'fontWeight': '600', 'color': S['white'],
                        'letterSpacing': '0.1em', 'lineHeight': '1', 'margin': '0',
                    }),
                    html.P('CONTROL PANEL', style={
                        'fontSize': '9px', 'color': S[500], 'letterSpacing': '0.2em',
                        'marginTop': '2px', 'margin': '2px 0 0 0',
                    }),
                ]),
            ], style={'display': 'flex', 'alignItems': 'center', 'gap': '10px'}),
        ], style={
            'height': '48px', 'display': 'flex', 'alignItems': 'center',
            'padding': '0 20px', 'borderBottom': f'1px solid {BORDER}',
            'flexShrink': '0',
        }),

        html.Nav(nav_items, style={
            'flex': '1', 'padding': '16px 12px', 'overflowY': 'auto',
        }),

        html.Div([
            html.P([
                f'v{pers_version} // personality', html.Br(),
                html.Span(f'last evolved {evolved_label}', style={'color': S[500]}),
            ], style={'fontSize': '10px', 'color': S[600], 'lineHeight': '1.6'}),
        ], style={
            'padding': '16px', 'borderTop': f'1px solid {BORDER}',
        }),
    ], style={
        'width': '240px', 'flexShrink': '0',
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
            html.Span('SYSTEM STATUS', style={'fontSize': '12px', 'color': S[500]}),
            html.Span([
                html.Span(className='pulse-slow', style={
                    'display': 'inline-block', 'width': '8px', 'height': '8px',
                    'borderRadius': '50%', 'backgroundColor': C['green'],
                    'marginRight': '6px',
                }),
                html.Span('OPERATIONAL', className='glow-text-green',
                          style={'fontSize': '12px', 'color': C['green']}),
            ], style={'display': 'inline-flex', 'alignItems': 'center'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '12px'}),

        html.Div([
            html.Span(['UPTIME: ', html.Span(uptime, style={'color': S[300]})],
                      style={'fontSize': '12px', 'color': S[500]}),
            html.Span(['POSTS: ', html.Span(str(post_count), style={'color': S[300]})],
                      style={'fontSize': '12px', 'color': S[500]}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '24px'}),
    ], style={
        'height': '48px', 'display': 'flex', 'alignItems': 'center',
        'justifyContent': 'space-between', 'padding': '0 24px',
        'borderBottom': f'1px solid {BORDER}',
        'backgroundColor': V[800], 'flexShrink': '0',
    })


# ─── SHARED UI HELPERS ────────────────────────────────────────────────────────
def page_header(title, subtitle, blink=False):
    return html.Div([
        html.H1(title, className='cursor-blink' if blink else '', style={
            'fontSize': '18px', 'fontWeight': '700', 'color': S['white'],
            'letterSpacing': '0.05em', 'margin': '0',
        }),
        html.P(subtitle, style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
    ], style={'marginBottom': '24px'})

def card(children, style=None, border_color=None, hover=True, extra_class=''):
    cls = 'card-border' + (' ' + extra_class if extra_class else '')
    base = {'borderRadius': '8px', 'padding': '20px'}
    if border_color:
        base['border'] = f'1px solid {border_color}'
        base['background'] = f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'
    if style:
        base.update(style)
    return html.Div(children, className=cls, style=base)

def type_badge(post_type):
    cls_map = {'cursed_image': 'badge-cursed', 'thought_card': 'badge-thought', 'system_log': 'badge-syslog'}
    label_map = {'cursed_image': 'IMG', 'thought_card': 'THT', 'system_log': 'SYS'}
    return html.Span(label_map.get(post_type, '???'), className=cls_map.get(post_type, 'badge-syslog'))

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
            'fontSize': '24px', 'fontWeight': '700', 'color': color,
            'margin': '0 0 4px 0', 'lineHeight': '1',
        }),
        html.P(label, style={'fontSize': '10px', 'color': S[500], 'margin': '0'}),
        html.P(sub, style={'fontSize': '9px', 'color': S[700], 'marginTop': '2px'}) if sub else html.Span(),
    ], className='card-border', style={
        'borderRadius': '8px', 'padding': '16px',
        'border': f'1px solid {color}33',
        'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
    })

def filter_button(label, key, active_key, color=C['cyan']):
    is_active = key == active_key
    return html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
        'fontFamily': FONT, 'fontSize': '10px', 'letterSpacing': '0.08em',
        'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
        'border': f'1px solid {color + "4d" if is_active else BORDER}',
        'backgroundColor': color + '1a' if is_active else 'transparent',
        'color': color if is_active else S[400],
        'transition': 'all 150ms',
    })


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
def page_overview():
    posts            = load_posts()
    observations     = load_observations()
    entities         = load_entities()
    user_profiles    = load_user_profiles()
    activity_data    = load_activity_data()
    type_distribution = load_type_distribution()
    top_subreddits   = load_top_subreddits()
    stats            = load_stats()

    return html.Div([
        page_header('SYSTEM OVERVIEW', 'real-time monitoring // unit-7 autonomous posting system', blink=True),

        html.Div([
            stat_card(icon_file_text(C['cyan'],   16), 'TOTAL POSTS',      stats['post_count'],
                      sub=f'uptime {stats["uptime"]}', color=C['cyan']),
            stat_card(icon_eye(C['green'],        16), 'OBSERVATIONS',     stats['obs_count'],
                      sub='last 12 injected into prompts', color=C['green']),
            stat_card(icon_brain(C['purple'],     16), 'ENTITIES KNOWN',   stats['entity_count'],
                      sub='seeded + discovered in the wild', color=C['purple']),
            stat_card(icon_user(C['orange'],      16), 'USER PROFILES',    stats['profile_count'],
                      sub='active commenters tracked', color=C['orange']),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)', 'gap': '16px', 'marginBottom': '16px'}),

        html.Div([
            stat_card(icon_message(C['cyan'],     16), 'REPLIES SENT',     stats['reply_count'],
                      sub='unique comments replied', color=C['cyan']),
            stat_card(icon_trending(C['green'],   16), 'AVG REDDIT SCORE',
                      f'{stats["avg_score"]:,}' if stats['avg_score'] else '—',
                      sub=f'top pick: {stats["max_score"]:,} pts' if stats['max_score'] else 'no data',
                      color=C['green']),
            stat_card(icon_cpu(C['purple'],       16), 'PERSONALITY VER.', f'v{stats["pers_version"]}',
                      sub='evolves every 14 posts', color=C['purple']),
            stat_card(icon_activity(C['orange'],  16), 'CORPUS SIZE',      '21,544',
                      sub='posts across 28 subreddits', color=C['orange']),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)', 'gap': '16px', 'marginBottom': '16px'}),

        html.Div([
            card([
                html.Div([
                    html.Div([
                        html.P('POST ACTIVITY', style={'fontSize': '12px', 'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                        html.P(f'last {len(activity_data)} days', style={'fontSize': '10px', 'color': S[500], 'marginTop': '2px'}),
                    ]),
                    html.Div([
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['cyan'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'posts'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center', 'marginRight': '16px'}),
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['green'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'observations'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center', 'marginRight': '16px'}),
                        html.Span([html.Span(style={'display': 'inline-block', 'width': '8px', 'height': '2px', 'backgroundColor': C['purple'], 'marginRight': '6px', 'verticalAlign': 'middle'}), 'entities'],
                                  style={'fontSize': '10px', 'color': S[400], 'display': 'inline-flex', 'alignItems': 'center'}),
                    ]),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'alignItems': 'flex-start', 'marginBottom': '16px'}),
                dcc.Graph(figure=make_activity_chart(activity_data), config={'displayModeBar': False},
                          style={'height': '200px'}),
            ], style={'gridColumn': 'span 2', 'padding': '20px'}),

            card([
                html.P('CONTENT TYPES', style={'fontSize': '12px', 'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0 0 2px 0'}),
                html.P('distribution by post type', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_pie_chart(type_distribution), config={'displayModeBar': False},
                          style={'height': '140px'}),
                html.Div([
                    html.Div([
                        html.Span(style={
                            'display': 'inline-block', 'width': '8px', 'height': '8px',
                            'borderRadius': '2px', 'backgroundColor': t['color'],
                            'marginRight': '8px', 'flexShrink': '0',
                        }),
                        html.Span(t['name'], style={'fontSize': '10px', 'color': S[400], 'marginRight': '6px'}),
                        html.Span(f"{t['value']}%", style={'fontSize': '10px', 'color': t['color']}),
                    ], style={'display': 'flex', 'alignItems': 'center', 'marginBottom': '8px'})
                    for t in type_distribution
                ], style={'marginTop': '12px'}),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '2fr 1fr', 'gap': '16px', 'marginBottom': '16px'}),

        html.Div([
            card([
                html.P('TOP SUBREDDITS', style={'fontSize': '12px', 'color': S['white'],
                       'letterSpacing': '0.05em', 'marginBottom': '16px'}),
                dcc.Graph(figure=make_subreddits_chart(top_subreddits), config={'displayModeBar': False},
                          style={'height': '200px'}),
            ], style={'padding': '20px'}),

            card([
                html.P('RECENT POSTS', style={'fontSize': '12px', 'color': S['white'],
                       'letterSpacing': '0.05em', 'marginBottom': '16px'}),
                html.Div([
                    html.Div([
                        type_badge(p['type']),
                        html.Div([
                            html.P(p['caption'], style={
                                'fontSize': '11px', 'color': S[300], 'lineHeight': '1.5',
                                'margin': '0 0 4px 0',
                                'display': '-webkit-box', 'WebkitLineClamp': '2',
                                'WebkitBoxOrient': 'vertical', 'overflow': 'hidden',
                            }),
                            html.P(
                                (f'r/{p["subreddit"]} • ' if p.get('subreddit') else '') + fmt_dt(p['timestamp']),
                                style={'fontSize': '9px', 'color': S[600], 'margin': '0'}
                            ),
                        ], style={'flex': '1', 'minWidth': '0', 'marginLeft': '12px'}),
                    ], style={'display': 'flex', 'alignItems': 'flex-start', 'marginBottom': '12px'})
                    for p in posts[:4]
                ]) if posts else html.P('no posts yet', style={'fontSize': '11px', 'color': S[600]}),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}),
    ], style={'spaceY': '24px'})


# ─── PAGE: POSTS ──────────────────────────────────────────────────────────────
def page_posts():
    posts = load_posts()
    return html.Div([
        page_header('POSTS', f'{len(posts)} total posts // instagram feed log'),

        html.Div([
            html.Div(id='posts-buttons-row', children=_render_post_filter_buttons('ALL')),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='posts-search', type='text',
                          placeholder='search captions, subreddits...',
                          debounce=True,
                          style={'width': '100%', 'padding': '6px 12px 6px 32px',
                                 'backgroundColor': V[700], 'color': S[300],
                                 'border': f'1px solid {BORDER}', 'borderRadius': '6px',
                                 'fontFamily': FONT, 'fontSize': '11px', 'outline': 'none'}),
            ], style={'position': 'relative', 'flex': '1', 'maxWidth': '320px', 'marginLeft': 'auto'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '12px',
                  'flexWrap': 'wrap', 'marginBottom': '24px'}),

        dcc.Store(id='posts-filter-state', data='ALL'),
        html.Div(id='posts-grid'),
    ])

def _render_post_filter_buttons(active):
    items = [('ALL', 'ALL'), ('cursed_image', 'CURSED IMAGE'), ('thought_card', 'THOUGHT CARD'), ('system_log', 'SYSTEM LOG')]
    return html.Div([
        html.Button(label, id={'type': 'post-filter-btn', 'index': key}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px', 'letterSpacing': '0.08em',
            'padding': '6px 12px', 'borderRadius': '4px', 'cursor': 'pointer',
            'border': f'1px solid {C["cyan"] + "4d" if key == active else BORDER}',
            'backgroundColor': C['cyan'] + '1a' if key == active else 'transparent',
            'color': C['cyan'] if key == active else S[400],
            'transition': 'all 150ms',
        }) for key, label in items
    ], style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_posts_grid(filter_type, search):
    posts = load_posts()
    filtered = [
        p for p in posts
        if (filter_type == 'ALL' or p['type'] == filter_type)
        and (not search or search.lower() in (p['caption'] or '').lower()
             or (p.get('subreddit') and search.lower() in p['subreddit'].lower()))
    ]
    if not filtered:
        return html.Div([
            html.P('no posts match this filter', style={'fontSize': '14px', 'color': S[500]}),
            html.P('unit-7 has not posted this type. or it is hidden. one of these.',
                   style={'fontSize': '12px', 'color': S[700], 'marginTop': '4px'}),
        ], style={'textAlign': 'center', 'padding': '64px 0'})

    type_icons = {'cursed_image': icon_file_text, 'thought_card': icon_activity, 'system_log': icon_cpu}
    return html.Div([
        html.Div([
            html.Div([type_badge(p['type'])], style={'marginBottom': '12px'}),
            html.P(p['caption'], style={
                'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                'marginBottom': '12px', 'minHeight': '56px',
            }),
            html.Div([
                html.Div([
                    type_icons.get(p['type'], icon_file_text)(S[600], size=24),
                    html.P('1080 × 1920', style={'fontSize': '9px', 'color': S[700], 'marginTop': '8px'}),
                ], style={'textAlign': 'center'}),
            ], style={
                'width': '100%', 'aspectRatio': '1', 'borderRadius': '6px',
                'backgroundColor': V[700] + '80', 'border': f'1px solid {BORDER}',
                'display': 'flex', 'alignItems': 'center', 'justifyContent': 'center',
                'marginBottom': '12px',
            }),
            html.Div([
                html.Div([
                    html.Span(f'r/{p["subreddit"]}', style={'fontSize': '10px', 'color': S[500]}),
                    html.Span(f'{p["reddit_score"]:,} pts', style={'fontSize': '10px', 'color': C['green']}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '4px'}) if p.get('subreddit') else html.Span(),
                html.Div([
                    html.Span(p['id'], style={'fontSize': '10px', 'color': S[700]}),
                    html.Span(fmt_dt(p['timestamp']), style={'fontSize': '10px', 'color': S[500]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '4px'}),
                html.Div([
                    html.Span('media_id', style={'fontSize': '9px', 'color': S[700]}),
                    html.Span(str(p['media_id'])[:12] + '...', style={'fontSize': '9px', 'color': S[600]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between'}) if p.get('media_id') else html.Span(),
            ]),
        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        })
        for p in filtered
    ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(auto-fill, minmax(280px, 1fr))', 'gap': '16px'})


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
                        html.Span('ACTIVE', className='badge-cursed', style={'marginRight': '8px'}) if is_active else html.Span(),
                        html.Span(f'OBS #{str(obs["id"]).zfill(3)}', style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                    html.Span(fmt_dt(obs['timestamp']), style={'fontSize': '10px', 'color': S[700]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '8px'}),

                html.P(f'"{obs["text"]}"', style={
                    'fontSize': '14px', 'color': S[200], 'lineHeight': '1.6',
                    'marginBottom': '12px' if post else '0',
                }),

                html.Div([
                    html.P('SOURCE POST', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '4px'}),
                    html.Div([
                        type_badge(post['type']),
                        html.Span(obs.get('post_title') or post['id'],
                                  style={'fontSize': '10px', 'color': S[500], 'marginLeft': '8px'}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}'}) if post else html.Span(),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {C["cyan"] + "26" if is_active else BORDER}',
                'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
            }),
        ], style={'position': 'relative', 'marginBottom': '16px'}))

    return html.Div([
        page_header('OBSERVATIONS', f'{len(observations)} logged // last 12 injected into every caption prompt'),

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
        page_header('ENTITY BRAIN', f'{len(entities)} entities known // accumulated understanding over {total_encounters} encounters'),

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
                'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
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
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='entities-search', type='text', placeholder='search entities...',
                          debounce=True, style={'width': '176px', 'padding': '4px 10px 4px 30px',
                                                'backgroundColor': V[700], 'color': S[300],
                                                'border': f'1px solid {BORDER}', 'borderRadius': '6px',
                                                'fontFamily': FONT, 'fontSize': '11px', 'outline': 'none'}),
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
                html.P('UNIT-7 UNDERSTANDING:', style={
                    'fontSize': '9px', 'color': S[500], 'margin': '0 0 4px 0', 'letterSpacing': '0.05em',
                }),
                html.P(f'"{e["unit7_understanding"]}"', style={
                    'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                    'fontStyle': 'italic', 'margin': '0',
                }),
            ], style={'marginTop': '12px', 'paddingTop': '12px', 'borderTop': f'1px solid {BORDER}'}),

        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px',
            'border': f'1px solid {col}33',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }))
    return html.Div(items)


# ─── PAGE: PERSONALITY ────────────────────────────────────────────────────────
def page_personality():
    all_pers = load_personality()
    if not all_pers:
        return html.Div([
            page_header('PERSONALITY ENGINE', 'no personality data yet'),
            html.P('unit-7 has not evolved yet. run the bot first.',
                   style={'fontSize': '12px', 'color': S[500]}),
        ])

    current  = all_pers[-1]
    previous = list(reversed(all_pers[:-1]))

    post_count = _val("SELECT COUNT(*) FROM posts")
    next_evo   = ((post_count // 14) + 1) * 14
    evo_pct    = ((post_count % 14) / 14) * 100

    return html.Div([
        page_header('PERSONALITY ENGINE', f'evolves every 14 posts // current version: v{current["version"]}'),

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
                            html.P('ACTIVE PERSONALITY STATE', style={
                                'fontSize': '12px', 'fontWeight': '600', 'color': C['cyan'],
                                'letterSpacing': '0.05em', 'margin': '0',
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
                            'ACTIVE',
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
                        html.P('version', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P(str(current['post_count']), style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['green'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('posts at evolution', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                    html.Div([
                        html.P('14', style={
                            'fontSize': '20px', 'fontWeight': '700', 'color': C['purple'],
                            'textAlign': 'center', 'margin': '0',
                        }),
                        html.P('posts per cycle', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
                    ], style={'backgroundColor': V[900] + 'cc', 'border': f'1px solid {BORDER}',
                              'borderRadius': '6px', 'padding': '12px'}),
                ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(3, 1fr)', 'gap': '12px'}),
            ]),
        ], className='card-border glow-cyan', style={
            'borderRadius': '8px', 'padding': '24px', 'marginBottom': '16px',
            'border': f'1px solid {C["cyan"]}4d', 'position': 'relative', 'overflow': 'hidden',
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }),

        html.Div([
            html.Div([
                html.Div([
                    icon_trending(C['purple'], 14),
                    html.Div([
                        html.P('next evolution', style={'fontSize': '12px', 'color': S[300], 'margin': '0'}),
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
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
        }),

        html.P('EVOLUTION HISTORY', style={'fontSize': '12px', 'color': S['white'],
               'letterSpacing': '0.05em', 'marginBottom': '16px'}),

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
                    'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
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
                html.H1('USER PROFILES', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                html.P(f'{len(profiles)} tracked commenters // {len(replies)} total replies sent',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='profiles-search', type='text', placeholder='search users...',
                          debounce=True, style={'width': '176px', 'padding': '6px 10px 6px 30px',
                                                'backgroundColor': V[700], 'color': S[300],
                                                'border': f'1px solid {BORDER}', 'borderRadius': '6px',
                                                'fontFamily': FONT, 'fontSize': '11px', 'outline': 'none'}),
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
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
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
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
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
            html.P('INTERACTION HISTORY', style={
                'fontSize': '10px', 'color': S[500], 'letterSpacing': '0.05em', 'marginBottom': '12px',
            }),
            html.Div([
                html.Div([
                    html.Div([
                        html.Span('USER', style={'fontSize': '9px', 'color': S[600],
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
        'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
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
                html.H1('REPLY LOG', style={'fontSize': '18px', 'fontWeight': '700',
                         'color': S['white'], 'letterSpacing': '0.05em', 'margin': '0'}),
                html.P(f'{len(replied_comments)} replied comments // {n_users} unique users',
                       style={'fontSize': '12px', 'color': S[500], 'marginTop': '4px'}),
            ]),
            html.Div([
                html.Div(icon_search(S[500]), style={
                    'position': 'absolute', 'left': '10px', 'top': '50%',
                    'transform': 'translateY(-50%)',
                }),
                dcc.Input(id='comments-search', type='text', placeholder='search comments...',
                          debounce=True, style={'width': '200px', 'padding': '6px 10px 6px 30px',
                                                'backgroundColor': V[700], 'color': S[300],
                                                'border': f'1px solid {BORDER}', 'borderRadius': '6px',
                                                'fontFamily': FONT, 'fontSize': '11px', 'outline': 'none'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'justifyContent': 'space-between',
                  'alignItems': 'flex-start', 'marginBottom': '24px'}),

        html.Div([
            html.Div([
                html.P(str(len(replied_comments)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['cyan'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('total replies', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P(str(n_users), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['green'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('unique users', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P(f'{len(replied_comments)/n_users:.1f}' if n_users else '—', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['purple'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('avg per user', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
            html.Div([
                html.P('100%', style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': C['orange'],
                    'textAlign': 'center', 'margin': '0',
                }),
                html.P('deduplication', style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={'borderRadius': '8px', 'padding': '12px',
               'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)'}),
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
                        html.Span('USER', style={'fontSize': '9px', 'color': S[500], 'width': '40px'}),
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
            'background': f'linear-gradient(135deg, {V[700]} 0%, {V[800]} 100%)',
            'transition': 'border-color 150ms',
        }))
    return html.Div(items)


# ─── APP ──────────────────────────────────────────────────────────────────────
app = dash.Dash(__name__, suppress_callback_exceptions=True)
app.title = 'UNIT-7 // CONTROL PANEL'

app.layout = html.Div([
    dcc.Store(id='current-page', data='overview'),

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
        'overview':      page_overview,
        'posts':         page_posts,
        'observations':  page_observations,
        'entities':      page_entities,
        'personality':   page_personality,
        'user_profiles': page_user_profiles,
        'reply_log':     page_comments,
    }
    return (
        pages.get(page, page_overview)(),
        build_sidebar(page, stats),
        build_topbar(stats),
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
    [Input('posts-filter-state', 'data'), Input('posts-search', 'value')],
)
def update_posts_grid(filter_type, search):
    return _render_posts_grid(filter_type or 'ALL', search or '')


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
    return _render_profile_list(search or '', selected), _render_profile_detail(selected)


# Comments callback
@app.callback(
    Output('comments-list', 'children'),
    Input('comments-search', 'value'),
)
def update_comments(search):
    return _render_comments(search or '')


if __name__ == '__main__':
    app.run(debug=True, port=8050)
