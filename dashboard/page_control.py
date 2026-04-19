from dash import html, dcc
from datetime import datetime
from theme import C, S, V, FONT, FONT_MONO, BORDER
from data import _bot_lock, _bot_state, _start_bot
from components import page_header, card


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
            for line in lines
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
