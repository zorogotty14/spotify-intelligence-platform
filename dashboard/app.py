"""
Spotify Intelligence Platform — Streamlit Dashboard
Shows: ML model results, analytics search, Gen AI chatbot
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path
import joblib

sys.path.append(str(Path(__file__).parent.parent))

DB_PATH   = Path("data/gold/spotify_gold.db")
MODEL_DIR = Path("ml/models")

# ── Page Config ───────────────────────────────────────────────
st.set_page_config(
    page_title="Spotify Intelligence Platform",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Custom CSS ────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #0d0d0d; }
    .main .block-container { padding-top: 1.5rem; }
    h1, h2, h3 { color: #1db954 !important; }
    .metric-card {
        background: #1a1a1a;
        border: 1px solid #282828;
        border-radius: 10px;
        padding: 1rem 1.5rem;
        margin-bottom: 1rem;
    }
    .metric-value { font-size: 2rem; color: #1db954; font-weight: bold; }
    .metric-label { font-size: 0.8rem; color: #888; text-transform: uppercase; }
    .chat-user { background: #1db954; color: #000; border-radius: 18px 18px 4px 18px;
                 padding: 0.75rem 1rem; margin: 0.5rem 0; max-width: 75%; }
    .chat-bot  { background: #1a1a1a; border: 1px solid #282828; color: #e0e0e0;
                 border-radius: 18px 18px 18px 4px; padding: 0.75rem 1rem;
                 margin: 0.5rem 0; max-width: 85%; }
    div[data-testid="stSidebar"] { background: #111 !important; }
</style>
""", unsafe_allow_html=True)

# ── DB Helper ─────────────────────────────────────────────────
@st.cache_data
def run_query(sql):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql(sql, conn)

def run_query_uncached(sql):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql(sql, conn)

# ── Plotly theme ──────────────────────────────────────────────
THEME = dict(
    paper_bgcolor="#0d0d0d",
    plot_bgcolor="#0d0d0d",
    font=dict(color="#e0e0e0"),
)

# ── Sidebar ───────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎵 Spotify Intelligence")
    st.markdown("---")
    page = st.radio("Navigation", [
        "📊 Executive Dashboard",
        "🤖 ML Model Results",
        "🔍 Search & Analytics",
        "💬 AI Assistant",
        "🎼 Playlist Describer",
    ])
    st.markdown("---")
    st.markdown("**Database**")
    total_streams = run_query("SELECT COUNT(*) as n FROM fact_streams").iloc[0]["n"]
    st.metric("Total Streams", f"{total_streams:,}")
    total_users = run_query("SELECT COUNT(*) as n FROM dim_user").iloc[0]["n"]
    st.metric("Total Users", f"{total_users:,}")


