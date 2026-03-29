import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

import streamlit as st
import pandas as pd
import altair as alt

DB_PATH = os.environ.get('UNIT7_DB_PATH', str(Path(__file__).parent.parent / 'db' / 'unit7.db'))


@st.cache_resource
def get_conn():
    if not Path(DB_PATH).exists():
        st.error(f"Database not found at {DB_PATH}. Run the bot at least once first.")
        st.stop()
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_data(ttl=60)
def load_posts():
    conn = get_conn()
    rows = conn.execute("""
        SELECT id, type, caption, subreddit, reddit_score, timestamp
        FROM posts ORDER BY timestamp ASC
    """).fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        return df
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['date'] = df['timestamp'].dt.date
    return df


@st.cache_data(ttl=60)
def load_observations():
    conn = get_conn()
    rows = conn.execute("""
        SELECT o.id, o.post_id, o.post_title, o.text, o.timestamp,
               p.type as post_type, p.subreddit
        FROM observations o
        LEFT JOIN posts p ON o.post_id = p.id
        ORDER BY o.timestamp ASC
    """).fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if df.empty:
        return df
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    return df


# --- Page config ---
st.set_page_config(
    page_title="UNIT-7 // DASHBOARD",
    page_icon="🤖",
    layout="wide",
)

st.markdown("""
<style>
    .metric-label { font-size: 0.75rem; color: #888; }
    code { font-family: 'IBM Plex Mono', monospace; }
</style>
""", unsafe_allow_html=True)

st.title("UNIT-7 // OBSERVATION DASHBOARD")
st.caption("status: running. purpose: unknown. observations: accumulating.")

# --- Load data ---
posts = load_posts()
observations = load_observations()

if posts.empty:
    st.warning("No posts found. Run the bot at least once.")
    st.stop()

# --- Top metrics ---
total_posts = len(posts)
total_obs = len(observations)
type_counts = posts['type'].value_counts()
cursed = type_counts.get('cursed_image', 0)
thought = type_counts.get('thought_card', 0)
syslog = type_counts.get('system_log', 0)
milestone = type_counts.get('milestone', 0)

first_post = posts['timestamp'].min().strftime('%Y-%m-%d')
latest_post = posts['timestamp'].max().strftime('%Y-%m-%d %H:%M UTC')

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Posts", total_posts)
col2.metric("Observations", total_obs)
col3.metric("Meme Posts", cursed)
col4.metric("Thought Cards", thought)
col5.metric("System Logs", syslog)

st.divider()

# --- Row 1: post volume over time + content type breakdown ---
row1_left, row1_right = st.columns([2, 1])

with row1_left:
    st.subheader("Posts over time")
    daily = posts.groupby('date').size().reset_index(name='count')
    chart = alt.Chart(daily).mark_bar(color='#4c9be8').encode(
        x=alt.X('date:T', title='Date'),
        y=alt.Y('count:Q', title='Posts'),
        tooltip=['date:T', 'count:Q']
    ).properties(height=220)
    st.altair_chart(chart, use_container_width=True)

with row1_right:
    st.subheader("Content type mix")
    type_df = posts['type'].value_counts().reset_index()
    type_df.columns = ['type', 'count']
    pie = alt.Chart(type_df).mark_arc(innerRadius=40).encode(
        theta=alt.Theta('count:Q'),
        color=alt.Color('type:N', scale=alt.Scale(
            domain=['cursed_image', 'thought_card', 'system_log', 'milestone'],
            range=['#e84c4c', '#4c9be8', '#4ce8a0', '#f5a623']
        )),
        tooltip=['type:N', 'count:Q']
    ).properties(height=220)
    st.altair_chart(pie, use_container_width=True)

st.divider()

# --- Row 2: top subreddits + reddit score distribution ---
meme_posts = posts[posts['type'] == 'cursed_image'].copy()

if not meme_posts.empty:
    row2_left, row2_right = st.columns(2)

    with row2_left:
        st.subheader("Top subreddits by post count")
        sub_counts = meme_posts['subreddit'].value_counts().head(10).reset_index()
        sub_counts.columns = ['subreddit', 'count']
        bar = alt.Chart(sub_counts).mark_bar(color='#e84c4c').encode(
            x=alt.X('count:Q', title='Posts'),
            y=alt.Y('subreddit:N', sort='-x', title=''),
            tooltip=['subreddit:N', 'count:Q']
        ).properties(height=280)
        st.altair_chart(bar, use_container_width=True)

    with row2_right:
        st.subheader("Reddit score distribution")
        score_data = meme_posts.dropna(subset=['reddit_score'])
        if not score_data.empty:
            hist = alt.Chart(score_data).mark_bar(color='#f5a623').encode(
                x=alt.X('reddit_score:Q', bin=alt.Bin(maxbins=20), title='Reddit Score'),
                y=alt.Y('count():Q', title='Posts'),
                tooltip=['count():Q']
            ).properties(height=280)
            st.altair_chart(hist, use_container_width=True)
        else:
            st.caption("No score data available.")

    st.divider()

    # Subreddit avg score
    st.subheader("Average Reddit score by subreddit")
    sub_score = (
        meme_posts.dropna(subset=['reddit_score'])
        .groupby('subreddit')['reddit_score']
        .agg(['mean', 'count'])
        .reset_index()
        .rename(columns={'mean': 'avg_score', 'count': 'posts'})
        .query('posts >= 2')
        .sort_values('avg_score', ascending=False)
    )
    if not sub_score.empty:
        bar2 = alt.Chart(sub_score).mark_bar(color='#4ce8a0').encode(
            x=alt.X('avg_score:Q', title='Avg Score'),
            y=alt.Y('subreddit:N', sort='-x', title=''),
            tooltip=['subreddit:N', 'avg_score:Q', 'posts:Q']
        ).properties(height=max(200, len(sub_score) * 28))
        st.altair_chart(bar2, use_container_width=True)

    st.divider()

# --- Observations timeline ---
if not observations.empty:
    st.subheader("Observation memory timeline")
    st.caption(f"UNIT-7 has accumulated {total_obs} observations since {first_post}.")

    obs_display = observations[['timestamp', 'text', 'post_type', 'subreddit']].copy()
    obs_display['timestamp'] = obs_display['timestamp'].dt.strftime('%Y-%m-%d %H:%M')
    obs_display = obs_display.rename(columns={
        'timestamp': 'When',
        'text': 'Observation',
        'post_type': 'Post Type',
        'subreddit': 'Subreddit',
    })

    # Show last 20 by default, with expander for full list
    st.dataframe(
        obs_display.tail(20).iloc[::-1],
        use_container_width=True,
        hide_index=True,
    )

    with st.expander(f"Show all {total_obs} observations"):
        st.dataframe(obs_display.iloc[::-1], use_container_width=True, hide_index=True)

    st.divider()

# --- Post log ---
st.subheader("Post history")
post_display = posts[['timestamp', 'type', 'caption', 'subreddit', 'reddit_score']].copy()
post_display['timestamp'] = post_display['timestamp'].dt.strftime('%Y-%m-%d %H:%M')
post_display = post_display.rename(columns={
    'timestamp': 'When',
    'type': 'Type',
    'caption': 'Caption',
    'subreddit': 'Subreddit',
    'reddit_score': 'Score',
})
st.dataframe(post_display.iloc[::-1].head(50), use_container_width=True, hide_index=True)

st.caption(f"Running since {first_post}. Last post: {latest_post}.")
