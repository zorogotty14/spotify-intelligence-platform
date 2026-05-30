"""
Spotify Intelligence Platform — Full Local Pipeline
Bronze JSON → Silver Parquet → Gold SQLite
"""

import json
import sqlite3
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, date

# ── Config ────────────────────────────────────────────────────
BRONZE  = Path("data/bronze")
SILVER  = Path("data/silver_local")
GOLD_DB = Path("data/gold/spotify_gold.db")

GOLD_DB.parent.mkdir(parents=True, exist_ok=True)
SILVER.mkdir(parents=True, exist_ok=True)

TODAY = datetime.now().strftime("%Y-%m-%d")

print("=" * 60)
print("  Spotify Intelligence — Local Pipeline")
print(f"  Run: {TODAY}")
print("=" * 60)


# ══════════════════════════════════════════════════════════════
# PHASE 1: BRONZE → SILVER
# ══════════════════════════════════════════════════════════════

def read_bronze(entity):
    path = BRONZE / entity
    files = sorted(path.rglob("*.json"))
    dfs = []
    for f in files:
        with open(f) as fp:
            data = json.load(fp)
        dfs.append(pd.DataFrame(data))
    df = pd.concat(dfs, ignore_index=True)
    print(f"  Read {len(df):>7,} {entity} from bronze")
    return df

def clip(df, col):
    return df.assign(**{col: df[col].clip(0.0, 1.0)})

print("\n── Phase 1: Bronze → Silver ─────────────────────────────")

# Artists
df_artists = read_bronze("artists")
df_artists = df_artists.rename(columns={"name": "artist_name", "label": "artist_label"})
df_artists["bio"] = None
df_artists["created_at"] = pd.to_datetime(df_artists["created_at"], errors="coerce")
df_artists["updated_at"] = pd.to_datetime(df_artists["updated_at"], errors="coerce")
df_artists = df_artists.drop_duplicates("artist_id").dropna(subset=["artist_id","artist_name"])
df_artists["genre"] = df_artists["genre"].str.lower().str.strip()
df_artists["country_code"] = df_artists["country_code"].str.upper().str.strip()
df_artists.to_parquet(SILVER / "artists.parquet", index=False)
print(f"  Saved {len(df_artists):>7,} artists → silver")

# Albums
df_albums = read_bronze("albums")
df_albums = df_albums.rename(columns={"title": "album_title", "label": "album_label"})
df_albums["created_at"] = pd.to_datetime(df_albums["created_at"], errors="coerce")
df_albums["updated_at"] = pd.to_datetime(df_albums["updated_at"], errors="coerce")
df_albums["explicit"] = df_albums["explicit"].astype(int)
df_albums = df_albums.drop_duplicates("album_id").dropna(subset=["album_id","artist_id"])
df_albums.to_parquet(SILVER / "albums.parquet", index=False)
print(f"  Saved {len(df_albums):>7,} albums → silver")

# Tracks
df_tracks = read_bronze("tracks")
df_tracks = df_tracks.rename(columns={
    "title": "track_title",
    "key":   "musical_key",
    "mode":  "musical_mode"
})
for col in ["danceability","energy","valence","acousticness","instrumentalness","liveness","speechiness"]:
    df_tracks = clip(df_tracks, col)
df_tracks["explicit"] = df_tracks["explicit"].astype(int)
df_tracks["created_at"] = pd.to_datetime(df_tracks["created_at"], errors="coerce")
df_tracks["updated_at"] = pd.to_datetime(df_tracks["updated_at"], errors="coerce")
df_tracks = df_tracks.drop_duplicates("track_id").dropna(subset=["track_id","album_id","artist_id"])
df_tracks.to_parquet(SILVER / "tracks.parquet", index=False)
print(f"  Saved {len(df_tracks):>7,} tracks → silver")

# Users
df_users = read_bronze("users")
df_users["created_at"] = pd.to_datetime(df_users["created_at"], errors="coerce")
df_users["updated_at"] = pd.to_datetime(df_users["updated_at"], errors="coerce")
df_users["country_code"] = df_users["country_code"].str.upper().str.strip()
df_users = df_users.drop_duplicates("user_id").dropna(subset=["user_id"])
df_users = df_users.drop(columns=["preferred_genres","cluster_label","churn_risk_score"], errors="ignore")
df_users.to_parquet(SILVER / "users.parquet", index=False)
print(f"  Saved {len(df_users):>7,} users → silver")

