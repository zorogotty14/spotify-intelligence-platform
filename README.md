# Spotify Music Intelligence Platform

> A production-grade, senior-level data engineering and AI portfolio project

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.30-red)
![XGBoost](https://img.shields.io/badge/XGBoost-2.0-orange)
![Claude](https://img.shields.io/badge/GenAI-Claude%20Sonnet-purple)

## Architecture
Bronze Layer (Raw JSON)
↓
Silver Layer (Cleaned Parquet)
↓
Gold Layer (SQLite / Azure Synapse)
↓
ML Models + Gen AI + Streamlit Dashboard

## Screenshots

### Executive Dashboard
![Dashboard](screenshots/screenshot_dashboard.png)

### ML Model Results
![ML Models](screenshots/screenshot_ml_models.png)

### Churn Risk Analysis
![Churn](screenshots/screenshot_churn.png)

### AI Assistant
![AI Chat](screenshots/screenshot_ai_chat.png)

### Playlist Describer
![Playlist](screenshots/screenshot_playlist.png)

## What This Project Demonstrates

| Area | Technology |
|---|---|
| Data Architecture | Medallion Bronze/Silver/Gold, Star Schema, SCD Type 2 |
| Data Processing | PySpark, Pandas, PyArrow |
| Cloud Infrastructure | Azure Synapse, ADF, ADLS Gen2, Terraform |
| ML Models | XGBoost, LightGBM, K-Means, SVD |
| Gen AI | Claude Sonnet, RAG pattern, NL-to-SQL |
| Dashboard | Streamlit, Plotly |
| Database | SQLite (local), Azure Synapse Dedicated Pool (cloud) |

## ML Models

### Model 1 — Track Popularity Predictor (XGBoost)
Predicts stream count quartile Q1 to Q4 from 13 audio features.
SHAP analysis shows energy and loudness as top predictors.
Output stored in ml_popularity_predictions table.

### Model 2 — User Listening Segmentation (K-Means)
Clusters users into personas: workout_listener, pop_chart_chaser, late_night_jazz.
Features include avg audio features, skip rate, hour of day, platform ratios.
Cluster labels written back to dim_user.

### Model 3 — Churn Risk Scorer (LightGBM)
Binary classifier predicting 30-day churn risk per user.
Features: session frequency, recency, completion rate, tenure.
Daily scores stored in ml_churn_scores with risk bands low, medium, high.

### Model 4 — Track Recommender (SVD Collaborative Filtering)
Collaborative filtering on a 3000 x 1787 user-track interaction matrix.
50-component SVD decomposition for real-time inference.
Personalized recommendations served via Streamlit UI.

## Gen AI Features powered by Claude Sonnet

### Playlist Description Generator
Fetches audio feature averages from the Gold layer and calls Claude Sonnet
to generate a 2-3 sentence editorial playlist description.

### Artist Bio Enricher using RAG Pattern
Retrieves artist metadata from the Gold layer as the retrieval step,
then generates a 3-sentence biography using Claude Sonnet as the generation step.
Bios are written back to dim_artist.

### Natural Language to SQL
Type any question in plain English. Claude writes the SQL, executes it
against the Gold layer, and returns results as a table in the dashboard.

## Data Model

### Star Schema
dim_date       dim_geography
           \             /
dim_track --> fact_streams <-- dim_user
            /             \              
dim_artist                  dim_album

### Snowflake Extension
dim_artist --> dim_genre --> dim_genre_category
dim_album  --> dim_label --> dim_label_group
## Quick Start

### Prerequisites
- Python 3.11+
- Anthropic API key for Gen AI features

### Setup

Clone the repo and install dependencies

    git clone https://github.com/zorogotty14/spotify-intelligence-platform.git
    cd spotify-intelligence-platform
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt

Add your API key to .env file

    ANTHROPIC_API_KEY=your-key-here

### Run the Full Pipeline

Generate synthetic data

    python data-generator/generate_synthetic_data.py

Run Bronze to Silver to Gold pipeline

    python scripts/local_pipeline.py

Train all 4 ML models

    python ml/notebooks/ml_models.py

Launch the dashboard

    streamlit run dashboard/app.py

## Project Structure

    spotify-intelligence-platform/
    ├── data-generator/          synthetic data generator 50K streams
    ├── scripts/
    │   └── local_pipeline.py    Bronze to Silver to Gold ETL pipeline
    ├── synapse/sql/             Azure Synapse SQL schemas
    ├── infrastructure/          Terraform for Azure provisioning
    ├── ml/
    │   ├── notebooks/           ML training scripts
    │   ├── models/              Saved model files gitignored
    │   └── plots/               Feature importance charts
    ├── genai/
    │   └── genai_features.py    Claude AI playlist bio RAG NL-to-SQL
    ├── dashboard/
    │   └── app.py               Streamlit dashboard
    ├── docs/
    │   └── azure_setup_guide.md Azure deployment guide
    └── data/
        ├── bronze/              Raw JSON gitignored
        ├── silver_local/        Cleaned Parquet gitignored
        └── gold/                SQLite DB gitignored

## Sample Data

| Entity | Count |
|---|---|
| Artists | 200 |
| Albums | 500 |
| Tracks | 2,000 |
| Users | 3,000 |
| Streams | 50,000 |

## Azure Cloud Deployment

Full Azure deployment scripts included in infrastructure/terraform.
See docs/azure_setup_guide.md for step-by-step instructions.

Resources provisioned:
- Azure Synapse Analytics Dedicated SQL Pool
- Azure Data Factory pipelines
- ADLS Gen2 with Bronze Silver Gold containers
- Azure Spark Pool for notebook execution

---

Built as a senior-level data engineering portfolio project demonstrating
end-to-end data platform design, ML integration, and Gen AI application.