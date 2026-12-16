<p align="center">
  <img src="docs/images/6779ac1d5f10d9ad61b395a725e21bbd.png" alt="GoldMind Logo" width="420">
</p>

<h1 align="center">🥇 GoldMind</h1>

<p align="center">
  <strong>An AI analysis and quant forecasting dashboard for the international gold market</strong><br>
  <em>面向国际黄金市场的 AI 数据分析与量化预测看板</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v2.1.0-brightgreen?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License">
  <img src="https://img.shields.io/badge/Python-3.11--3.12-3776AB?style=flat-square&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Vue-3-4FC08D?style=flat-square&logo=vuedotjs" alt="Vue 3">
</p>

<p align="center">
  <strong>English</strong> | <a href="./README.md">中文</a>
</p>

<p align="center">
  <a href="#-overview">Overview</a> •
  <a href="#-features">Features</a> •
  <a href="#-harness-architecture">Harness architecture</a> •
  <a href="#-quick-start">Quick start</a> •
  <a href="#-common-commands">Commands</a> •
  <a href="#-screenshots">Screenshots</a> •
  <a href="#-quant-and-monitoring">Quant</a> •
  <a href="#-documentation">Docs</a>
</p>

---

## ⚡ Overview

GoldMind is an open-source gold-market analysis board: it collects gold prices, the dollar index,
news and free public macro data, uses an LLM to generate bullish/bearish factors, institutional
views, investment advice and a market summary, and runs a walk-forward-tested quant engine that
forecasts direction, targets and scenario ranges over 1 / 5 / 20 / 60 / 250 trading days — all on
one light research-briefing page. Since 2.1.0 the analysis layer is a **Harness architecture**
(fixed kernel + declarative skills); the LLM provider is not hard-coded — any OpenAI-compatible
endpoint works via `backend/.env`. Current version **2.1.0**; see [`CHANGELOG_EN.md`](./CHANGELOG_EN.md).

## 🧩 Features

- **Market & news**: live gold price, dollar index, RSS news and a high-authority message digest (deterministic scoring, no LLM, with Chinese briefs).
- **AI analysis**: bullish/bearish factors, institutional views, three-tier investment advice, market summary — with input-fingerprint gating and a daily call budget.
- **Quant forecasts**: 14 key-free factors → one calibrated distribution → direction / targets / ranges / scenarios, plus a walk-forward backtest, research page and 22-row monitor.
- **Fully automatic**: fill in `backend/.env` and tables, backfill, crawling, analysis and daily backups all run on their own.
- **Frontend**: Vue 3 dashboard + separate research page; says "temporarily unavailable (reason)" when data is missing.

## 🧩 Harness architecture

```
scheduled / manual refresh ─► HarnessRuntime (fixed kernel)
  prepare → blocked check → fingerprint gate → ModelGateway → parse & validate → run ledger
                              │                 │
                         llm_gate (budget)  llm_provider (only client factory) → any OpenAI-compatible endpoint
```

- **Fixed kernel** (`backend/app/harness/`): runtime, skill registry (immutable generation `gen-<hash>`), model gateway, data tools, one JSON extractor, append-only ledger `cache/harness_runs.jsonl`.
- **Pluggable skills** (`backend/app/harness/skills/`): six declarative skills — bullish factors, bearish factors, institutional views, investment advice, market summary, news translation. Adding one is a new module plus registration; the kernel does not change.
- **Read-only observation**: `GET /api/gold/harness`, `/harness/skills`, `/harness/runs`.

Details in [`docs/en/architecture.md`](docs/en/architecture.md) section 3.

## 🚀 Quick start

Requires Python 3.11–3.12 and Node.js ≥22.22 (frontend); the default database is zero-config SQLite.

```bash
git clone https://github.com/JasonBuildAI/GoldMind.git
cd GoldMind

# backend
cd backend
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # fill LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
python -m uvicorn app.main:app --port 8000

# frontend (second terminal)
cd app
npm ci
npm run dev
```