# Streams
df_streams = read_bronze("streams")
df_streams["listened_at"] = pd.to_datetime(df_streams["listened_at"], errors="coerce")
df_streams["completion_pct"] = df_streams["completion_pct"].clip(0.0, 1.0)
df_streams["listened_ms"] = df_streams["listened_ms"].clip(lower=0)
df_streams["skipped"] = df_streams["skipped"].astype(int)
df_streams = df_streams.rename(columns={
    "day":   "stream_day",
    "hour":  "stream_hour",
    "year":  "stream_year",
    "month": "stream_month"
})
df_streams = df_streams.drop_duplicates("stream_id").dropna(subset=["stream_id","user_id","track_id"])
df_streams.to_parquet(SILVER / "streams.parquet", index=False)
print(f"  Saved {len(df_streams):>7,} streams → silver")

# Geography
df_geo = read_bronze("geography")
df_geo.to_parquet(SILVER / "geography.parquet", index=False)
print(f"  Saved {len(df_geo):>7,} geography → silver")

print("\n✓ Silver layer complete")


# ══════════════════════════════════════════════════════════════
# PHASE 2: SILVER → GOLD (SQLite)
# ══════════════════════════════════════════════════════════════

print("\n── Phase 2: Silver → Gold (SQLite) ─────────────────────")

conn = sqlite3.connect(GOLD_DB)
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA foreign_keys=ON")

