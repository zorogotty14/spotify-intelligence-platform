"""
Spotify Intelligence Platform — ML Models
==========================================
Model 1: Track Popularity Predictor (XGBoost)
Model 2: User Listening Segmentation (K-Means)
Model 3: Churn Risk Scorer (LightGBM)
Model 4: Next Track Recommender (Collaborative Filtering)
"""

import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

import xgboost as xgb
import lightgbm as lgb
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    classification_report, roc_auc_score,
    confusion_matrix, silhouette_score
)
from sklearn.decomposition import TruncatedSVD
from scipy.sparse import csr_matrix
import shap
import joblib

# ── Config ────────────────────────────────────────────────────
DB_PATH   = Path("data/gold/spotify_gold.db")
MODEL_DIR = Path("ml/models")
PLOT_DIR  = Path("ml/plots")
MODEL_DIR.mkdir(parents=True, exist_ok=True)
PLOT_DIR.mkdir(parents=True, exist_ok=True)
TODAY = datetime.now().strftime("%Y-%m-%d")

def get_db():
    return sqlite3.connect(DB_PATH)

def query(sql):
    with get_db() as conn:
        return pd.read_sql(sql, conn)

def write_back(df, table, if_exists="replace"):
    with get_db() as conn:
        df.to_sql(table, conn, if_exists=if_exists, index=False)
    print(f"  ✓ Written {len(df):,} rows → {table}")

print("=" * 65)
print("  Spotify Intelligence Platform — ML Pipeline")
print(f"  Run: {TODAY}")
print("=" * 65)


# ══════════════════════════════════════════════════════════════
# MODEL 1: Track Popularity Predictor (XGBoost)
# ══════════════════════════════════════════════════════════════

print("\n\n[MODEL 1] Track Popularity Predictor (XGBoost)")
print("─" * 55)

AUDIO_FEATURES = [
    "danceability","energy","valence","tempo","acousticness",
    "instrumentalness","liveness","loudness","speechiness",
    "duration_ms","musical_key","musical_mode","time_signature"
]

df_tracks = query("""
    SELECT
        t.track_key,
        t.danceability, t.energy, t.valence, t.tempo,
        t.acousticness, t.instrumentalness, t.liveness,
        t.loudness, t.speechiness, t.duration_ms,
        t.musical_key, t.musical_mode, t.time_signature,
        t.popularity_score,
        CASE
            WHEN t.popularity_score >= 75 THEN 3
            WHEN t.popularity_score >= 50 THEN 2
            WHEN t.popularity_score >= 25 THEN 1
            ELSE 0
        END AS popularity_quartile,
        COUNT(fs.stream_key) AS stream_count
    FROM dim_track t
    LEFT JOIN fact_streams fs ON fs.track_key = t.track_key
    GROUP BY t.track_key, t.danceability, t.energy, t.valence,
             t.tempo, t.acousticness, t.instrumentalness, t.liveness,
             t.loudness, t.speechiness, t.duration_ms, t.musical_key,
             t.musical_mode, t.time_signature, t.popularity_score
""")

X = df_tracks[AUDIO_FEATURES].fillna(0)
y = df_tracks["popularity_quartile"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)

print(f"  Training: {len(X_train):,} tracks | Test: {len(X_test):,} tracks")
print(f"  Class distribution:\n{y_train.value_counts().sort_index().to_string()}")

model_pop = xgb.XGBClassifier(
    n_estimators=300,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    num_class=4,
    objective="multi:softprob",
    eval_metric="mlogloss",
    random_state=42,
    verbosity=0,
)
model_pop.fit(
    X_train, y_train,
    eval_set=[(X_test, y_test)],
    verbose=False
)

preds = model_pop.predict(X_test)
print("\n  Classification Report:")
print(classification_report(y_test, preds,
      target_names=["Q1 (low)","Q2","Q3","Q4 (high)"],
      zero_division=0))

# SHAP feature importance
explainer   = shap.TreeExplainer(model_pop)
shap_values = explainer.shap_values(X_test)
shap_means  = np.abs(shap_values).mean(axis=0).mean(axis=0) if len(np.array(shap_values).shape) == 3 \
              else np.abs(shap_values).mean(axis=0)

