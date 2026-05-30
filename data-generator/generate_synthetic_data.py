"""
Spotify Intelligence Platform
Synthetic Data Generator
Generates: artists, albums, tracks, users, streams, geography
Output: ./data/bronze/{entity}/{date}/*.json
"""

import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
from faker import Faker

fake = Faker()
random.seed(42)
np.random.seed(42)

# ── Config ────────────────────────────────────────────────────
OUTPUT_DIR = Path("./data/bronze")
N_ARTISTS  = 200
N_ALBUMS   = 500
N_TRACKS   = 2000
N_USERS    = 3000
N_STREAMS  = 50000
DATE_START = datetime(2023, 1, 1)
DATE_END   = datetime(2024, 12, 31)

GENRES = [
    "pop", "hip-hop", "rock", "electronic", "r&b",
    "country", "jazz", "classical", "indie", "metal"
]

GENRE_CATEGORIES = {
    "pop": "mainstream", "hip-hop": "urban", "rock": "rock_family",
    "electronic": "electronic_dance", "r&b": "urban", "country": "roots",
    "jazz": "jazz_classical", "classical": "jazz_classical",
    "indie": "alternative_indie", "metal": "rock_family"
}

LABELS = [
    "Universal Music Group", "Sony Music Entertainment",
    "Warner Music Group", "Atlantic Records", "Indie Artist"
]

LABEL_GROUPS = {
    "Universal Music Group":   "Universal Music Group",
    "Sony Music Entertainment":"Sony Music Group",
    "Warner Music Group":      "Warner Music Group",
    "Atlantic Records":        "Warner Music Group",
    "Indie Artist":            "Independent"
}

COUNTRIES = [
    ("US", "United States",  "North America"),
    ("GB", "United Kingdom", "Europe"),
    ("DE", "Germany",        "Europe"),
    ("BR", "Brazil",         "South America"),
    ("JP", "Japan",          "Asia"),
    ("AU", "Australia",      "Oceania"),
    ("FR", "France",         "Europe"),
    ("CA", "Canada",         "North America"),
]

PLATFORMS    = ["ios", "android", "web", "desktop"]
LISTEN_MODES = ["online", "offline"]


# ── Helpers ───────────────────────────────────────────────────
def random_date(start=DATE_START, end=DATE_END):
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))

def random_date_str(start=DATE_START, end=DATE_END):
    return random_date(start, end).strftime("%Y-%m-%dT%H:%M:%SZ")

def save_json(data, entity, batch_size=10000):
    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = OUTPUT_DIR / entity / today
    out_dir.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(data), batch_size):
        batch = data[i:i + batch_size]
        filename = out_dir / f"{entity}_{i // batch_size:04d}.json"
        with open(filename, "w") as f:
            json.dump(batch, f, indent=2)
    print(f"  Saved {len(data):,} {entity} → {out_dir}")


# ── Generators ────────────────────────────────────────────────
def generate_artists():
    artists = []
    for _ in range(N_ARTISTS):
        genre = random.choice(GENRES)
        label = random.choice(LABELS)
        artists.append({
            "artist_id":        f"artist_{uuid.uuid4().hex[:12]}",
            "name":             fake.last_name() + " " + random.choice(["Band", "Project", "Collective"]),
            "genre":            genre,
            "genre_category":   GENRE_CATEGORIES[genre],
            "label":            label,
            "label_group":      LABEL_GROUPS[label],
            "country_code":     random.choice(COUNTRIES)[0],
            "monthly_listeners":random.randint(1000, 10000000),
            "followers":        random.randint(500, 5000000),
            "popularity_score": random.randint(1, 100),
            "bio":              None,
            "created_at":       random_date_str(),
            "updated_at":       random_date_str(),
        })
    print(f"  Generated {len(artists):,} artists")
    return artists

def generate_albums(artists):
    albums = []
    for _ in range(N_ALBUMS):
        artist = random.choice(artists)
        release = random_date(DATE_START - timedelta(days=1825), DATE_END)
        albums.append({
            "album_id":    f"album_{uuid.uuid4().hex[:12]}",
            "title":       fake.catch_phrase(),
            "artist_id":   artist["artist_id"],
            "label":       artist["label"],
            "label_group": artist["label_group"],
            "album_type":  random.choices(["album","single","ep"], weights=[0.4,0.4,0.2])[0],
            "total_tracks":random.randint(1, 16),
            "release_date":release.strftime("%Y-%m-%d"),
            "explicit":    random.random() < 0.3,
            "created_at":  release.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "updated_at":  random_date_str(),
        })
    print(f"  Generated {len(albums):,} albums")
    return albums