Open `http://localhost:8000/health` for bootstrap progress; the first start creates tables, backfills data and runs the first analyses. All settings are documented in `backend/.env.example`.

## 🧪 Common commands

Everything must be green before committing; rules in [`AGENTS.md`](AGENTS.md) (Chinese).

```bash
cd backend
python -m pytest                      # full backend suite
python scripts/verify_setup.py        # read-only config self-check
python scripts/gen_api_doc.py --check # API docs match the router table
python scripts/backup_db.py --out D:/goldmind-backups
python scripts/check_data_sanity.py --strict
python scripts/backfill_quant.py --dry-run
python scripts/backfill_quant.py --apply --years 20
python scripts/quant_lab.py --out docs/specs
python scripts/quant_lab.py --horizons 20,60 --as-of 2026-09-01
python scripts/screen_factors.py --horizons 20,60

cd ../app
npm run lint
npm test
npm run build
npm run test:e2e
```

## 📸 Screenshots

All 15 screenshots were taken on 2026-10-03 against a real running stack by `app/scripts/capture_screenshots.mjs`.

| Page | Screenshot |
|---|---|
| Masthead · conclusion | <img src="docs/images/screenshots/dashboard.png" width="700" alt="Masthead: sidebar brief and the day's conclusion"> |
| Market | <img src="docs/images/screenshots/market.png" width="700" alt="Market: quote cards and snapshot table"> |
| Price trend | <img src="docs/images/screenshots/price-trend.png" width="700" alt="Price trend: last 100 trading days"> |
| Factors | <img src="docs/images/screenshots/news-analysis-up.png" width="340" alt="Bullish factors"> <img src="docs/images/screenshots/news-analysis-down.png" width="340" alt="Bearish factors"> |
| Institutional views | <img src="docs/images/screenshots/institutional-views.png" width="700" alt="Institutional views: targets and forecast dates"> |
| Messages | <img src="docs/images/screenshots/messages.png" width="700" alt="Messages: high-authority items in the 24-hour window"> |
| Quant forecast / fair value | <img src="docs/images/screenshots/quant-prediction.png" width="340" alt="Quant forecast"> <img src="docs/images/screenshots/quant-fair-value.png" width="340" alt="Fair-value decomposition"> |
| Monitor / backtest | <img src="docs/images/screenshots/quant-monitor.png" width="340" alt="Monitor dashboard (22 rows)"> <img src="docs/images/screenshots/quant-accuracy.png" width="340" alt="Backtest accuracy and coverage"> |
| Investment strategy | <img src="docs/images/screenshots/investment-advice.png" width="560" alt="Investment strategy: three tiers and execution rules"> |
| Research: verdict / forward window | <img src="docs/images/screenshots/research-verdict.png" width="340" alt="Research page: verdict"> <img src="docs/images/screenshots/research-forward-window.png" width="340" alt="Research page: forward-window countdown"> |
| Research: skill overview | <img src="docs/images/screenshots/research-overview.png" width="700" alt="Research page: skill overview across five horizons"> |

## 📐 Quant and monitoring

Fourteen key-free factors combine into scores with 1 / 5 / 20 / 60 / 250 trading-day forecasts from one calibrated distribution; methodology, backtest results and limits are in [`docs/en/architecture.md`](docs/en/architecture.md) section 11.

### 8. Monitor dashboard: 22 rows

The `monitor.py` module covers **22 water-level rows** (rate / source / value / signal / as-of; the signal rules live in `_rule`; missing data returns "unavailable + reason"):