feat_imp = pd.DataFrame({
    "feature":   AUDIO_FEATURES,
    "shap_mean": shap_means,
    "xgb_imp":   model_pop.feature_importances_
}).sort_values("shap_mean", ascending=False)

print("\n  Feature Importance (SHAP):")
for _, row in feat_imp.iterrows():
    bar = "█" * int(row["shap_mean"] * 200)
    print(f"  {row['feature']:<20} {row['shap_mean']:.4f}  {bar}")

# Plot
fig, ax = plt.subplots(figsize=(10, 6))
ax.barh(feat_imp["feature"], feat_imp["shap_mean"], color="#1db954")
ax.set_xlabel("Mean |SHAP value|")
ax.set_title("Track Popularity Predictor — Feature Importance")
ax.invert_yaxis()
plt.tight_layout()
plt.savefig(PLOT_DIR / "model1_feature_importance.png", dpi=150)
plt.close()

# Score all tracks and write back
all_preds = model_pop.predict(X)
df_tracks["predicted_quartile"] = all_preds
df_pop_scores = df_tracks[["track_key","predicted_quartile"]].copy()
df_pop_scores["prediction_date"] = TODAY
df_pop_scores["model_version"]   = "xgb_v1"
write_back(df_pop_scores, "ml_popularity_predictions")

joblib.dump(model_pop, MODEL_DIR / "model1_popularity_xgb.pkl")
print("  ✓ Model saved → ml/models/model1_popularity_xgb.pkl")
print("  ✓ Plot saved  → ml/plots/model1_feature_importance.png")


# ══════════════════════════════════════════════════════════════
# MODEL 2: User Listening Segmentation (K-Means)
# ══════════════════════════════════════════════════════════════

print("\n\n[MODEL 2] User Listening Segmentation (K-Means)")
print("─" * 55)

df_user_features = query("""
    SELECT
        fs.user_key,
        AVG(t.danceability)          AS avg_danceability,
        AVG(t.energy)                AS avg_energy,
        AVG(t.valence)               AS avg_valence,
        AVG(t.tempo)                 AS avg_tempo,
        AVG(t.acousticness)          AS avg_acousticness,
        AVG(t.instrumentalness)      AS avg_instrumentalness,
        AVG(fs.completion_pct)       AS avg_completion,
        AVG(CAST(fs.skipped AS REAL)) AS skip_rate,
        COUNT(*)                     AS total_streams,
        COUNT(DISTINCT fs.track_key) AS unique_tracks,
        AVG(fs.hour_of_day)          AS avg_hour,
        SUM(CASE WHEN fs.platform='ios'      THEN 1 ELSE 0 END)*1.0/COUNT(*) AS ios_ratio,
        SUM(CASE WHEN fs.platform='android'  THEN 1 ELSE 0 END)*1.0/COUNT(*) AS android_ratio,
        SUM(CASE WHEN fs.context_type='playlist' THEN 1 ELSE 0 END)*1.0/COUNT(*) AS playlist_ratio
    FROM fact_streams fs
    JOIN dim_track t ON t.track_key = fs.track_key
    GROUP BY fs.user_key
    HAVING COUNT(*) >= 3
""")

FEAT_COLS = [c for c in df_user_features.columns if c != "user_key"]
X_users   = df_user_features[FEAT_COLS].fillna(0)

scaler  = StandardScaler()
X_scaled = scaler.fit_transform(X_users)

# Find optimal K
print("  Finding optimal K (silhouette scores):")
scores = []
for k in range(3, 10):
    km  = KMeans(n_clusters=k, random_state=42, n_init=10)
    lbl = km.fit_predict(X_scaled)
    sil = silhouette_score(X_scaled, lbl, sample_size=min(2000, len(X_scaled)))
    scores.append((k, sil))
    print(f"    K={k}: silhouette={sil:.4f}")

best_k = max(scores, key=lambda x: x[1])[0]
print(f"  Best K: {best_k}")

kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=20)
df_user_features["cluster_id"] = kmeans.fit_predict(X_scaled)

# Name clusters based on dominant features
SEGMENT_NAMES = {
    0: "workout_listener",
    1: "late_night_jazz",
    2: "pop_chart_chaser",
    3: "indie_explorer",
    4: "classical_focus",
    5: "hip_hop_head",
    6: "country_road_tripper",
    7: "eclectic_mixer",
}
df_user_features["cluster_label"] = df_user_features["cluster_id"].map(
    lambda x: SEGMENT_NAMES.get(x, f"segment_{x}")
)