# Create Gold schema
conn.executescript("""
-- Lookup tables
CREATE TABLE IF NOT EXISTS dim_genre_category (
    genre_category_key  INTEGER PRIMARY KEY,
    genre_category_code TEXT NOT NULL,
    genre_category_name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_genre (
    genre_key          INTEGER PRIMARY KEY,
    genre_category_key INTEGER NOT NULL,
    genre_code         TEXT NOT NULL,
    genre_name         TEXT NOT NULL,
    is_mainstream      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS dim_label_group (
    label_group_key  INTEGER PRIMARY KEY,
    label_group_code TEXT NOT NULL,
    label_group_name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_label (
    label_key       INTEGER PRIMARY KEY,
    label_group_key INTEGER NOT NULL,
    label_code      TEXT NOT NULL,
    label_name      TEXT NOT NULL,
    label_type      TEXT
);
CREATE TABLE IF NOT EXISTS dim_date (
    date_key     INTEGER PRIMARY KEY,
    full_date    TEXT NOT NULL,
    year         INTEGER NOT NULL,
    quarter      INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    day_of_month INTEGER NOT NULL,
    day_of_week  INTEGER NOT NULL,
    day_name     TEXT NOT NULL,
    is_weekend   INTEGER NOT NULL,
    week_of_year INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_geography (
    geography_key INTEGER PRIMARY KEY,
    country_code  TEXT NOT NULL,
    country_name  TEXT NOT NULL,
    region        TEXT NOT NULL
);
-- SCD2 dim_artist
CREATE TABLE IF NOT EXISTS dim_artist (
    artist_surrogate_key INTEGER PRIMARY KEY,
    artist_id            TEXT NOT NULL,
    genre_key            INTEGER NOT NULL,
    label_key            INTEGER NOT NULL,
    artist_name          TEXT NOT NULL,
    country_code         TEXT,
    monthly_listeners    INTEGER,
    followers            INTEGER,
    popularity_score     INTEGER,
    bio                  TEXT,
    effective_from       TEXT NOT NULL,
    effective_to         TEXT,
    is_current           INTEGER NOT NULL DEFAULT 1,
    created_at           TEXT,
    updated_at           TEXT
);
CREATE TABLE IF NOT EXISTS dim_album (
    album_key            INTEGER PRIMARY KEY,
    album_id             TEXT NOT NULL,
    artist_surrogate_key INTEGER NOT NULL,
    label_key            INTEGER NOT NULL,
    album_title          TEXT NOT NULL,
    album_type           TEXT,
    release_date         TEXT,
    total_tracks         INTEGER,
    explicit             INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS dim_track (
    track_key            INTEGER PRIMARY KEY,
    track_id             TEXT NOT NULL,
    album_key            INTEGER NOT NULL,
    artist_surrogate_key INTEGER NOT NULL,
    track_title          TEXT NOT NULL,
    track_number         INTEGER,
    duration_ms          INTEGER,
    explicit             INTEGER NOT NULL DEFAULT 0,
    isrc                 TEXT,
    danceability         REAL,
    energy               REAL,
    valence              REAL,
    tempo                REAL,
    acousticness         REAL,
    instrumentalness     REAL,
    liveness             REAL,
    loudness             REAL,
    speechiness          REAL,
    musical_key          INTEGER,
    musical_mode         INTEGER,
    time_signature       INTEGER,
    popularity_score     INTEGER
);
CREATE TABLE IF NOT EXISTS dim_user (
    user_key             INTEGER PRIMARY KEY,
    user_id              TEXT NOT NULL,
    geography_key        INTEGER NOT NULL,
    display_name         TEXT,
    subscription_plan    TEXT,
    age_bucket           TEXT,
    cluster_label        TEXT,
    churn_risk_score     REAL,
    account_created_date TEXT,
    is_active            INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS fact_streams (
    stream_key           INTEGER PRIMARY KEY,
    stream_id            TEXT NOT NULL,
    track_key            INTEGER NOT NULL,
    artist_surrogate_key INTEGER NOT NULL,
    album_key            INTEGER NOT NULL,
    user_key             INTEGER NOT NULL,
    geography_key        INTEGER NOT NULL,
    date_key             INTEGER NOT NULL,
    listened_at          TEXT NOT NULL,
    hour_of_day          INTEGER NOT NULL,
    listened_ms          INTEGER NOT NULL,
    completion_pct       REAL NOT NULL,
    skipped              INTEGER NOT NULL DEFAULT 0,
    platform             TEXT,
    listen_mode          TEXT,
    context_type         TEXT,
    stream_year          INTEGER NOT NULL,
    stream_month         INTEGER NOT NULL,
    loaded_at            TEXT
);
CREATE TABLE IF NOT EXISTS ml_churn_scores (
    user_key         INTEGER NOT NULL,
    score_date       TEXT NOT NULL,
    churn_risk_score REAL NOT NULL,
    churn_risk_band  TEXT NOT NULL,
    model_version    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ml_popularity_predictions (
    track_key          INTEGER NOT NULL,
    prediction_date    TEXT NOT NULL,
    predicted_quartile INTEGER NOT NULL,
    model_version      TEXT NOT NULL
);
""")
conn.commit()

# ── Load lookup tables ────────────────────────────────────────

# Genre categories
cats = df_artists[["genre_category"]].drop_duplicates().reset_index(drop=True)
cats["genre_category_key"] = range(1, len(cats)+1)
cats["genre_category_code"] = cats["genre_category"]
cats["genre_category_name"] = cats["genre_category"]
conn.execute("DELETE FROM dim_genre_category")
cats[["genre_category_key","genre_category_code","genre_category_name"]].to_sql(
    "dim_genre_category", conn, if_exists="append", index=False)

# Genres
genres = df_artists[["genre","genre_category"]].drop_duplicates().reset_index(drop=True)
genres["genre_key"] = range(1, len(genres)+1)
genres = genres.merge(cats[["genre_category","genre_category_key"]], on="genre_category")
genres["genre_code"] = genres["genre"]
genres["genre_name"] = genres["genre"]
genres["is_mainstream"] = genres["genre"].isin(["pop","hip-hop","rock"]).astype(int)
conn.execute("DELETE FROM dim_genre")
genres[["genre_key","genre_category_key","genre_code","genre_name","is_mainstream"]].to_sql(
    "dim_genre", conn, if_exists="append", index=False)

