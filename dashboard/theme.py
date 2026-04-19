import base64
from datetime import datetime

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
