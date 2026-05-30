"""
Spotify Intelligence Platform — Gen AI Layer
=============================================
Feature 1: Playlist Description Generator (GPT-4o)
Feature 2: Artist Bio Enricher (RAG pattern)
Feature 3: Natural Language to SQL (NL-to-SQL)
"""

import os
import sqlite3
import pandas as pd
from pathlib import Path
from openai import OpenAI
import anthropic
from dotenv import load_dotenv

load_dotenv()

DB_PATH = Path("data/gold/spotify_gold.db")

# ── OpenAI Client ─────────────────────────────────────────────
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL  = "claude-sonnet-4-5"

def get_db():
    return sqlite3.connect(DB_PATH)

def query(sql):
    with get_db() as conn:
        return pd.read_sql(sql, conn)


# ══════════════════════════════════════════════════════════════
# FEATURE 1: Playlist Description Generator
# ══════════════════════════════════════════════════════════════

def generate_playlist_description(track_keys: list[int],
                                   playlist_name: str = None) -> str:
    """
    Given a list of track_keys, fetch audio features from Gold DB,
    compute averages, then call GPT-4o to generate a description.
    """
    if not track_keys:
        return "Empty playlist."

    ids = ",".join(str(k) for k in track_keys)
    df  = query(f"""
        SELECT
            t.track_title, a.artist_name,
            t.danceability, t.energy, t.valence,
            t.tempo, t.acousticness, t.speechiness
        FROM dim_track  t
        JOIN dim_artist a ON a.artist_surrogate_key = t.artist_surrogate_key
                          AND a.is_current = 1
        WHERE t.track_key IN ({ids})
    """)

    if df.empty:
        return "No tracks found."

    avg = {
        "danceability": df["danceability"].mean(),
        "energy":       df["energy"].mean(),
        "valence":      df["valence"].mean(),
        "tempo":        df["tempo"].mean(),
        "acousticness": df["acousticness"].mean(),
    }

    energy_desc  = "high-energy" if avg["energy"] > 0.7 else "mellow" if avg["energy"] < 0.35 else "mid-tempo"
    mood_desc    = "uplifting"   if avg["valence"] > 0.65 else "melancholic" if avg["valence"] < 0.35 else "introspective"
    dance_desc   = "highly danceable" if avg["danceability"] > 0.7 else "groove-friendly"
    acoustic     = "acoustic-leaning" if avg["acousticness"] > 0.6 else "production-forward"

    prompt = f"""You are a creative music curator copywriter.
Write a compelling 2-3 sentence playlist description.
Be poetic but specific. Never use the word "playlist".

Playlist name: {playlist_name or "Untitled"}
Tracks: {", ".join(df["track_title"].head(6).tolist())}
Artists: {", ".join(df["artist_name"].unique()[:4].tolist())}
Mood: {mood_desc} | Energy: {energy_desc} | Dance: {dance_desc}
Tempo: {avg["tempo"]:.0f} BPM | Production: {acoustic}

Write the description now:"""

    response = client.messages.create(
        model=MODEL,
        max_tokens=150,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


# ══════════════════════════════════════════════════════════════
# FEATURE 2: Artist Bio Enricher (RAG pattern)
# ══════════════════════════════════════════════════════════════

def enrich_artist_bio(artist_id: str) -> str:
    """
    RAG pattern:
    1. Retrieve artist metadata from Gold DB (the retrieval step)
    2. Generate 3-sentence bio with GPT-4o (the generation step)
    3. Write bio back to dim_artist
    """
    df = query(f"""
        SELECT
            a.artist_id, a.artist_name, a.country_code,
            a.monthly_listeners, a.followers, a.popularity_score,
            g.genre_name, gc.genre_category_name,
            l.label_name,
            COUNT(fs.stream_key)  AS total_streams,
            COUNT(DISTINCT fs.track_key) AS total_tracks
        FROM dim_artist a
        JOIN dim_genre          g  ON g.genre_key           = a.genre_key
        JOIN dim_genre_category gc ON gc.genre_category_key = g.genre_category_key
        JOIN dim_label          l  ON l.label_key           = a.label_key
        LEFT JOIN fact_streams  fs ON fs.artist_surrogate_key = a.artist_surrogate_key
        WHERE a.artist_id = '{artist_id}' AND a.is_current = 1
        GROUP BY a.artist_id, a.artist_name, a.country_code,
                 a.monthly_listeners, a.followers, a.popularity_score,
                 g.genre_name, gc.genre_category_name, l.label_name
    """)

    if df.empty:
        return f"Artist {artist_id} not found."

    row = df.iloc[0]

    # RAG context = warehouse metadata
    context = f"""
Artist: {row['artist_name']}
Genre: {row['genre_name']} ({row['genre_category_name']})
Label: {row['label_name']}
Country: {row['country_code']}
Monthly listeners: {row['monthly_listeners']:,}
Followers: {row['followers']:,}
Popularity score: {row['popularity_score']}/100
Total streams on platform: {row['total_streams']:,}
Number of tracks: {row['total_tracks']}
"""

    prompt = f"""You are a music encyclopedia editor.
Write exactly 3 sentences as an artist biography.
Sentence 1: Introduce the artist and their genre.
Sentence 2: Describe their sonic signature and style.
Sentence 3: Provide cultural context, audience, or influence.
Be specific and engaging. Do not make up facts beyond what is provided.

Artist data:
{context}

Write the biography now:"""

    response = client.messages.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200,
        temperature=0.7,
    )
    bio = response.content[0].text.strip()

    # Write bio back to dim_artist
    with get_db() as conn:
        conn.execute(
            "UPDATE dim_artist SET bio=? WHERE artist_id=? AND is_current=1",
            (bio, artist_id)
        )
        conn.commit()

    return bio


