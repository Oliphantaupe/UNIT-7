from dash import html, dcc
from theme import C, S, V, FONT, FONT_MONO, BORDER, SEARCH_STYLE, ICON_WRAPPER
from data import load_user_profiles, load_replied_comments
from components import page_header, card, icon_user, icon_search
from theme import fmt_dt, fmt_date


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