# Cluster profiles
profile = df_user_features.groupby("cluster_label")[
    ["avg_danceability","avg_energy","avg_valence","avg_tempo","avg_hour","skip_rate"]
].mean().round(3)
print("\n  Cluster Profiles:")
print(profile.to_string())

# Distribution
dist = df_user_features["cluster_label"].value_counts()
print("\n  Segment Distribution:")
for seg, cnt in dist.items():
    pct = 100 * cnt / len(df_user_features)
    bar = "█" * int(pct / 2)
    print(f"  {seg:<25} {cnt:>5,}  {pct:5.1f}%  {bar}")

# Write cluster labels back to dim_user
df_cluster_update = df_user_features[["user_key","cluster_label"]].copy()
with get_db() as conn:
    for _, row in df_cluster_update.iterrows():
        conn.execute(
            "UPDATE dim_user SET cluster_label=? WHERE user_key=?",
            (row["cluster_label"], int(row["user_key"]))
        )
    conn.commit()
print(f"\n  ✓ Updated cluster_label for {len(df_cluster_update):,} users in dim_user")

# Plot
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
dist.plot(kind="bar", ax=axes[0], color="#1db954")
axes[0].set_title("User Segment Distribution")
axes[0].set_xlabel("Segment")
axes[0].set_ylabel("Users")
axes[0].tick_params(axis="x", rotation=45)

k_vals, sil_vals = zip(*scores)
axes[1].plot(k_vals, sil_vals, "o-", color="#1db954")
axes[1].axvline(best_k, color="red", linestyle="--", label=f"Best K={best_k}")
axes[1].set_title("Silhouette Score vs K")
axes[1].set_xlabel("K")
axes[1].set_ylabel("Silhouette Score")
axes[1].legend()
plt.tight_layout()
plt.savefig(PLOT_DIR / "model2_user_segments.png", dpi=150)
plt.close()

joblib.dump((kmeans, scaler), MODEL_DIR / "model2_kmeans.pkl")
print("  ✓ Model saved → ml/models/model2_kmeans.pkl")
print("  ✓ Plot saved  → ml/plots/model2_user_segments.png")


# ══════════════════════════════════════════════════════════════
# MODEL 3: Churn Risk Scorer (LightGBM)
# ══════════════════════════════════════════════════════════════

print("\n\n[MODEL 3] Churn Risk Scorer (LightGBM)")
print("─" * 55)

df_churn = query("""
    WITH monthly AS (
        SELECT
            user_key,
            stream_year,
            stream_month,
            COUNT(*) AS monthly_streams
        FROM fact_streams
        GROUP BY user_key, stream_year, stream_month
    ),
    user_stats AS (
        SELECT
            fs.user_key,
            COUNT(*)                                    AS total_streams,
            COUNT(DISTINCT fs.stream_year||'-'||fs.stream_month) AS active_months,
            SUM(CASE WHEN fs.stream_year=2024 AND fs.stream_month>=9 THEN 1 ELSE 0 END) AS recent_streams,
            SUM(CASE WHEN fs.stream_year=2024 AND fs.stream_month<=6 THEN 1 ELSE 0 END) AS old_streams,
            AVG(fs.completion_pct)                      AS avg_completion,
            AVG(CAST(fs.skipped AS REAL))               AS skip_rate,
            COUNT(DISTINCT fs.track_key)                AS unique_tracks,
            COUNT(DISTINCT fs.artist_surrogate_key)     AS unique_artists,
            AVG(t.danceability)                         AS avg_danceability,
            AVG(t.energy)                               AS avg_energy,
            u.subscription_plan,
            julianday('2024-12-31') - julianday(u.account_created_date) AS tenure_days
        FROM fact_streams fs
        JOIN dim_track t ON t.track_key = fs.track_key
        JOIN dim_user  u ON u.user_key  = fs.user_key
        GROUP BY fs.user_key, u.subscription_plan, u.account_created_date
        HAVING COUNT(*) >= 3
    )
    SELECT
        us.*,
        CASE
            WHEN us.old_streams > 0
             AND CAST(us.recent_streams AS REAL) / us.old_streams < 0.5
            THEN 1 ELSE 0
        END AS churned
    FROM user_stats us
""")

