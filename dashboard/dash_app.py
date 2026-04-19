import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import dash
from dash import dcc, html, Input, Output, State, callback_context

from page_overview import page_overview
from page_posts import page_posts, _render_post_filter_buttons, _render_posts_grid
from page_observations import page_observations
from page_entities import page_entities, _render_entity_type_buttons, _render_entity_sort_buttons, _render_entities
from page_personality import page_personality
from page_profiles import page_user_profiles, _render_profile_list, _render_profile_detail
from page_comments import page_comments, _render_comments
from page_corpus import page_corpus, load_corpus_top_posts
from page_queue import page_queue, _render_queue_list, _render_queue_type_buttons
from page_control import page_control, _control_status_row, _control_log_panel

from data import load_stats, queue_add_db, queue_remove_db, _bot_state, _bot_lock, _start_bot
from theme import C, S, V, FONT_MONO, BORDER, NAV_ITEMS
from components import build_sidebar, build_topbar


app = dash.Dash(__name__, suppress_callback_exceptions=True)
app.title = 'unit-7 — control panel'

app.layout = html.Div([
    dcc.Store(id='current-page', data='overview'),
    dcc.Store(id='ctrl-run-state', data={'run': 0, 'replies': 0, 'last_run_clicks': 0, 'last_replies_clicks': 0}),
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
                    'height': '3px', 'backgroundColor': BORDER, 'borderRadius': '2px',
                    'marginBottom': '4px',
                }, children=html.Div(style={
                    'width': f'{val}%', 'height': '100%',
                    'backgroundColor': color, 'borderRadius': '2px',
                })),
                html.Span(f'top {100 - val}%', style={
                    'fontSize': '10px', 'color': color,
                    'fontFamily': FONT_MONO,
                }),
            ], style={'width': '72px', 'marginLeft': 'auto'}),
            style={'padding': '6px 12px'},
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
    run_clicks = run_clicks or 0
    replies_clicks = replies_clicks or 0
    last_run = state.get('last_run_clicks', 0)
    last_replies = state.get('last_replies_clicks', 0)

    # Update stored click counts regardless — this resets baseline after re-render
    new_state = {**state, 'last_run_clicks': run_clicks, 'last_replies_clicks': replies_clicks}

    # Only act if a button was genuinely clicked (n_clicks increased)
    run_clicked = run_clicks > last_run
    replies_clicked = replies_clicks > last_replies
    if not run_clicked and not replies_clicked:
        return new_state, dash.no_update

    with _bot_lock:
        already_running = _bot_state['running']

    if already_running:
        return new_state, html.Span('already running', style={
            'fontSize': '11px', 'color': C['orange'], 'fontFamily': FONT_MONO,
        })

    replies_only = replies_clicked and not run_clicked
    _start_bot(replies_only=replies_only)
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