def enrich_all_missing_bios(limit: int = 20) -> int:
    """Batch enrich artists with no bio."""
    artists = query(f"""
        SELECT artist_id, artist_name FROM dim_artist
        WHERE (bio IS NULL OR bio = '') AND is_current = 1
        LIMIT {limit}
    """)

    print(f"  Enriching {len(artists)} artist bios...")
    enriched = 0
    for _, row in artists.iterrows():
        try:
            bio = enrich_artist_bio(row["artist_id"])
            print(f"  ✓ {row['artist_name']}: {bio[:80]}...")
            enriched += 1
        except Exception as e:
            print(f"  ✗ {row['artist_name']}: {e}")

    return enriched


# ══════════════════════════════════════════════════════════════
# FEATURE 3: Natural Language to SQL
# ══════════════════════════════════════════════════════════════

SCHEMA_CONTEXT = """
SQLite database schema:
- dim_track (track_key, track_id, album_key, artist_surrogate_key, track_title,
             duration_ms, danceability, energy, valence, tempo, acousticness,
             instrumentalness, liveness, loudness, speechiness, popularity_score)
- dim_artist (artist_surrogate_key, artist_id, genre_key, label_key, artist_name,
              country_code, monthly_listeners, followers, popularity_score,
              is_current, effective_from, effective_to)
- dim_album (album_key, album_id, artist_surrogate_key, label_key, album_title,
             album_type, release_date, total_tracks)
- dim_user (user_key, user_id, geography_key, display_name, subscription_plan,
            age_bucket, cluster_label, churn_risk_score)
- dim_genre (genre_key, genre_category_key, genre_code, genre_name, is_mainstream)
- dim_genre_category (genre_category_key, genre_category_code, genre_category_name)
- dim_geography (geography_key, country_code, country_name, region)
- dim_date (date_key, full_date, year, quarter, month, month_name,
            day_of_month, day_of_week, is_weekend)
- fact_streams (stream_key, stream_id, track_key, artist_surrogate_key, album_key,
                user_key, geography_key, date_key, listened_at, hour_of_day,
                listened_ms, completion_pct, skipped, platform, listen_mode,
                context_type, stream_year, stream_month)
- ml_churn_scores (user_key, score_date, churn_risk_score, churn_risk_band, model_version)
- ml_popularity_predictions (track_key, prediction_date, predicted_quartile, model_version)

RULES:
- Always filter dim_artist with is_current = 1
- Use LIMIT 20 for top-N queries unless specified
- Only write SELECT statements
- Return only the SQL query, no explanation
"""

def nl_to_sql(question: str) -> str:
    """Convert natural language question to SQL."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=500,
        system=f"You are a SQL expert. {SCHEMA_CONTEXT}",
        messages=[
            {"role": "user", "content": question}
        ],
    )
    sql = response.content[0].text.strip()
    sql = sql.replace("```sql","").replace("```","").strip()
    return sql


def ask(question: str) -> pd.DataFrame:
    """Full pipeline: question → SQL → execute → return DataFrame."""
    sql = nl_to_sql(question)
    print(f"\n  Question: {question}")
    print(f"  SQL: {sql[:200]}...")
    with get_db() as conn:
        return pd.read_sql(sql, conn)


# ── Demo / Test ────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  Spotify Intelligence — Gen AI Features Demo")
    print("=" * 60)

    # Test 1: Playlist description
    print("\n[Feature 1] Playlist Description Generator")
    track_keys = query("SELECT track_key FROM fact_streams GROUP BY track_key ORDER BY COUNT(*) DESC LIMIT 10")["track_key"].tolist()
    desc = generate_playlist_description(track_keys, "Top Hits This Week")
    print(f"\n  Generated description:\n  {desc}")

    # Test 2: Artist bio enrichment (just 3 artists to save API calls)
    print("\n\n[Feature 2] Artist Bio Enricher (RAG)")
    enriched = enrich_all_missing_bios(limit=3)
    print(f"\n  Enriched {enriched} artist bios")

    # Test 3: NL to SQL
    print("\n\n[Feature 3] Natural Language to SQL")
    questions = [
        "Show me the top 5 artists by total stream count",
        "Which user segment has the highest churn risk on average?",
        "What are the most streamed genres this year?",
    ]
    for q in questions:
        try:
            df = ask(q)
            print(f"\n  Result ({len(df)} rows):")
            print(df.to_string(index=False))
        except Exception as e:
            print(f"  Error: {e}")

    print("\n\n" + "=" * 60)
    print("  Gen AI Demo Complete!")
    print("=" * 60)