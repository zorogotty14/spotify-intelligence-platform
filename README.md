\# 🎵 Spotify Music Intelligence Platform



> A production-grade, senior-level data engineering \& AI portfolio project



\[!\[Python](https://img.shields.io/badge/Python-3.11-blue)](https://python.org)

\[!\[Streamlit](https://img.shields.io/badge/Streamlit-1.30-red)](https://streamlit.io)

\[!\[XGBoost](https://img.shields.io/badge/XGBoost-2.0-orange)](https://xgboost.ai)

\[!\[Claude](https://img.shields.io/badge/Gen%20AI-Claude%20Sonnet-purple)](https://anthropic.com)



\## 🏗️ Architecture

Bronze (Raw JSON)

↓

Silver (Cleaned Parquet)

↓

Gold  (SQLite Dimensional Model)

↓

ML Models + Gen AI + Streamlit Dashboard

\## 📸 Screenshots



\### Executive Dashboard

!\[Dashboard](screenshots/screenshot\_dashboard.png)



\### ML Model Results

!\[ML Models](screenshots/screenshot\_ml\_models.png)



\### Churn Risk Analysis

!\[Churn](screenshots/screenshot\_churn.png)



\### AI Assistant (NL-to-SQL)

!\[AI Chat](screenshots/screenshot\_ai\_chat.png)



\### Playlist Describer

!\[Playlist](screenshots/screenshot\_playlist.png)



\## 🚀 What This Project Demonstrates



| Area | Technology |

|---|---|

| Data Architecture | Medallion (Bronze/Silver/Gold), Star Schema, SCD Type 2 |

| Data Processing | PySpark, Pandas, PyArrow |

| Cloud Infrastructure | Azure Synapse, ADF, ADLS Gen2 (Terraform) |

| ML Models | XGBoost, LightGBM, K-Means, SVD |

| Gen AI | Claude Sonnet (Anthropic), RAG pattern, NL-to-SQL |

| Dashboard | Streamlit, Plotly |

| Database | SQLite (local), Azure Synapse Dedicated Pool (cloud) |



\## 🤖 ML Models



\### Model 1: Track Popularity Predictor (XGBoost)

\- Predicts stream count quartile (Q1-Q4) from 13 audio features

\- SHAP feature importance: energy and loudness are top predictors

\- Output stored in `ml\_popularity\_predictions` table



\### Model 2: User Listening Segmentation (K-Means)

\- Clusters users into segments: workout\_listener, pop\_chart\_chaser, late\_night\_jazz

\- Features: avg audio features, skip rate, hour of day, platform ratios

\- Cluster labels written back to `dim\_user`



\### Model 3: Churn Risk Scorer (LightGBM)

\- Binary classifier predicting 30-day churn risk

\- Features: session frequency, recency, completion rate, tenure

\- Daily scores stored in `ml\_churn\_scores`



\### Model 4: Track Recommender (SVD)

\- Collaborative filtering on user-track interaction matrix

\- 50-component SVD decomposition

\- Real-time inference from saved factors



\## 🧠 Gen AI Features



\### Playlist Description Generator

Given a playlist's tracks, computes audio feature averages and calls

Claude Sonnet to generate an editorial description.



\### Artist Bio Enricher (RAG)

Retrieves artist metadata from the Gold layer (the retrieval step),

then generates a 3-sentence biography using Claude Sonnet.



\### Natural Language to SQL

Type any question in plain English → Claude writes the SQL →

executes against the Gold layer → returns a result table.



\## 🗄️ Data Model



\### Star Schema

dim\_date    dim\_geography

&#x20;         ↘         ↙

dim\_track → fact\_streams ← dim\_user

&#x09;↗         ↖

dim\_artist   dim\_album



\### Snowflake Extension

dim\_artist → dim\_genre → dim\_genre\_category

dim\_album  → dim\_label → dim\_label\_group



\## 🏃 Quick Start



\### Prerequisites

\- Python 3.11+

\- Anthropic API key (for Gen AI features)



\### Setup

```bash

git clone https://github.com/YOUR\_USERNAME/spotify-intelligence-platform.git

cd spotify-intelligence-platform



python -m venv venv

venv\\Scripts\\activate      # Windows

\# or

source venv/bin/activate   # Mac/Linux



pip install -r requirements.txt

cp .env.example .env

\# Add your ANTHROPIC\_API\_KEY to .env

```



\### Generate Data \& Run Pipeline

```bash

\# Generate synthetic data

python data-generator/generate\_synthetic\_data.py



\# Run Bronze → Silver → Gold pipeline

python scripts/local\_pipeline.py



\# Train ML models

python ml/notebooks/ml\_models.py



\# Launch dashboard

streamlit run dashboard/app.py

```



\## 📁 Project Structure

spotify-intelligence-platform/

├── data-generator/          # Synthetic data generator

├── scripts/

│   └── local\_pipeline.py    # Bronze → Silver → Gold ETL

├── synapse/sql/             # Azure Synapse SQL schemas

├── infrastructure/terraform/ # Azure IaC (Terraform)

├── ml/

│   ├── notebooks/           # ML training scripts

│   ├── models/              # Saved model artifacts

│   └── plots/               # Feature importance charts

├── genai/

│   └── genai\_features.py    # Claude AI features

├── dashboard/

│   └── app.py               # Streamlit dashboard

└── data/

├── bronze/              # Raw JSON (gitignored)

├── silver\_local/        # Cleaned Parquet (gitignored)

└── gold/                # SQLite DB (gitignored)

\## ☁️ Azure Cloud Deployment



Full Azure deployment scripts included in `infrastructure/terraform/`:

\- Azure Synapse Analytics (Dedicated SQL Pool)

\- Azure Data Factory pipelines

\- ADLS Gen2 (Bronze/Silver/Gold containers)

\- Azure ML workspace



See `docs/azure\_setup\_guide.md` for step-by-step deployment.



\## 📊 Sample Data



| Entity | Count |

|---|---|

| Artists | 200 |

| Albums | 500 |

| Tracks | 2,000 |

| Users | 3,000 |

| Streams | 50,000 |



\---



Built as a senior-level data engineering portfolio project demonstrating

end-to-end data platform design, ML integration, and Gen AI application.