# ══════════════════════════════════════════════════════════════
# PAGE 1: Executive Dashboard
# ══════════════════════════════════════════════════════════════
if "📊 Executive Dashboard" in page:
    st.title("📊 Executive Dashboard")
    st.markdown("---")

    # KPI cards
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        n = run_query("SELECT COUNT(*) as n FROM fact_streams").iloc[0]["n"]
        st.markdown(f'<div class="metric-card"><div class="metric-value">{n:,}</div><div class="metric-label">Total Streams</div></div>', unsafe_allow_html=True)
    with col2:
        n = run_query("SELECT COUNT(*) as n FROM dim_track").iloc[0]["n"]
        st.markdown(f'<div class="metric-card"><div class="metric-value">{n:,}</div><div class="metric-label">Tracks</div></div>', unsafe_allow_html=True)
    with col3:
        n = run_query("SELECT COUNT(*) as n FROM dim_user").iloc[0]["n"]
        st.markdown(f'<div class="metric-card"><div class="metric-value">{n:,}</div><div class="metric-label">Users</div></div>', unsafe_allow_html=True)
    with col4:
        n = run_query("SELECT COUNT(*) as n FROM dim_artist").iloc[0]["n"]
        st.markdown(f'<div class="metric-card"><div class="metric-value">{n:,}</div><div class="metric-label">Artists</div></div>', unsafe_allow_html=True)

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Top 10 Artists by Streams")
        df = run_query("""
            SELECT a.artist_name, COUNT(*) as streams
            FROM fact_streams fs
            JOIN dim_artist a ON a.artist_surrogate_key = fs.artist_surrogate_key
            WHERE a.is_current = 1
            GROUP BY a.artist_name
            ORDER BY streams DESC LIMIT 10
        """)
        fig = px.bar(df, x="streams", y="artist_name", orientation="h",
                     color="streams",
                     color_continuous_scale=[[0,"#0f7a35"],[1,"#1db954"]])
        fig.update_layout(**THEME, coloraxis_showscale=False, height=380)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Streams by Genre")
        df = run_query("""
            SELECT g.genre_name, COUNT(*) as streams
            FROM fact_streams fs
            JOIN dim_artist a ON a.artist_surrogate_key = fs.artist_surrogate_key
            JOIN dim_genre  g ON g.genre_key = a.genre_key
            WHERE a.is_current = 1
            GROUP BY g.genre_name
            ORDER BY streams DESC
        """)
        fig = px.pie(df, values="streams", names="genre_name",
                     color_discrete_sequence=px.colors.sequential.Greens_r)
        fig.update_layout(**THEME, height=380)
        st.plotly_chart(fig, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Streams by Month")
        df = run_query("""
            SELECT stream_year, stream_month,
                   stream_year||'-'||printf('%02d',stream_month) as ym,
                   COUNT(*) as streams
            FROM fact_streams
            GROUP BY stream_year, stream_month
            ORDER BY stream_year, stream_month
        """)
        fig = px.line(df, x="ym", y="streams", markers=True,
                      color_discrete_sequence=["#1db954"])
        fig.update_layout(**THEME, height=300,
                          xaxis_title="Month", yaxis_title="Streams")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Streams by Platform")
        df = run_query("""
            SELECT platform, COUNT(*) as streams
            FROM fact_streams GROUP BY platform ORDER BY streams DESC
        """)
        fig = px.bar(df, x="platform", y="streams",
                     color="streams",
                     color_continuous_scale=[[0,"#0f7a35"],[1,"#1db954"]])
        fig.update_layout(**THEME, coloraxis_showscale=False, height=300)
        st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════
# PAGE 2: ML Model Results
# ══════════════════════════════════════════════════════════════
elif "🤖 ML Model Results" in page:
    st.title("🤖 ML Model Results")
    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs([
        "🎯 Popularity Predictor",
        "👥 User Segments",
        "⚠️ Churn Risk",
        "🎵 Track Recommender"
    ])

    with tab1:
        st.subheader("Track Popularity Predictor (XGBoost)")
        st.markdown("Predicts stream count quartile from audio features")

        col1, col2 = st.columns(2)
        with col1:
            df = run_query("""
                SELECT mp.predicted_quartile,
                       COUNT(*) as track_count,
                       AVG(t.popularity_score) as avg_popularity
                FROM ml_popularity_predictions mp
                JOIN dim_track t ON t.track_key = mp.track_key
                GROUP BY mp.predicted_quartile
                ORDER BY mp.predicted_quartile
            """)
            df["quartile"] = df["predicted_quartile"].map(
                {0:"Q1 (Low)",1:"Q2",2:"Q3",3:"Q4 (High)"})
            fig = px.bar(df, x="quartile", y="track_count",
                         color="avg_popularity",
                         color_continuous_scale=[[0,"#0f7a35"],[1,"#1db954"]],
                         title="Tracks per Predicted Quartile")
            fig.update_layout(**THEME, height=350)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("#### Feature Importance")
            feat_imp = {
                "energy": 0.1458, "loudness": 0.1425,
                "danceability": 0.1268, "duration_ms": 0.1258,
                "tempo": 0.1251, "acousticness": 0.1214,
                "liveness": 0.1203, "speechiness": 0.1194,
                "valence": 0.0971, "instrumentalness": 0.0830,
            }
            df_fi = pd.DataFrame(list(feat_imp.items()),
                                 columns=["feature","shap_mean"]) \
                      .sort_values("shap_mean")
            fig = px.bar(df_fi, x="shap_mean", y="feature", orientation="h",
                         color="shap_mean",
                         color_continuous_scale=[[0,"#0f7a35"],[1,"#1db954"]],
                         title="SHAP Feature Importance")
            fig.update_layout(**THEME, coloraxis_showscale=False, height=350)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### Top Predicted Q4 Tracks")
        df = run_query("""
            SELECT t.track_title, a.artist_name, t.popularity_score,
                   t.danceability, t.energy, t.valence, mp.predicted_quartile
            FROM ml_popularity_predictions mp
            JOIN dim_track  t ON t.track_key = mp.track_key
            JOIN dim_artist a ON a.artist_surrogate_key = t.artist_surrogate_key
                              AND a.is_current = 1
            WHERE mp.predicted_quartile = 3
            ORDER BY t.popularity_score DESC
            LIMIT 15
        """)
        st.dataframe(df, use_container_width=True)

    with tab2:
        st.subheader("User Listening Segmentation (K-Means)")

        col1, col2 = st.columns(2)
        with col1:
            df = run_query("""
                SELECT cluster_label, COUNT(*) as users
                FROM dim_user
                WHERE cluster_label IS NOT NULL
                GROUP BY cluster_label ORDER BY users DESC
            """)
            fig = px.pie(df, values="users", names="cluster_label",
                         title="User Segment Distribution",
                         color_discrete_sequence=px.colors.sequential.Greens_r)
            fig.update_layout(**THEME, height=380)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            df = run_query("""
                SELECT u.cluster_label,
                       AVG(t.danceability) as avg_danceability,
                       AVG(t.energy)       as avg_energy,
                       AVG(t.valence)      as avg_valence,
                       AVG(t.tempo)        as avg_tempo,
                       AVG(fs.completion_pct) as avg_completion
                FROM dim_user u
                JOIN fact_streams fs ON fs.user_key = u.user_key
                JOIN dim_track   t  ON t.track_key  = fs.track_key
                WHERE u.cluster_label IS NOT NULL
                GROUP BY u.cluster_label
            """)
            fig = px.scatter(df, x="avg_energy", y="avg_danceability",
                             size="avg_completion", color="cluster_label",
                             title="Segment Profile: Energy vs Danceability",
                             text="cluster_label",
                             color_discrete_sequence=px.colors.sequential.Greens_r)
            fig.update_layout(**THEME, height=380)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### Segment Details")
        df = run_query("""
            SELECT u.cluster_label as segment,
                   COUNT(*) as users,
                   AVG(t.danceability) as avg_dance,
                   AVG(t.energy) as avg_energy,
                   AVG(t.valence) as avg_valence,
                   AVG(t.tempo) as avg_tempo,
                   AVG(fs.completion_pct) as avg_completion,
                   AVG(CAST(fs.skipped AS REAL)) as skip_rate
            FROM dim_user u
            JOIN fact_streams fs ON fs.user_key = u.user_key
            JOIN dim_track   t  ON t.track_key  = fs.track_key
            WHERE u.cluster_label IS NOT NULL
            GROUP BY u.cluster_label
            ORDER BY users DESC
        """)
        df = df.round(3)
        st.dataframe(df, use_container_width=True)

    with tab3:
        st.subheader("Churn Risk Scorer (LightGBM)")

        col1, col2, col3 = st.columns(3)
        df_churn = run_query("""
            SELECT churn_risk_band, COUNT(*) as users
            FROM ml_churn_scores
            GROUP BY churn_risk_band
        """)
        churn_dict = dict(zip(df_churn["churn_risk_band"], df_churn["users"]))

        with col1:
            n = churn_dict.get("high", 0)
            st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#e63946">{n:,}</div><div class="metric-label">High Risk Users</div></div>', unsafe_allow_html=True)
        with col2:
            n = churn_dict.get("medium", 0)
            st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#f0a500">{n:,}</div><div class="metric-label">Medium Risk Users</div></div>', unsafe_allow_html=True)
        with col3:
            n = churn_dict.get("low", 0)
            st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#1db954">{n:,}</div><div class="metric-label">Low Risk Users</div></div>', unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            fig = px.pie(df_churn, values="users", names="churn_risk_band",
                         title="Churn Risk Distribution",
                         color="churn_risk_band",
                         color_discrete_map={
                             "high":"#e63946","medium":"#f0a500","low":"#1db954"})
            fig.update_layout(**THEME, height=350)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            df = run_query("""
                SELECT u.cluster_label,
                       AVG(mc.churn_risk_score) as avg_churn_risk,
                       COUNT(*) as users
                FROM ml_churn_scores mc
                JOIN dim_user u ON u.user_key = mc.user_key
                WHERE u.cluster_label IS NOT NULL
                GROUP BY u.cluster_label
                ORDER BY avg_churn_risk DESC
            """)
            fig = px.bar(df, x="cluster_label", y="avg_churn_risk",
                         color="avg_churn_risk",
                         color_continuous_scale=[[0,"#1db954"],[0.5,"#f0a500"],[1,"#e63946"]],
                         title="Avg Churn Risk by User Segment")
            fig.update_layout(**THEME, coloraxis_showscale=False,
                              height=350, xaxis_tickangle=45)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### High Risk Users Sample")
        df = run_query("""
            SELECT u.display_name, u.subscription_plan, u.cluster_label,
                   mc.churn_risk_score, mc.churn_risk_band,
                   geo.country_name
            FROM ml_churn_scores mc
            JOIN dim_user    u   ON u.user_key    = mc.user_key
            JOIN dim_geography geo ON geo.geography_key = u.geography_key
            WHERE mc.churn_risk_band = 'high'
            ORDER BY mc.churn_risk_score DESC
            LIMIT 20
        """)
        st.dataframe(df, use_container_width=True)

    with tab4:
        st.subheader("Track Recommender (SVD Collaborative Filtering)")
        st.markdown("Get personalized track recommendations for any user")

        user_ids = run_query(
            "SELECT user_key, display_name FROM dim_user LIMIT 100"
        )
        selected_user = st.selectbox(
            "Select a user",
            options=user_ids["user_key"].tolist(),
            format_func=lambda k: f"{user_ids[user_ids['user_key']==k]['display_name'].iloc[0]} (ID: {k})"
        )

        if st.button("Get Recommendations"):
            try:
                user_factors  = np.load(MODEL_DIR / "model4_user_factors.npy")
                track_factors = np.load(MODEL_DIR / "model4_track_factors.npy")
                user_ids_arr  = np.load(MODEL_DIR / "model4_user_ids.npy")
                track_ids_arr = np.load(MODEL_DIR / "model4_track_ids.npy")

                user_idx_map  = {u: i for i, u in enumerate(user_ids_arr)}

                if selected_user in user_idx_map:
                    u_vec  = user_factors[user_idx_map[selected_user]]
                    scores = track_factors @ u_vec
                    top_idx = np.argsort(scores)[::-1][:10]
                    top_tracks = track_ids_arr[top_idx]
                    top_scores = scores[top_idx]

                    ids_str = ",".join(str(t) for t in top_tracks)
                    df_rec = run_query_uncached(f"""
                        SELECT t.track_key, t.track_title, a.artist_name,
                               t.danceability, t.energy, t.valence, t.popularity_score
                        FROM dim_track t
                        JOIN dim_artist a ON a.artist_surrogate_key = t.artist_surrogate_key
                                          AND a.is_current = 1
                        WHERE t.track_key IN ({ids_str})
                    """)
                    score_df = pd.DataFrame({"track_key": top_tracks, "rec_score": top_scores})
                    df_rec = df_rec.merge(score_df, on="track_key")
                    df_rec = df_rec.sort_values("rec_score", ascending=False)

                    st.markdown("#### Recommended Tracks")
                    st.dataframe(df_rec[["track_title","artist_name","danceability",
                                        "energy","valence","popularity_score","rec_score"]],
                                 use_container_width=True)
                else:
                    st.warning("User not found in recommendation model.")
            except Exception as e:
                st.error(f"Error loading model: {e}")