# Label groups
lgrps = df_artists[["label_group"]].drop_duplicates().reset_index(drop=True)
lgrps["label_group_key"] = range(1, len(lgrps)+1)
lgrps["label_group_code"] = lgrps["label_group"]
lgrps["label_group_name"] = lgrps["label_group"]
conn.execute("DELETE FROM dim_label_group")
lgrps[["label_group_key","label_group_code","label_group_name"]].to_sql(
    "dim_label_group", conn, if_exists="append", index=False)

# Labels
lbls = df_artists[["artist_label","label_group"]].drop_duplicates().reset_index(drop=True)
lbls["label_key"] = range(1, len(lbls)+1)
lbls = lbls.merge(lgrps[["label_group","label_group_key"]], on="label_group")
lbls["label_code"] = lbls["artist_label"]
lbls["label_name"] = lbls["artist_label"]
lbls["label_type"] = lbls["artist_label"].apply(
    lambda x: "major" if x in ["Universal Music Group","Sony Music Entertainment","Warner Music Group"]
    else "indie"
)
conn.execute("DELETE FROM dim_label")
lbls[["label_key","label_group_key","label_code","label_name","label_type"]].to_sql(
    "dim_label", conn, if_exists="append", index=False)

# Geography
geo_map = {"US":1,"GB":2,"DE":3,"BR":4,"JP":5,"AU":6,"FR":7,"CA":8}
df_geo_gold = df_geo.copy()
df_geo_gold["geography_key"] = df_geo_gold["country_code"].map(geo_map)
conn.execute("DELETE FROM dim_geography")
df_geo_gold[["geography_key","country_code","country_name","region"]].to_sql(
    "dim_geography", conn, if_exists="append", index=False)

# Date spine
dates = pd.date_range("2022-01-01", "2025-12-31", freq="D")
date_rows = [{
    "date_key":     int(d.strftime("%Y%m%d")),
    "full_date":    str(d.date()),
    "year":         d.year,
    "quarter":      d.quarter,
    "month":        d.month,
    "month_name":   d.strftime("%B"),
    "day_of_month": d.day,
    "day_of_week":  d.dayofweek + 1,
    "day_name":     d.strftime("%A"),
    "is_weekend":   int(d.dayofweek >= 5),
    "week_of_year": int(d.strftime("%W"))
} for d in dates]
conn.execute("DELETE FROM dim_date")
pd.DataFrame(date_rows).to_sql("dim_date", conn, if_exists="append", index=False)

print("  ✓ Lookup tables loaded (genre, label, geography, date)")

# ── dim_artist (SCD2) ─────────────────────────────────────────
now = datetime.utcnow().isoformat()
df_a = df_artists.merge(genres[["genre","genre_key"]], on="genre", how="left")
df_a = df_a.merge(lbls[["artist_label","label_key"]], on="artist_label", how="left")
df_a["artist_surrogate_key"] = range(1, len(df_a)+1)
df_a["effective_from"] = now
df_a["effective_to"]   = None
df_a["is_current"]     = 1
df_a["created_at"]     = df_a["created_at"].astype(str)
df_a["updated_at"]     = df_a["updated_at"].astype(str)

conn.execute("DELETE FROM dim_artist")
df_a[[
    "artist_surrogate_key","artist_id","genre_key","label_key",
    "artist_name","country_code","monthly_listeners","followers",
    "popularity_score","bio","effective_from","effective_to",
    "is_current","created_at","updated_at"
]].to_sql("dim_artist", conn, if_exists="append", index=False)
print(f"  ✓ dim_artist: {len(df_a):,} rows (SCD2)")

# ── dim_album ─────────────────────────────────────────────────
artist_map = df_a[["artist_id","artist_surrogate_key"]].copy()
df_al = df_albums.merge(artist_map, on="artist_id", how="left")
df_al = df_al.merge(lbls[["artist_label","label_key"]].rename(
    columns={"artist_label":"album_label"}), on="album_label", how="left")
df_al["album_key"] = range(1, len(df_al)+1)

conn.execute("DELETE FROM dim_album")
df_al[[
    "album_key","album_id","artist_surrogate_key","label_key",
    "album_title","album_type","release_date","total_tracks","explicit"
]].to_sql("dim_album", conn, if_exists="append", index=False)
print(f"  ✓ dim_album: {len(df_al):,} rows")