# Encode subscription plan
le = LabelEncoder()
df_churn["plan_encoded"] = le.fit_transform(df_churn["subscription_plan"].fillna("free"))

CHURN_FEATURES = [
    "total_streams","active_months","recent_streams","old_streams",
    "avg_completion","skip_rate","unique_tracks","unique_artists",
    "avg_danceability","avg_energy","plan_encoded","tenure_days"
]

X_churn = df_churn[CHURN_FEATURES].fillna(0)
y_churn = df_churn["churned"]

print(f"  Dataset: {len(X_churn):,} users | Churn rate: {y_churn.mean():.1%}")

X_tr, X_te, y_tr, y_te = train_test_split(
    X_churn, y_churn, test_size=0.2, stratify=y_churn, random_state=42
)

model_churn = lgb.LGBMClassifier(
    n_estimators=300,
    learning_rate=0.03,
    max_depth=5,
    num_leaves=31,
    class_weight="balanced",
    random_state=42,
    verbosity=-1,
)
model_churn.fit(X_tr, y_tr)

proba = model_churn.predict_proba(X_te)[:, 1]
preds = (proba >= 0.5).astype(int)
auc   = roc_auc_score(y_te, proba)

print(f"\n  ROC-AUC: {auc:.4f}")
print("\n  Classification Report:")
print(classification_report(y_te, preds,
      target_names=["Retained","Churned"], zero_division=0))

# Score all users
all_proba = model_churn.predict_proba(X_churn)[:, 1]
df_churn["churn_risk_score"] = all_proba
df_churn["churn_risk_band"]  = pd.cut(
    all_proba, bins=[0, 0.4, 0.7, 1.0],
    labels=["low","medium","high"]
)

# Write churn scores
df_churn_out = df_churn[["user_key","churn_risk_score","churn_risk_band"]].copy()
df_churn_out["score_date"]    = TODAY
df_churn_out["model_version"] = "lgbm_v1"
write_back(df_churn_out[["user_key","score_date","churn_risk_score","churn_risk_band","model_version"]],
           "ml_churn_scores")

# Write churn score back to dim_user
with get_db() as conn:
    for _, row in df_churn_out.iterrows():
        conn.execute(
            "UPDATE dim_user SET churn_risk_score=? WHERE user_key=?",
            (float(row["churn_risk_score"]), int(row["user_key"]))
        )
    conn.commit()
print(f"  ✓ Updated churn_risk_score for {len(df_churn_out):,} users in dim_user")

# Feature importance plot
feat_imp_churn = pd.Series(
    model_churn.feature_importances_, index=CHURN_FEATURES
).sort_values(ascending=False)

fig, ax = plt.subplots(figsize=(10, 6))
feat_imp_churn.plot(kind="barh", ax=ax, color="#1db954")
ax.set_title(f"Churn Risk Scorer — Feature Importance (AUC={auc:.3f})")
ax.invert_yaxis()
plt.tight_layout()
plt.savefig(PLOT_DIR / "model3_churn_importance.png", dpi=150)
plt.close()

joblib.dump((model_churn, le), MODEL_DIR / "model3_churn_lgbm.pkl")
print("  ✓ Model saved → ml/models/model3_churn_lgbm.pkl")
print("  ✓ Plot saved  → ml/plots/model3_churn_importance.png")


# ══════════════════════════════════════════════════════════════
# MODEL 4: Next Track Recommender (Collaborative Filtering SVD)
# ══════════════════════════════════════════════════════════════

print("\n\n[MODEL 4] Next Track Recommender (SVD Collaborative Filtering)")
print("─" * 55)

df_interactions = query("""
    SELECT
        user_key,
        track_key,
        COUNT(*)            AS play_count,
        AVG(completion_pct) AS avg_completion,
        SUM(CASE WHEN skipped=0 THEN 1 ELSE 0 END)*1.0/COUNT(*) AS finish_rate
    FROM fact_streams
    GROUP BY user_key, track_key
""")

# Build implicit rating = play_count * finish_rate
df_interactions["rating"] = (
    df_interactions["play_count"] * df_interactions["finish_rate"]
).clip(lower=0.01)

print(f"  Interaction matrix: {df_interactions['user_key'].nunique():,} users × "
      f"{df_interactions['track_key'].nunique():,} tracks")