def generate_tracks(albums, artists):
    artist_map = {a["artist_id"]: a for a in artists}
    tracks = []
    for _ in range(N_TRACKS):
        album  = random.choice(albums)
        artist = artist_map[album["artist_id"]]
        is_calm      = artist["genre"] in ["jazz", "classical"]
        is_electronic= artist["genre"] in ["electronic", "pop"]
        tracks.append({
            "track_id":         f"track_{uuid.uuid4().hex[:12]}",
            "title":            fake.bs().title(),
            "album_id":         album["album_id"],
            "artist_id":        album["artist_id"],
            "track_number":     random.randint(1, album["total_tracks"]),
            "duration_ms":      random.randint(90000, 420000),
            "explicit":         random.random() < 0.25,
            "isrc":             f"US{fake.lexify('???').upper()}{random.randint(10,99)}{random.randint(100000,999999)}",
            "danceability":     round(np.clip(np.random.normal(0.65 if is_electronic else 0.45, 0.15), 0, 1), 4),
            "energy":           round(np.clip(np.random.normal(0.3 if is_calm else 0.7, 0.2), 0, 1), 4),
            "valence":          round(np.clip(np.random.normal(0.5, 0.25), 0, 1), 4),
            "tempo":            round(np.clip(np.random.normal(128 if is_electronic else 100, 25), 50, 210), 2),
            "acousticness":     round(np.clip(np.random.normal(0.7 if is_calm else 0.2, 0.2), 0, 1), 4),
            "instrumentalness": round(np.clip(np.random.normal(0.05, 0.1), 0, 1), 4),
            "liveness":         round(np.clip(np.random.normal(0.15, 0.1), 0, 1), 4),
            "loudness":         round(np.clip(np.random.normal(-8 if is_calm else -5, 3), -60, 0), 2),
            "speechiness":      round(np.clip(np.random.normal(0.3 if artist["genre"] == "hip-hop" else 0.05, 0.1), 0, 1), 4),
            "key":              random.randint(0, 11),
            "mode":             random.randint(0, 1),
            "time_signature":   random.choices([3, 4], weights=[0.15, 0.85])[0],
            "popularity_score": random.randint(0, 100),
            "created_at":       album["release_date"] + "T00:00:00Z",
            "updated_at":       random_date_str(),
        })
    print(f"  Generated {len(tracks):,} tracks")
    return tracks

def generate_users():
    users = []
    for _ in range(N_USERS):
        country = random.choice(COUNTRIES)
        users.append({
            "user_id":           f"user_{uuid.uuid4().hex[:12]}",
            "display_name":      fake.user_name(),
            "country_code":      country[0],
            "country_name":      country[1],
            "region":            country[2],
            "subscription_plan": random.choices(["free","premium","family","student"], weights=[0.45,0.35,0.12,0.08])[0],
            "preferred_genres":  random.sample(GENRES, k=random.randint(2, 4)),
            "age_bucket":        random.choices(["13-17","18-24","25-34","35-44","45+"], weights=[0.05,0.25,0.30,0.25,0.15])[0],
            "cluster_label":     None,
            "churn_risk_score":  None,
            "created_at":        random_date_str(),
            "updated_at":        random_date_str(),
        })
    print(f"  Generated {len(users):,} users")
    return users

def generate_streams(users, tracks):
    streams = []
    track_weights = np.array([t["popularity_score"] ** 2 for t in tracks], dtype=float)
    track_weights /= track_weights.sum()
    for i in range(N_STREAMS):
        user   = random.choice(users)
        track  = tracks[np.random.choice(len(tracks), p=track_weights)]
        stream_dt   = random_date()
        listened_ms = random.randint(int(track["duration_ms"] * 0.1), track["duration_ms"])
        streams.append({
            "stream_id":      f"stream_{uuid.uuid4().hex[:16]}",
            "user_id":        user["user_id"],
            "track_id":       track["track_id"],
            "listened_at":    stream_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "listened_ms":    listened_ms,
            "completion_pct": round(listened_ms / track["duration_ms"], 4),
            "skipped":        listened_ms < track["duration_ms"] * 0.3,
            "platform":       random.choice(PLATFORMS),
            "listen_mode":    random.choice(LISTEN_MODES),
            "context_type":   random.choices(["playlist","album","artist","search"], weights=[0.4,0.25,0.2,0.15])[0],
            "country_code":   user["country_code"],
            "year":           stream_dt.year,
            "month":          stream_dt.month,
            "day":            stream_dt.day,
            "hour":           stream_dt.hour,
        })
        if i % 10000 == 0 and i > 0:
            print(f"  ...{i:,} streams generated")
    print(f"  Generated {len(streams):,} streams")
    return streams

def generate_geography():
    return [
        {"country_code": c[0], "country_name": c[1], "region": c[2]}
        for c in COUNTRIES
    ]


# ── Main ──────────────────────────────────────────────────────
def main():
    print("=" * 55)
    print("  Spotify Intelligence — Synthetic Data Generator")
    print("=" * 55)

    print("\n[1/6] Artists...")
    artists = generate_artists()
    save_json(artists, "artists")

    print("\n[2/6] Albums...")
    albums = generate_albums(artists)
    save_json(albums, "albums")

    print("\n[3/6] Tracks...")
    tracks = generate_tracks(albums, artists)
    save_json(tracks, "tracks")

    print("\n[4/6] Users...")
    users = generate_users()
    save_json(users, "users")

    print("\n[5/6] Streams...")
    streams = generate_streams(users, tracks)
    save_json(streams, "streams", batch_size=25000)

    print("\n[6/6] Geography...")
    geo = generate_geography()
    save_json(geo, "geography")

    print("\n" + "=" * 55)
    print("  Done!")
    print(f"  Artists : {len(artists):>8,}")
    print(f"  Albums  : {len(albums):>8,}")
    print(f"  Tracks  : {len(tracks):>8,}")
    print(f"  Users   : {len(users):>8,}")
    print(f"  Streams : {len(streams):>8,}")
    print(f"  Output  : {OUTPUT_DIR.resolve()}")
    print("=" * 55)

if __name__ == "__main__":
    main()