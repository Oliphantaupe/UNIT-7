from dash import html, dcc
from theme import C, S, V, FONT, FONT_MONO, BORDER, TYPE_COLORS, SEARCH_STYLE, ICON_WRAPPER
from data import load_posts, content_strength
from components import page_header, card, type_badge, _strength_badge, filter_button, icon_search
from theme import fmt_dt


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