# ══════════════════════════════════════════════════════════════
# PAGE 3: Search & Analytics
# ══════════════════════════════════════════════════════════════
elif "🔍 Search & Analytics" in page:
    st.title("🔍 Search & Analytics")
    st.markdown("---")

    search_type = st.radio("Search for:", ["Track", "Artist", "User"], horizontal=True)

    if search_type == "Track":
        q = st.text_input("Search track title...")
        if q:
            df = run_query_uncached(f"""
                SELECT t.track_title, a.artist_name, al.album_title,
                       t.popularity_score, t.danceability, t.energy,
                       t.valence, t.tempo, t.duration_ms,
                       COUNT(fs.stream_key) as total_streams
                FROM dim_track t
                JOIN dim_artist a  ON a.artist_surrogate_key = t.artist_surrogate_key AND a.is_current=1
                JOIN dim_album  al ON al.album_key = t.album_key
                LEFT JOIN fact_streams fs ON fs.track_key = t.track_key
                WHERE t.track_title LIKE '%{q}%'
                GROUP BY t.track_key
                ORDER BY total_streams DESC
                LIMIT 20
            """)
            st.dataframe(df, use_container_width=True)

            if not df.empty:
                fig = px.scatter(df, x="energy", y="danceability",
                                 size="total_streams", color="valence",
                                 hover_name="track_title",
                                 color_continuous_scale=[[0,"#0f7a35"],[1,"#1db954"]],
                                 title="Search Results — Energy vs Danceability")
                fig.update_layout(**THEME, height=400)
                st.plotly_chart(fig, use_container_width=True)

    elif search_type == "Artist":
        q = st.text_input("Search artist name...")
        if q:
            df = run_query_uncached(f"""
                SELECT a.artist_name, g.genre_name, l.label_name,
                       a.monthly_listeners, a.followers, a.popularity_score,
                       a.bio, COUNT(fs.stream_key) as total_streams
                FROM dim_artist a
                JOIN dim_genre g ON g.genre_key = a.genre_key
                JOIN dim_label l ON l.label_key = a.label_key
                LEFT JOIN fact_streams fs ON fs.artist_surrogate_key = a.artist_surrogate_key
                WHERE a.artist_name LIKE '%{q}%' AND a.is_current=1
                GROUP BY a.artist_surrogate_key
                ORDER BY total_streams DESC
                LIMIT 10
            """)
            if not df.empty:
                for _, row in df.iterrows():
                    with st.expander(f"🎤 {row['artist_name']} — {row['genre_name']}"):
                        col1, col2, col3 = st.columns(3)
                        col1.metric("Monthly Listeners", f"{row['monthly_listeners']:,}")
                        col2.metric("Total Streams", f"{row['total_streams']:,}")
                        col3.metric("Popularity", row['popularity_score'])
                        if row["bio"]:
                            st.markdown(f"**Bio:** {row['bio']}")
                        else:
                            st.info("No bio yet — use AI Assistant to generate one!")

    elif search_type == "User":
        q = st.text_input("Search username...")
        if q:
            df = run_query_uncached(f"""
                SELECT u.display_name, u.subscription_plan, u.age_bucket,
                       u.cluster_label, u.churn_risk_score,
                       geo.country_name, COUNT(fs.stream_key) as total_streams
                FROM dim_user u
                JOIN dim_geography geo ON geo.geography_key = u.geography_key
                LEFT JOIN fact_streams fs ON fs.user_key = u.user_key
                WHERE u.display_name LIKE '%{q}%'
                GROUP BY u.user_key
                ORDER BY total_streams DESC
                LIMIT 10
            """)
            st.dataframe(df, use_container_width=True)


