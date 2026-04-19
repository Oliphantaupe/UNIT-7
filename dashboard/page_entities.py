from dash import html, dcc
from theme import C, S, V, FONT, FONT_MONO, BORDER, TYPE_COLORS, SEARCH_STYLE, ICON_WRAPPER
from data import load_entities
from components import page_header, card, filter_button, icon_search, icon_brain, icon_chevron_down, icon_chevron_up
from theme import fmt_date


def page_entities():
    entities = load_entities()
    type_counts = {}
    for e in entities:
        type_counts[e['type']] = type_counts.get(e['type'], 0) + 1
    total_encounters = sum(e['encounter_count'] for e in entities)

    return html.Div([
        page_header('Entity Brain', f'{len(entities)} entities known // accumulated understanding over {total_encounters} encounters'),

        html.Div([
            html.Div([
                html.P(str(type_counts.get(t, 0)), style={
                    'fontSize': '22px', 'fontWeight': '700', 'color': col,
                    'margin': '0 0 2px 0', 'textAlign': 'center',
                }),
                html.P(t, style={'fontSize': '9px', 'color': S[500], 'textAlign': 'center'}),
            ], className='card-border', style={
                'borderRadius': '8px', 'padding': '12px',
                'border': f'1px solid {col}33',
                'backgroundColor': V[700],
            })
            for t, col in TYPE_COLORS.items()
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(5, 1fr)', 'gap': '8px', 'marginBottom': '20px'}),

        dcc.Store(id='entities-filter-state', data='ALL'),
        dcc.Store(id='entities-sort-state', data={'by': 'encounter_count', 'desc': True}),

        html.Div([
            html.Div(id='entities-type-buttons', children=_render_entity_type_buttons('ALL')),
            html.Div([
                html.Span('sort:', style={'fontSize': '10px', 'color': S[500]}),
                html.Div(id='entities-sort-buttons', children=_render_entity_sort_buttons('encounter_count', True)),
            ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px', 'marginLeft': 'auto'}),
            html.Div([
                html.Div(icon_search('#909090', 14), style=ICON_WRAPPER),
                dcc.Input(id='entities-search', type='text', placeholder='search entities...',
                          debounce=True, style={**SEARCH_STYLE, 'width': '220px'}),
            ], style={'position': 'relative'}),
        ], style={'display': 'flex', 'alignItems': 'center', 'gap': '8px',
                  'flexWrap': 'wrap', 'marginBottom': '16px'}),

        html.Div(id='entities-list', children=_render_entities('ALL', 'encounter_count', True, '')),
    ])

def _render_entity_type_buttons(active):
    types = [('ALL', None)] + list(TYPE_COLORS.items())
    btns = []
    for t, col in types:
        is_active = t == active
        c = col or C['cyan']
        btns.append(html.Button(t, id={'type': 'entity-type-btn', 'index': t}, n_clicks=0, style={
            'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 10px',
            'borderRadius': '4px', 'cursor': 'pointer', 'transition': 'all 150ms',
            'border': f'1px solid {c + "4d" if is_active else BORDER}',
            'backgroundColor': c + '1a' if is_active else 'transparent',
            'color': c if is_active else S[400],
        }))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px', 'flexWrap': 'wrap'})

def _render_entity_sort_buttons(sort_by, sort_desc):
    opts = [('encounter_count', 'encounter count'), ('name', 'name'), ('last_updated', 'last updated')]
    btns = []
    for s, label in opts:
        is_active = s == sort_by
        arrow = icon_chevron_down(C['cyan']) if (is_active and sort_desc) else (icon_chevron_up(C['cyan']) if is_active else None)
        btns.append(html.Button(
            [label] + ([html.Span(style={'marginLeft': '4px', 'display': 'inline-flex'}), arrow] if arrow else []),
            id={'type': 'entity-sort-btn', 'index': s}, n_clicks=0,
            style={
                'fontFamily': FONT, 'fontSize': '10px', 'padding': '4px 8px',
                'borderRadius': '4px', 'cursor': 'pointer', 'display': 'inline-flex',
                'alignItems': 'center', 'gap': '4px', 'transition': 'all 150ms',
                'border': f'1px solid {C["cyan"] + "4d" if is_active else BORDER}',
                'backgroundColor': C['cyan'] + '1a' if is_active else 'transparent',
                'color': C['cyan'] if is_active else S[400],
            }
        ))
    return html.Div(btns, style={'display': 'flex', 'gap': '4px'})

def _render_entities(filter_type, sort_by, sort_desc, search):
    entities = load_entities()
    filtered = [
        e for e in entities
        if (filter_type == 'ALL' or e['type'] == filter_type)
        and (not search or search.lower() in e['name'].lower()
             or search.lower() in (e['unit7_understanding'] or '').lower())
    ]
    if sort_by == 'name':
        filtered.sort(key=lambda e: e['name'], reverse=sort_desc)
    elif sort_by == 'last_updated':
        filtered.sort(key=lambda e: e['last_updated'] or '', reverse=sort_desc)
    else:
        filtered.sort(key=lambda e: e['encounter_count'], reverse=sort_desc)

    max_count = max((e['encounter_count'] for e in entities), default=1)
    items = []
    for e in filtered:
        col = TYPE_COLORS.get(e['type'], C['cyan'])
        pct = (e['encounter_count'] / max_count) * 100
        items.append(html.Div([
            html.Div([
                html.Div([
                    html.Div([
                        html.Span(e['name'], style={'fontSize': '14px', 'fontWeight': '600',
                                                     'color': S['white'], 'marginRight': '8px'}),
                        html.Span(e['type'], style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': col, 'backgroundColor': col + '1a', 'border': f'1px solid {col}33',
                        }),
                        html.Span('seeded', style={
                            'fontSize': '8px', 'padding': '2px 6px', 'borderRadius': '3px',
                            'color': S[600], 'backgroundColor': BORDER + '80',
                            'border': f'1px solid {BORDER}', 'marginLeft': '6px',
                        }) if e['first_seen_post_id'] == 'seed' else html.Span(),
                    ], style={'display': 'flex', 'alignItems': 'center', 'marginBottom': '6px'}),
                    html.Div([
                        html.Div([
                            html.Div(style={
                                'height': '100%', 'width': f'{pct}%',
                                'backgroundColor': col, 'borderRadius': '2px',
                                'transition': 'width 500ms',
                            })
                        ], style={'flex': '1', 'height': '4px', 'backgroundColor': V[900],
                                  'borderRadius': '2px', 'overflow': 'hidden'}),
                        html.Span(f'×{e["encounter_count"]}', style={
                            'fontSize': '12px', 'fontWeight': '700', 'color': col, 'marginLeft': '8px',
                        }),
                    ], style={'display': 'flex', 'alignItems': 'center'}),
                ], style={'flex': '1'}),
                html.Div([
                    html.P('last seen', style={'fontSize': '9px', 'color': S[700], 'margin': '0'}),
                    html.P(fmt_date(e['last_updated'], '%d %b') if e.get('last_updated') else '—',
                           style={'fontSize': '10px', 'color': S[400], 'margin': '0'}),
                ], style={'textAlign': 'right', 'flexShrink': '0'}),
            ], style={'display': 'flex', 'gap': '16px', 'alignItems': 'flex-start'}),

            html.Div([
                html.P('unit-7 understanding', style={
                    'fontSize': '9px', 'color': S[500], 'margin': '0 0 4px 0',
                }),
                html.P(f'"{e["unit7_understanding"]}"', style={
                    'fontSize': '12px', 'color': S[300], 'lineHeight': '1.6',
                    'fontStyle': 'italic', 'margin': '0',
                }),
            ], style={'marginTop': '12px', 'paddingTop': '12px', 'borderTop': f'1px solid {BORDER}'}),

        ], className='card-border', style={
            'borderRadius': '8px', 'padding': '16px', 'marginBottom': '8px',
            'border': f'1px solid {col}33',
            'backgroundColor': V[700],
        }))
    return html.Div(items)
