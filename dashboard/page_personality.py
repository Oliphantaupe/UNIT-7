from dash import html
from theme import C, S, V, FONT, FONT_MONO, BORDER
from data import load_personality, _val
from components import page_header, card, icon_cpu, icon_trending
from theme import fmt_date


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