# ══════════════════════════════════════════════════════════════
# PAGE 4: AI Assistant (NL-to-SQL + Chatbot)
# ══════════════════════════════════════════════════════════════
elif "💬 AI Assistant" in page:
    st.title("💬 AI Assistant")
    st.markdown("Ask anything about the music data — Claude writes the SQL and returns results.")
    st.markdown("---")

    # Session state
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Example questions
    st.markdown("**Try these:**")
    examples = [
        "Top 5 artists by stream count",
        "Which genres have the highest completion rate?",
        "Show users with high churn risk in the workout_listener segment",
        "What is the average danceability by genre?",
        "Which platform has the most streams?",
    ]
    cols = st.columns(3)
    for i, ex in enumerate(examples):
        if cols[i % 3].button(ex, key=ex):
            st.session_state.pending = ex

    st.markdown("---")

    # Display chat history
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            st.markdown(f'<div class="chat-user">🧑 {msg["content"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="chat-bot">🤖 {msg["content"]}</div>', unsafe_allow_html=True)
            if "df" in msg and msg["df"] is not None:
                st.dataframe(msg["df"], use_container_width=True)
                if "sql" in msg:
                    with st.expander("View SQL"):
                        st.code(msg["sql"], language="sql")

    # Input
    question = st.chat_input("Ask about the music data...")
    if hasattr(st.session_state, "pending"):
        question = st.session_state.pending
        del st.session_state.pending

    if question:
        st.session_state.messages.append({"role": "user", "content": question})

        with st.spinner("Claude is thinking..."):
            try:
                from genai.genai_features import nl_to_sql
                sql = nl_to_sql(question)
                df  = run_query_uncached(sql)
                response = f"Found **{len(df):,} rows**."
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response,
                    "df": df,
                    "sql": sql
                })
            except Exception as e:
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Error: {str(e)[:200]}",
                    "df": None
                })
        st.rerun()


