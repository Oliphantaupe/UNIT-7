from dash import html, dcc
from theme import C, S, V, FONT, FONT_MONO, BORDER, BORDER2, URL_INPUT_STYLE
from data import load_queue, queue_add_db, queue_remove_db
from components import page_header, card, icon_inbox
from theme import fmt_dt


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
