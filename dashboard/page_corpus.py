from dash import html, dcc
import plotly.graph_objects as go
from theme import C, S, V, FONT, FONT_MONO, BORDER, CHART_LAYOUT
from data import _rows, _val, _cached
from components import page_header, card, stat_card, icon_trending, icon_brain, icon_activity, icon_eye


# ─── DATA: CORPUS ─────────────────────────────────────────────────────────────
# Corpus is a static dataset — cache results forever for the session lifetime.

def load_corpus_by_subreddit():
    return _cached('corpus_by_sub', lambda: _rows(
        "SELECT subreddit, COUNT(*) as posts, ROUND(AVG(score),1) as avg_score "
        "FROM corpus GROUP BY subreddit ORDER BY posts DESC"
    ))

def load_corpus_score_buckets():
    return _cached('corpus_score_buckets', lambda: _rows(
        "SELECT CASE WHEN score < 100 THEN '<100' "
        "            WHEN score < 500 THEN '100-500' "
        "            WHEN score < 2000 THEN '500-2k' "
        "            ELSE '2k+' END as bucket, "
        "COUNT(*) as n "
        "FROM corpus GROUP BY bucket"
    ))

def load_corpus_temporal():
    return _cached('corpus_temporal', lambda: _rows(
        "SELECT strftime('%Y-%m', datetime(created_utc,'unixepoch')) as month, "
        "COUNT(*) as posts, ROUND(AVG(score),1) as avg_score "
        "FROM corpus WHERE created_utc > 0 GROUP BY month ORDER BY month"
    ))

def load_corpus_top_posts(subreddit):
    # Per-subreddit — cache each one separately, forever.
    return _cached(f'corpus_top_{subreddit}', lambda: _rows(
        "SELECT c.title, CAST(c.score AS INTEGER) as score, "
        "strftime('%Y-%m-%d', datetime(c.created_utc,'unixepoch')) as date, "
        "p.actual_pct, p.predicted_pct "
        "FROM corpus c "
        "LEFT JOIN corpus_predictions p ON c.id = p.id "
        "WHERE c.subreddit = ? ORDER BY c.score DESC LIMIT 15",
        (subreddit,)
    ))

def load_corpus_date_range():
    row = _cached('corpus_date_range', lambda: _rows(
        "SELECT strftime('%Y', datetime(MIN(created_utc),'unixepoch')) as min_year, "
        "strftime('%Y', datetime(MAX(created_utc),'unixepoch')) as max_year "
        "FROM corpus WHERE created_utc > 0"
    ))
    return row[0] if row else {'min_year': '?', 'max_year': '?'}


# ─── CHARTS: CORPUS ───────────────────────────────────────────────────────────
def make_corpus_sub_chart(data):
    subs       = [d['subreddit'] for d in reversed(data)]
    posts      = [d['posts'] for d in reversed(data)]
    avg_scores = [d['avg_score'] for d in reversed(data)]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=posts, y=subs, orientation='h', name='posts',
        marker=dict(color=C['cyan'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{y}: %{x:,} posts<extra></extra>',
    ))
    fig.add_trace(go.Scatter(
        x=avg_scores, y=subs, mode='markers', name='avg score',
        marker=dict(color=C['orange'], size=7, symbol='diamond'),
        xaxis='x2',
        hovertemplate='%{y}: avg %{x:,}<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT,
        height=max(300, len(data) * 22),
        xaxis=dict(title='posts', tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        xaxis2=dict(title='avg score', overlaying='x', side='top',
                    tickfont=dict(size=9, color=C['orange'], family=FONT),
                    showgrid=False),
        legend=dict(orientation='h', y=1.06, x=1, xanchor='right',
                    font=dict(size=9, color=S[400], family=FONT), bgcolor='rgba(0,0,0,0)'),
        margin=dict(l=10, r=16, t=32, b=0),
        barmode='overlay',
    )
    return fig

def make_corpus_score_chart(data):
    order = ['<100', '100-500', '500-2k', '2k+']
    bucket_map = {d['bucket']: d['n'] for d in data}
    labels = [b for b in order if b in bucket_map]
    values = [bucket_map[b] for b in labels]
    fig = go.Figure(go.Bar(
        x=labels, y=values,
        marker=dict(color=C['green'], opacity=0.7, line=dict(width=0)),
        hovertemplate='%{x}: %{y:,}<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=10, color=S[400], family=FONT),
                   gridcolor='rgba(0,0,0,0)', zerolinecolor='rgba(0,0,0,0)'),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig

def make_corpus_temporal_chart(data):
    months = [d['month'] for d in data]
    posts  = [d['posts'] for d in data]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=months, y=posts, fill='tozeroy',
        line=dict(color=C['purple'], width=2),
        fillcolor='rgba(196,181,253,0.1)',
        hovertemplate='%{x}: %{y:,} posts<extra></extra>',
    ))
    fig.update_layout(
        **CHART_LAYOUT, height=200,
        xaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER, nticks=12),
        yaxis=dict(tickfont=dict(size=9, color=S[600], family=FONT),
                   gridcolor=BORDER, zerolinecolor=BORDER),
        margin=dict(l=0, r=8, t=4, b=0),
    )
    return fig


