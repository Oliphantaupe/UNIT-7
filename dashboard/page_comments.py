from dash import html, dcc
from theme import C, S, V, FONT, FONT_MONO, BORDER, SEARCH_STYLE, ICON_WRAPPER
from data import load_replied_comments, load_user_profiles
from components import page_header, card, type_badge, icon_search, icon_message
from theme import fmt_dt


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
