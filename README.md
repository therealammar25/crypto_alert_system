# 🚀 Crypto Alert System

An intelligent cryptocurrency monitoring and alerting system built with **FastAPI** + **Streamlit**, powered by real-time CoinGecko data and a custom AI scoring engine.

---

## 📌 Features

- **Live Market Data** — fetches top 25 coins every 10 minutes via CoinGecko API
- **Custom AI Scoring Engine** — 3-factor price momentum scoring (Price Momentum, Volume Surge, Volatility Guard)
- **Fear & Greed Index** — 4-factor custom index (Price Momentum 35%, BTC Signal 25%, Market Breadth 25%, Stablecoin Flight 15%)
- **Smart Alert System** — 5 alert types: Strong Bullish, Price Surge, Strong Bearish, Bearish, Price Drop
- **Technical Indicators** — RSI, Support/Resistance, Trend Direction, Intraday Position
- **Streamlit Dashboard** — 3-page frontend with 4 themes (Dark, Light, Crypto Neon, System Default)

---

## 🗂️ Project Structure

```
crypto_alert_system/
│
├── app/
│   ├── api/
│   │   └── routes.py              # FastAPI endpoints
│   ├── models/
│   │   └── db_models.py           # SQLAlchemy DB models
│   ├── services/
│   │   ├── ai_engine.py           # AI scoring engine
│   │   ├── data_fetcher.py        # CoinGecko data fetcher
│   │   ├── fng_engine.py          # Fear & Greed Index
│   │   ├── notifier.py            # Alert generator
│   │   └── processor.py           # Data processor
│   ├── utils/
│   │   ├── config.py              # App configuration
│   │   └── logger.py              # Logging setup
│   └── workers/
│       └── pipeline.py            # Automated pipeline scheduler
│
├── crypto-dashboard/              # Streamlit frontend
│   ├── app.py                     # Home page
│   ├── requirements.txt
│   ├── .streamlit/
│   │   └── config.toml
│   ├── utils/
│   │   ├── api.py                 # FastAPI client
│   │   ├── charts.py              # Plotly charts
│   │   └── theme.py               # Theme system
│   └── pages/
│       ├── 1_Market_Overview.py   # Market dashboard
│       ├── 2_Alerts.py            # Alert feed
│       └── 3_Coin_Explorer.py     # Coin detail explorer
│
├── main.py                        # FastAPI entry point
├── requirements.txt               # Backend dependencies
├── .env                           # Environment variables (not committed)
├── .gitignore
└── README.md
```

---

## 🗄️ Database Setup (PostgreSQL)

### Step 1 — Install PostgreSQL

Download and install from: https://www.postgresql.org/download/windows/

During installation:
- Set a **password** for the `postgres` user (remember this)
- Default port: `5432`
- Keep default settings for everything else

### Step 2 — Create Database

Open **pgAdmin** (installs with PostgreSQL) or use **psql** in CMD:

**Option A — pgAdmin (GUI):**
1. Open pgAdmin → login with your postgres password
2. Right-click **Databases** → **Create** → **Database**
3. Name it: `crypto_db` → Save

**Option B — psql (CMD):**
```cmd
psql -U postgres
```
```sql
CREATE DATABASE crypto_db;
\q
```

### Step 3 — Create `.env` file

Create a `.env` file in the project root (`crypto_alert_system/`):

```env
# Database
DATABASE_URL=postgresql://postgres:yourpassword@localhost:5432/crypto_db

# App
APP_HOST=127.0.0.1
APP_PORT=8080
DEBUG=True

# Pipeline
FETCH_INTERVAL_MINUTES=10
AI_MODEL=custom_momentum
```

Replace `yourpassword` with the password you set during PostgreSQL installation.

### Step 4 — Tables are auto-created

When you run the FastAPI backend for the first time, all tables are created automatically via SQLAlchemy:

```
✅ All tables created successfully!
```

Tables created:
| Table | Description |
|-------|-------------|
| `coins` | Latest snapshot per coin |
| `ai_results` | AI score + signal per coin |
| `alerts` | Generated alerts |
| `processing_logs` | Pipeline run history |
| `coin_history` | Time-series price snapshots |

### Step 5 — Verify connection

After running the backend, open pgAdmin and check `crypto_db` → **Tables** — you should see all 5 tables created.

---

## ⚙️ Setup & Installation

### 1. Clone the repository

```bash
git clone https://github.com/therealammar25/crypto_alert_system.git
cd crypto_alert_system
```

### 2. Install PostgreSQL & create database
Follow **Database Setup** section above.

### 3. Create `.env` file
Follow **Step 3** in Database Setup above.

### 4. Install backend dependencies

```bash
pip install -r requirements.txt
```

### 5. Install frontend dependencies

```bash
cd crypto-dashboard
pip install -r requirements.txt
cd ..
```

### 6. Run the backend — Terminal 1

```bash
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

### 7. Run the frontend — Terminal 2

```bash
cd crypto-dashboard
streamlit run app.py
```

Open browser: **http://localhost:8501**

---

## 🌐 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/market-snapshot` | Live market data + Fear & Greed Index |
| GET | `/api/v1/alerts` | AI-generated alerts |
| GET | `/api/v1/analytics` | Pipeline stats & overview |
| GET | `/api/v1/watchlist/coin/{coin_id}` | Full coin detail with technicals |

API docs: **http://127.0.0.1:8080/docs**

---

## 📊 Dashboard Pages

| Page | URL | Description |
|------|-----|-------------|
| Home | `/` | Landing page with navigation |
| Market Overview | `/Market_Overview` | F&G gauge, coin table, market breadth |
| Alerts | `/Alerts` | Alert feed with confidence bars |
| Coin Explorer | `/Coin_Explorer` | Search → AI analysis + charts |

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI, Python 3.11 |
| Database | PostgreSQL + SQLAlchemy |
| Scheduler | AsyncIO |
| Data Source | CoinGecko API (Free tier) |
| Frontend | Streamlit 1.58 |
| Charts | Plotly |
| Server | Uvicorn |

---

## 👨‍💻 Author

**Ammar Yasir** — AI Engineer & Python Developer
GitHub: [@therealammar25](https://github.com/therealammar25)
