import os
from dash import html, dcc
import plotly.graph_objects as go
from theme import C, S, V, FONT, FONT_MONO, BORDER, CHART_LAYOUT
from data import load_stats, load_activity_data, load_type_distribution, load_top_subreddits
from components import page_header, card, stat_card, _sub_list_html, make_activity_chart, icon_trending, icon_eye, icon_brain, icon_activity


def _stat_cell(label, value, sub=None, color=C['cyan']):
    return html.Div([
        html.Div(label, className='stat-cell-label'),
        html.Div(str(value), className='stat-cell-value', style={'color': color}),
        html.Div(sub, className='stat-cell-sub') if sub else html.Span(),
    ], className='stat-cell')


def page_overview():
    activity_data  = load_activity_data()
    top_subreddits = load_top_subreddits()
    stats          = load_stats()

    hero_jpg = os.path.join(os.path.dirname(__file__), 'assets', 'unit7.jpg')
    hero_png = os.path.join(os.path.dirname(__file__), 'assets', 'unit7.png')
    hero_src = '/assets/unit7.jpg' if os.path.exists(hero_jpg) else ('/assets/unit7.png' if os.path.exists(hero_png) else None)

    return html.Div([
        *([html.Img(src=hero_src, className='image-hero')] if hero_src else []),

        page_header('System Overview', 'real-time monitoring · unit-7 autonomous posting system'),

        # 4-stat connected row
        html.Div([
            _stat_cell('Total posts',  stats['post_count'],
                       f'uptime {stats["uptime"]}', color=C['cyan']),
            _stat_cell('Observations', stats['obs_count'],
                       'last 12 active in prompts', color=C['green']),
            _stat_cell('Entities',     stats['entity_count'],
                       'seeded + discovered', color=C['purple']),
            _stat_cell('Replies sent', stats['reply_count'],
                       'unique comments', color=C['orange']),
        ], className='stat-row'),

        # Activity chart (full width)
        card([
            html.Div([
                html.P('Post activity', style={'fontSize': '13px', 'fontWeight': '600',
                                               'color': S['white'], 'margin': '0'}),
                html.P(f'last {len(activity_data)} days · posts / observations / entities',
                       style={'fontSize': '11px', 'color': S[500], 'marginTop': '3px'}),
            ], style={'marginBottom': '16px'}),
            dcc.Graph(figure=make_activity_chart(activity_data), config={'displayModeBar': False},
                      style={'height': '200px'}),
        ], style={'padding': '22px', 'marginBottom': '16px'}),

        # Two columns: top subreddits + personality snapshot
        html.Div([
            card([
                html.P('Top subreddits', style={'fontSize': '13px', 'fontWeight': '600',
                                                 'color': S['white'], 'margin': '0 0 14px 0'}),
                _sub_list_html(top_subreddits),
            ], style={'padding': '22px'}),

            card([
                html.P('Personality', style={'fontSize': '13px', 'fontWeight': '600',
                                              'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P(f'v{stats["pers_version"]} · evolves every 14 posts',
                       style={'fontSize': '11px', 'color': S[500], 'marginBottom': '16px'}),
                html.Div([
                    html.Span('avg reddit score', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        f'{stats["avg_score"]:,} pts' if stats['avg_score'] else '—',
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center',
                          'borderBottom': f'1px solid {BORDER}', 'paddingBottom': '12px', 'marginBottom': '12px'}),
                html.Div([
                    html.Span('corpus size', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        f'{stats["corpus_count"]:,} posts',
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center',
                          'borderBottom': f'1px solid {BORDER}', 'paddingBottom': '12px', 'marginBottom': '12px'}),
                html.Div([
                    html.Span('across subreddits', style={'fontSize': '10px', 'color': S[600]}),
                    html.Span(
                        str(stats['corpus_subs']),
                        style={'fontSize': '14px', 'fontWeight': '600', 'color': S[200], 'marginLeft': 'auto'},
                    ),
                ], style={'display': 'flex', 'alignItems': 'center'}),
            ], style={'padding': '22px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}),
    ])