print(f"  Total interactions: {len(df_interactions):,}")
print(f"  Sparsity: {1 - len(df_interactions)/(df_interactions['user_key'].nunique()*df_interactions['track_key'].nunique()):.2%}")

# Build sparse user-track matrix
user_ids  = df_interactions["user_key"].unique()
track_ids = df_interactions["track_key"].unique()
user_idx  = {u: i for i, u in enumerate(user_ids)}
track_idx = {t: i for i, t in enumerate(track_ids)}

rows = df_interactions["user_key"].map(user_idx)
cols = df_interactions["track_key"].map(track_idx)
vals = df_interactions["rating"]

matrix = csr_matrix(
    (vals, (rows, cols)),
    shape=(len(user_ids), len(track_ids))
)

# SVD decomposition
N_COMPONENTS = 50
svd = TruncatedSVD(n_components=N_COMPONENTS, random_state=42)
user_factors  = svd.fit_transform(matrix)
track_factors = svd.components_.T

explained_var = svd.explained_variance_ratio_.sum()
print(f"  SVD components: {N_COMPONENTS} | Explained variance: {explained_var:.1%}")

# Recommendation function
def recommend_tracks(user_key, n=10, exclude_listened=True):
    if user_key not in user_idx:
        return pd.DataFrame()
    u_vec   = user_factors[user_idx[user_key]]
    scores  = track_factors @ u_vec
    top_idx = np.argsort(scores)[::-1]

    if exclude_listened:
        listened = set(df_interactions[df_interactions["user_key"]==user_key]["track_key"])
        top_idx  = [i for i in top_idx if track_ids[i] not in listened]

    top_tracks = [track_ids[i] for i in top_idx[:n]]
    top_scores = [scores[i] for i in top_idx[:n]]

    return pd.DataFrame({"track_key": top_tracks, "rec_score": top_scores})

# Test recommendation
test_user = df_interactions["user_key"].iloc[0]
recs      = recommend_tracks(test_user, n=5)
recs_with_titles = recs.merge(
    query("SELECT track_key, track_title FROM dim_track"),
    on="track_key", how="left"
)
print(f"\n  Sample recommendations for user {test_user}:")
for _, row in recs_with_titles.iterrows():
    print(f"    {row['track_title'][:40]:<40} score={row['rec_score']:.3f}")

# Save factors for serving
np.save(MODEL_DIR / "model4_user_factors.npy",  user_factors)
np.save(MODEL_DIR / "model4_track_factors.npy", track_factors)
np.save(MODEL_DIR / "model4_user_ids.npy",  user_ids)
np.save(MODEL_DIR / "model4_track_ids.npy", track_ids)
joblib.dump(svd, MODEL_DIR / "model4_svd.pkl")

# Plot explained variance
fig, ax = plt.subplots(figsize=(10, 4))
cumvar = np.cumsum(svd.explained_variance_ratio_)
ax.plot(range(1, N_COMPONENTS+1), cumvar, color="#1db954")
ax.axhline(explained_var, color="red", linestyle="--", label=f"Total={explained_var:.1%}")
ax.set_xlabel("SVD Components")
ax.set_ylabel("Cumulative Explained Variance")
ax.set_title("Track Recommender — SVD Explained Variance")
ax.legend()
plt.tight_layout()
plt.savefig(PLOT_DIR / "model4_svd_variance.png", dpi=150)
plt.close()

print("  ✓ Model saved → ml/models/model4_svd.pkl")
print("  ✓ Plot saved  → ml/plots/model4_svd_variance.png")


# ── Final Summary ─────────────────────────────────────────────
print(f"\n\n{'='*65}")
print("  ML Pipeline Complete!")
print(f"  Models saved: {MODEL_DIR.resolve()}")
print(f"  Plots saved:  {PLOT_DIR.resolve()}")
print(f"\n  Model Summary:")
print(f"  1. Popularity Predictor (XGBoost)     → ml_popularity_predictions")
print(f"  2. User Segmentation   (K-Means)      → dim_user.cluster_label")
print(f"  3. Churn Risk Scorer   (LightGBM)     → ml_churn_scores + dim_user.churn_risk_score")
print(f"  4. Track Recommender   (SVD)          → real-time inference")
print(f"{'='*65}")