# ══════════════════════════════════════════════════════════════
# PAGE 5: Playlist Describer
# ══════════════════════════════════════════════════════════════
elif "🎼 Playlist Describer" in page:
    st.title("🎼 Playlist Describer")
    st.markdown("Select tracks and Claude generates an editorial description.")
    st.markdown("---")

    # Search tracks to add
    search = st.text_input("Search tracks to add to playlist...")
    if search:
        df_search = run_query_uncached(f"""
            SELECT t.track_key, t.track_title, a.artist_name, t.popularity_score
            FROM dim_track t
            JOIN dim_artist a ON a.artist_surrogate_key = t.artist_surrogate_key AND a.is_current=1
            WHERE t.track_title LIKE '%{search}%'
            LIMIT 10
        """)
        if not df_search.empty:
            st.dataframe(df_search, use_container_width=True)
            selected = st.multiselect(
                "Add to playlist",
                options=df_search["track_key"].tolist(),
                format_func=lambda k: df_search[df_search["track_key"]==k]["track_title"].iloc[0]
            )
            if "playlist_tracks" not in st.session_state:
                st.session_state.playlist_tracks = []
            if selected:
                st.session_state.playlist_tracks.extend(selected)
                st.session_state.playlist_tracks = list(set(st.session_state.playlist_tracks))

    # Or use top streamed tracks
    if st.button("Load Top 10 Streamed Tracks"):
        df_top = run_query("""
            SELECT track_key FROM fact_streams
            GROUP BY track_key ORDER BY COUNT(*) DESC LIMIT 10
        """)
        st.session_state.playlist_tracks = df_top["track_key"].tolist()

    # Show current playlist
    if "playlist_tracks" in st.session_state and st.session_state.playlist_tracks:
        ids = ",".join(str(k) for k in st.session_state.playlist_tracks)
        df_pl = run_query_uncached(f"""
            SELECT t.track_title, a.artist_name, t.danceability, t.energy, t.valence
            FROM dim_track t
            JOIN dim_artist a ON a.artist_surrogate_key = t.artist_surrogate_key AND a.is_current=1
            WHERE t.track_key IN ({ids})
        """)
        st.markdown(f"**Current Playlist ({len(df_pl)} tracks):**")
        st.dataframe(df_pl, use_container_width=True)

        playlist_name = st.text_input("Playlist name", "My Playlist")

        if st.button("✨ Generate Description"):
            with st.spinner("Claude is writing your description..."):
                try:
                    from genai.genai_features import generate_playlist_description
                    desc = generate_playlist_description(
                        st.session_state.playlist_tracks, playlist_name
                    )
                    st.markdown("---")
                    st.markdown("### Generated Description")
                    st.markdown(f"""
<div style="background:#1a1a1a; border-left:3px solid #1db954;
            padding:1.5rem; border-radius:0 8px 8px 0;
            font-size:1.1rem; line-height:1.7; color:#e0e0e0;">
{desc}
</div>""", unsafe_allow_html=True)
                except Exception as e:
                    st.error(f"Error: {e}")

        if st.button("Clear Playlist"):
            st.session_state.playlist_tracks = []
            st.rerun()