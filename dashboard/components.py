import base64
import os
from dash import html
import plotly.graph_objects as go
from theme import C, S, V, FONT, FONT_MONO, BORDER, BORDER2, CHART_LAYOUT, NAV_ITEMS, fmt_date
from data import load_personality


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