| # | Indicator | Frequency | Signal rule / note |
|---|---|---|---|
| 1 | US 10-year real yield (TIPS) | daily | 5-observation change ≤ −0.10pp bullish, ≥ +0.10pp bearish |
| 2 | 10-year breakeven inflation | daily | 5-observation change ≥ +0.10pp bullish, ≤ −0.10pp bearish |
| 3 | Dollar index (DXY) | daily | 5-observation move ≥ +1% bearish, ≤ −1% bullish |
| 4 | Implied policy path (2Y − EFFR) | daily | 5-observation change ≥ +0.10pp bearish, ≤ −0.10pp bullish |
| 5 | Central-bank gold reserves | monthly | month-over-month increase bullish, decrease bearish |
| 6 | Gold ETF shares (GLD) | daily | last two observations up bullish, down bearish |
| 7 | CFTC net longs (crowding) | weekly | net-position z ≥ +1.5 bearish, ≤ −1.5 bullish |
| 8 | Shanghai gold premium | daily | informational row: SGE close − international gold conversion; no direction |
| 9 | VIX | daily | ≥ 25 bullish, ≤ 15 bearish |
| 10 | Credit preference (HYG/IEF 20d) | daily | ≥ +2 bearish, ≤ −2 bullish |
| 11 | Gold vs 200-day MA | daily | deviation ≥ +0.5% bullish, ≤ −0.5% bearish |
| 12 | USDCNY | daily | informational row: conversion reference only |
| 13 | CNY gold price reference | daily | informational row: domestic price anchor |
| 14 | US Treasury TGA balance | daily | 20-observation increase ≥ $50bn bearish, decrease bullish |
| 15 | NY Fed reverse repo (RRP) | daily | 20-observation increase ≥ $5bn bearish, decrease bullish |
| 16 | COMEX gold open interest | weekly | informational row: participation gauge, no direction |
| 17 | Gold implied volatility (^GVZ) | daily | informational row: \|t\| < 0.6 on all five horizons |
| 18 | Gold/silver ratio | daily | informational row: fails the pre-registered gate |
| 19 | Copper/gold ratio | daily | informational row: fails the pre-registered gate |
| 20 | CFTC net long as % of open interest | weekly | informational row: fails the pre-registered gate |
| 21 | Geopolitical risk index (GPR daily) | daily | informational row: does not clear the gate, no direction |
| 22 | High-authority news intensity (items/day) | daily | informational row: pre-registered candidate, not in signal synthesis |

### 9. Data sources

All free and key-less (US Treasury, NY Fed, CFTC, Yahoo Finance, Sina Finance, Shanghai Gold Exchange …); missing data always shows "unavailable + reason".

## 📚 Documentation

| Document | Contents |
|---|---|
| [`AGENTS.md`](AGENTS.md) | development rules and gates (Chinese) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/en/architecture.md`](docs/en/architecture.md) | architecture (section 3 Harness, section 11 quant engine) |
| [`docs/00-产品方向.md`](docs/00-产品方向.md) · [`docs/en/product-direction.md`](docs/en/product-direction.md) | product direction and boundaries |
| [`docs/API.md`](docs/API.md) · [`docs/en/api.md`](docs/en/api.md) | API spec (generated from the router table) |
| [`docs/10-密钥与隐私.md`](docs/10-密钥与隐私.md) · [`docs/20-前端设计规范.md`](docs/20-前端设计规范.md) | keys and privacy · frontend design rules |
| [`CHANGELOG_EN.md`](./CHANGELOG_EN.md) · [`CONTRIBUTING_EN.md`](./CONTRIBUTING_EN.md) | changelog · contributing |
| [`README.md`](./README.md) | Chinese README |

## ⚠️ Honest statement

- Not a multi-agent system: the six skills are independent single-turn structured analyses; no ReAct loop, no RAG, no inter-agent messaging.
- No broker, no orders; no Redis / message bus / WebSocket / general auth.
- The quant forecast currently has **no verifiable statistical edge** (the forward window is not decidable yet); the page and research page report this as-is.
- When a source is unavailable, the budget is spent or parsing fails, the page says "temporarily unavailable (reason)" — never invented content.

---

MIT License · Built with ❤️ by [JasonBuildAI](https://github.com/JasonBuildAI)