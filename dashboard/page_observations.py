from dash import html
from theme import C, S, V, FONT, FONT_MONO, BORDER, BORDER2
from data import load_observations, load_posts
from components import page_header, card, icon_eye, type_badge
from theme import fmt_dt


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
                        html.Span('active', className='badge-cursed', style={'marginRight': '8px'}) if is_active else html.Span(),
                        html.Span(f'OBS #{str(obs["id"]).zfill(3)}', style={'fontSize': '10px', 'color': S[500]}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                    html.Span(fmt_dt(obs['timestamp']), style={'fontSize': '10px', 'color': S[700]}),
                ], style={'display': 'flex', 'justifyContent': 'space-between', 'marginBottom': '8px'}),

                html.P(f'"{obs["text"]}"', style={
                    'fontSize': '14px', 'color': S[200], 'lineHeight': '1.6',
                    'marginBottom': '12px' if post else '0',
                }),

                html.Div([
                    html.P('Source post', style={'fontSize': '9px', 'color': S[700], 'marginBottom': '4px'}),
                    html.Div([
                        type_badge(post['type']),
                        html.Span(obs.get('post_title') or post['id'],
                                  style={'fontSize': '10px', 'color': S[500], 'marginLeft': '8px'}),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'paddingTop': '8px', 'borderTop': f'1px solid {BORDER}'}) if post else html.Span(),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '16px',
                'border': f'1px solid {C["cyan"] + "26" if is_active else BORDER}',
                'backgroundColor': V[700],
            }),
        ], style={'position': 'relative', 'marginBottom': '16px'}))

    return html.Div([
        page_header('Observations', f'{len(observations)} logged // last 12 injected into every caption prompt'),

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