# ─── PAGE: CORPUS ─────────────────────────────────────────────────────────────
def page_corpus():
    from data import load_stats
    stats_row     = load_stats()
    by_sub        = load_corpus_by_subreddit()
    score_buckets = load_corpus_score_buckets()
    temporal      = load_corpus_temporal()
    date_range    = load_corpus_date_range()
    subs_list     = [d['subreddit'] for d in by_sub]

    corpus_count = stats_row['corpus_count']
    corpus_subs  = stats_row['corpus_subs']

    return html.Div([
        page_header('Corpus', f'reddit corpus — {corpus_count:,} posts across {corpus_subs} subreddits'),

        # Stat cards
        html.Div([
            stat_card(icon_trending(C['cyan'],   16), 'Total posts',    f'{corpus_count:,}',
                      sub='pushshift 2016–2018 + reddit api', color=C['cyan']),
            stat_card(icon_brain(C['purple'],    16), 'Subreddits',     corpus_subs,
                      sub='absurdist / surreal / horror', color=C['purple']),
            stat_card(icon_activity(C['green'],  16), 'Year range',
                      f'{date_range["min_year"]}–{date_range["max_year"]}',
                      sub='post creation dates', color=C['green']),
            stat_card(icon_eye(C['orange'],      16), 'Avg score',
                      f'{int(_val("SELECT ROUND(AVG(score),0) FROM corpus") or 0):,}',
                      sub='upvotes across all subs', color=C['orange']),
        ], style={'display': 'grid', 'gridTemplateColumns': 'repeat(4, 1fr)',
                  'gap': '16px', 'marginBottom': '16px'}),

        # Score distribution + temporal
        html.Div([
            card([
                html.P('Score distribution', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P('post count by engagement bucket', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_corpus_score_chart(score_buckets),
                          config={'displayModeBar': False}, style={'height': '200px'}),
            ], style={'padding': '20px'}),

            card([
                html.P('Post volume over time', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 4px 0'}),
                html.P('monthly post count in corpus', style={'fontSize': '10px', 'color': S[500], 'marginBottom': '12px'}),
                dcc.Graph(figure=make_corpus_temporal_chart(temporal),
                          config={'displayModeBar': False}, style={'height': '200px'}),
            ], style={'padding': '20px'}),
        ], style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px', 'marginBottom': '16px'}),

        # Subreddit breakdown — posts + avg score chart
        card([
            html.P('Posts per subreddit', style={'fontSize': '13px', 'fontWeight': '600',
                                                  'color': S['white'], 'margin': '0 0 4px 0'}),
            html.P('bars = post count · diamonds = avg score',
                   style={'fontSize': '10px', 'color': S[600], 'marginBottom': '12px'}),
            dcc.Graph(figure=make_corpus_sub_chart(by_sub),
                      config={'displayModeBar': False},
                      style={'height': f'{max(300, len(by_sub) * 22)}px'}),
        ], style={'padding': '20px', 'marginBottom': '16px'}),

        # Drill-down: top posts per subreddit
        card([
            html.P('Top posts by subreddit', style={'fontSize': '12px', 'color': S['white'], 'margin': '0 0 12px 0'}),
            html.Div([
                dcc.Dropdown(
                    id='corpus-sub-dropdown',
                    options=[{'label': s, 'value': s} for s in subs_list],
                    value=subs_list[0] if subs_list else None,
                    clearable=False,
                    searchable=False,
                    className='corpus-dropdown',
                ),
            ], style={'marginBottom': '16px'}),
            html.Div(id='corpus-top-posts'),
        ], style={'padding': '20px'}),
    ])