# ── dim_track ─────────────────────────────────────────────────
album_map = df_al[["album_id","album_key","artist_surrogate_key"]].copy()
df_t = df_tracks.merge(album_map, on="album_id", how="left")
df_t["track_key"] = range(1, len(df_t)+1)
df_t["created_at"] = df_t["created_at"].astype(str)
df_t["updated_at"] = df_t["updated_at"].astype(str)

conn.execute("DELETE FROM dim_track")
df_t[[
    "track_key","track_id","album_key","artist_surrogate_key",
    "track_title","track_number","duration_ms","explicit","isrc",
    "danceability","energy","valence","tempo","acousticness",
    "instrumentalness","liveness","loudness","speechiness",
    "musical_key","musical_mode","time_signature","popularity_score"
]].to_sql("dim_track", conn, if_exists="append", index=False)
print(f"  ✓ dim_track: {len(df_t):,} rows")

# ── dim_user ─────────────────────────────────────────────────
df_u = df_users.copy()
df_u["user_key"]      = range(1, len(df_u)+1)
df_u["geography_key"] = df_u["country_code"].map(geo_map).fillna(1).astype(int)
df_u["account_created_date"] = df_u["created_at"].dt.date.astype(str)
df_u["is_active"]     = 1
df_u["cluster_label"] = None
df_u["churn_risk_score"] = None

conn.execute("DELETE FROM dim_user")
df_u[[
    "user_key","user_id","geography_key","display_name",
    "subscription_plan","age_bucket","cluster_label",
    "churn_risk_score","account_created_date","is_active"
]].to_sql("dim_user", conn, if_exists="append", index=False)
print(f"  ✓ dim_user: {len(df_u):,} rows")

# ── fact_streams ──────────────────────────────────────────────
track_map = df_t[["track_id","track_key","artist_surrogate_key","album_key"]].copy()
user_map  = df_u[["user_id","user_key","geography_key"]].copy()

df_s = df_streams.merge(track_map, on="track_id", how="left")
df_s = df_s.merge(user_map, on="user_id", how="left")
df_s = df_s.dropna(subset=["track_key","user_key"])
df_s["track_key"]            = df_s["track_key"].astype(int)
df_s["user_key"]             = df_s["user_key"].astype(int)
df_s["artist_surrogate_key"] = df_s["artist_surrogate_key"].astype(int)
df_s["album_key"]            = df_s["album_key"].astype(int)
df_s["geography_key"]        = df_s["geography_key"].astype(int)
df_s["date_key"]             = df_s["listened_at"].dt.strftime("%Y%m%d").astype(int)
df_s["hour_of_day"]          = df_s["listened_at"].dt.hour
df_s["stream_key"]           = range(1, len(df_s)+1)
df_s["loaded_at"]            = now
df_s["listened_at"]          = df_s["listened_at"].astype(str)

conn.execute("DELETE FROM fact_streams")
df_s[[
    "stream_key","stream_id","track_key","artist_surrogate_key",
    "album_key","user_key","geography_key","date_key",
    "listened_at","hour_of_day","listened_ms","completion_pct",
    "skipped","platform","listen_mode","context_type",
    "stream_year","stream_month","loaded_at"
]].to_sql("fact_streams", conn, if_exists="append", index=False)
print(f"  ✓ fact_streams: {len(df_s):,} rows")

conn.close()

# ── Summary ───────────────────────────────────────────────────
print(f"\n{'='*60}")
print("  Pipeline Complete!")
print(f"  Silver : {SILVER.resolve()}")
print(f"  Gold DB: {GOLD_DB.resolve()}")
print(f"\n  Row counts:")
conn = sqlite3.connect(GOLD_DB)
for tbl in ["dim_genre_category","dim_genre","dim_label_group","dim_label",
            "dim_geography","dim_date","dim_artist","dim_album",
            "dim_track","dim_user","fact_streams"]:
    n = pd.read_sql(f"SELECT COUNT(*) as n FROM {tbl}", conn).iloc[0]["n"]
    print(f"  {tbl:<30}: {n:>8,}")
conn.close()
print(f"{'='*60}")