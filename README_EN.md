<p align="center">
  <img src="docs/images/6779ac1d5f10d9ad61b395a725e21bbd.png" alt="GoldMind Logo" width="600">
</p>

<h1 align="center">🥇 GoldMind</h1>

<p align="center">
  <strong>An AI Data Analysis Engine for the International Gold Market</strong><br>
  <em>面向国际黄金市场的 AI 数据分析引擎</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v2.1.0-brightgreen?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/released-2026--12--16-success?style=flat-square" alt="Release date">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License">
  <img src="https://img.shields.io/badge/SQLite-zero--config%20repro-003B57?style=flat-square&logo=sqlite" alt="SQLite">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Vue-3-4FC08D?style=flat-square&logo=vuedotjs" alt="Vue 3">
</p>

<p align="center">
  <strong>English documentation</strong> | <a href="./README.md">中文文档</a>
</p>

---

<!-- ⬇️⬇️⬇️ Release banner: update these lines together with the version ⬇️⬇️⬇️ -->

<h1 align="center">🎉 GoldMind 2.1.0 is here</h1>

<h2 align="center">GoldMind 2.1.0 正式发布</h2>

<p align="center">
  <img src="https://img.shields.io/badge/release-v2.1.0-FFD700?style=for-the-badge" alt="v2.1.0">
  <img src="https://img.shields.io/badge/released-2026--12--16-2EA043?style=for-the-badge" alt="2026-12-16">
</p>

<p align="center">
  <strong>The analysis layer is rebuilt as a Harness architecture: a fixed kernel plus declarative skills, data tools, immutable generations and a run ledger — no longer five siloed services.</strong><br>
  <em>分析层整体重构为 Harness 架构：固定内核 + 声明式技能 + 数据工具 + 不可变代际 + 运行账本，不再是五个各自为政的服务。</em><br><br>
  📋 <a href="./CHANGELOG_EN.md">Changelog</a> ·
  🌍 <a href="./CHANGELOG.md">更新日志</a> ·
  🚀 <a href="https://github.com/JasonBuildAI/GoldMind/releases/tag/v2.1.0">GitHub Release v2.1.0</a>
</p>

<!-- ⬆️⬆️⬆️ Release banner ends ⬆️⬆️⬆️ -->

---

## 🆕 What 2.1.0 delivers

2.1.0 does one thing: **it folds five analysis services that each re-implemented gating, retries,
parsing, validation and degradation into one Harness architecture**. The kernel is fixed (runtime /
registry / model gateway / gate / ledger); everything else plugs in as declarative skills and data tools.

| Area | 2.0.3 | 2.1.0 |
|---|---|---|
| Analysis layer | 5 services each re-implemented prompt gating, retry loops, JSON parsing, output validation and fallback branches | **One runtime in `backend/app/harness/`**: services keep only data-loading, caching and persistence seams; execution goes through `HarnessRuntime.execute()` |
| Extension model | A new analysis = copy-paste 600+ lines → touch the router, scheduler and bootstrap | Write a **declarative skill** in `app/harness/skills/` (contract + prompt + parse + fallback shape), register it, and it enters the generation manifest — no kernel changes |
| Model calls | Each service called `invoke_with_retries` directly | **`ModelGateway` is the only real call entry** (budget, retries, counters), while clients are still built by `llm_provider` |
| Data access | SQL and context formatting inlined in each service | **`ToolRegistry` with four data tools**: `news_window` / `price_context` / `price_window` / `recent_prices`; skills declare dependencies and the runtime records calls |
| Observability | Scattered logs and a gate JSON file | **Immutable generation `gen-<hash>` + append-only run ledger** `cache/harness_runs.jsonl`, plus read-only endpoints `/api/gold/harness`, `/harness/skills`, `/harness/runs` |
| Prompt source of truth | Prompt templates embedded in service classes | Centralised in `app/harness/skills/_templates.py`; a prompt digest is part of the generation hash, so one word changes the generation |
| Shared pure functions | Claim honesty guard and advice-contract normalisation buried in services | Extracted to neutral modules `services/claim_guard.py` and `services/advice_contract.py`; services re-export the same names |
| Code size | ~3,600 lines across 5 services with heavy boilerplate | ~1,100 lines of duplicated boilerplate removed from services; ~2,000 lines of contract-backed harness code and 15 unit tests added |

2.0.3's changes (Vue 3 two-column shell, message board, Chinese briefs, ...) live in
[CHANGELOG](./CHANGELOG_EN.md) under `[2.0.3]`.

---

<p align="center">
  <a href="#-overview">Overview</a> •
  <a href="#-harness-architecture">Harness architecture</a> •
  <a href="#-quant-strategy">Quant strategy</a> •
  <a href="#-quick-start">Quick start</a> •
  <a href="#-common-commands">Commands</a> •
  <a href="#-directory-layout">Layout</a> •
  <a href="#-documentation-map">Docs</a> •
  <a href="#-honest-statement-implementation-boundaries">Honest statement</a> •
  <a href="#-contributing">Contributing</a>
</p>

---

## ⚡ Overview

**GoldMind** is a gold-market analysis board. It collects gold prices and the dollar index,
uses an LLM to turn recent news into bullish/bearish factors, institutional views, investment
strategies and a market summary, and runs a quantitative engine over four layers of drivers
(monetary policy & rates / risk & credit / supply & demand / market & technicals) to predict
1 / 5 / 20 / 60 / 250 trading days ahead (intraday–one week, 1–3 months, 6–18 months): direction,
target price and scenarios, all derived from one calibrated distribution, with the uncalibrated
factor tilt folded into a details note. Everything is presented as a single-page **light research
briefing** — seven sections, left-aligned, no gradients, no shadows, no card kit; numbers are
tabular, red-up/green-down, and direction always carries both a symbol and words. "Messages" is
a first-class sidebar section (`#messages`) that crawls high-authority sources (central banks / wire services / industry
bodies / professional financial media), scores gold-related headlines deterministically by
importance and confidence, and takes the top 10 in each of three windows (24h / 7d / 30d). The sources are
English, so every item shows a **Chinese title and a two-to-three sentence Chinese brief** while collapsed
(generated by the model from the source title and summary, condensing only what the source already states;
the English title and summary stay in place for item-by-item checking) — when translation is impossible it
says "Chinese translation unavailable (reason)". A separate
**research page** (`/research.html`) lays out the pre-registered candidate × horizon evaluation,
coverage, reliability bins and per-factor breakdown — **including the conclusions that failed**.

The LLM provider is **not hard-coded**: any OpenAI-compatible endpoint (OpenAI / DeepSeek /
Qwen / Kimi / local Ollama / Xiaomi MiMo …) works by editing `LLM_BASE_URL` / `LLM_API_KEY` /
`LLM_MODEL` in `backend/.env`. Every client is constructed through
`backend/app/services/llm_provider.py`, and every analysis call is issued through
`ModelGateway` in `backend/app/harness/gateway.py`. If any of the three is missing, the feature
counts as "not configured" and the section says so — it never falls back to built-in content.

Paid calls are gated (`backend/app/services/llm_gate.py`): the prompt is hashed
(sha256) after stripping volatile timestamps, and when the input is unchanged and
the cached result is still present, the call is **skipped and the cache reused** (the Harness
runtime enforces this before the gateway). `POST .../refresh` is an explicit user action
(`force=True`) and bypasses the fingerprint gate. A daily cap (`LLM_DAILY_CALL_BUDGET`,
default 200; 0 = no cap) stops runaway spend; once exhausted, the section honestly reports
"temporarily unavailable" with the reason. State lives in `backend/cache/llm_gate.json`
(git-ignored).

> You only need to: open the page.
> GoldMind returns: today's gold price, the dollar index, news-based bull/bear analysis and
> strategy suggestions — plus a backtestable quantitative forecast.

> 📌 Product boundaries and known limits live in [`docs/00-产品方向.md`](docs/00-产品方向.md)
> (English mirror: [`docs/en/product-direction.md`](docs/en/product-direction.md)).
> **Anything marked "target" there is not implemented; do not read it as a shipped feature.**

### 🧩 Harness architecture

The analysis layer is not a fixed pipeline framework (and certainly not the "LangChain multi-agent"
early docs claimed). It is a **Harness architecture**: a fixed kernel + declarative skills + data
tools + immutable generation snapshots + an append-only run ledger. It borrows the harness
principle from the author's other project, Hearth OS — **the kernel is fixed, capabilities plug
in** — while keeping execution deliberately simple: every run is a **single-turn structured
analysis**, with no multi-step ReAct loop and no inter-agent messaging.

```
scheduled task / manual refresh
        │
        ▼
┌──────────────────────── Harness kernel (fixed, not replaceable; backend/app/harness/) ─────────────┐
│  HarnessRuntime.execute(skill, ctx, force)                                                         │
│    prepare ──► blocked check ──► fingerprint gate ──► ModelGateway.invoke ──► skill.parse ──► validate ──► ledger │
│       │                              │                      │                     │                        │
│  SkillRegistry                 llm_gate (hash+budget)  llm_provider         skill validation          RunLedger │
│  immutable Generation snapshot                          (retry/budget count)                     runs.jsonl   │
└───────┼────────────────────────────────────────────────────────────────────────────────────────────┘
        │
   skills/*.py (6 declarative skills)   ToolRegistry (4 read-only data tools)   any OpenAI-compatible endpoint
```

The five kernel pieces all live in `backend/app/harness/`; skills do not own them and cannot bypass them:

| Kernel part | File | Responsibility |
|---|---|---|
| Runtime | `runtime.py` | The only execution path: `prepare → blocked → fingerprint gate → gateway → parse → filter → cache → ledger`; never raises by default and degrades to the skill's declared `fallback` |
| Registry & generation | `registry.py` | Hashes `SkillSpec` / `ToolSpec` / prompt digests into a content-addressed `gen-<16hex>`; a process-wide read-only snapshot lets you tell which generation is live |
| Model gateway | `gateway.py` | The **only** real model-call entry: wraps `llm_provider.invoke_with_retries` and centralises budget, retries and call counting |
| Contracts & parsing | `contracts.py` / `parsing.py` | Typed contracts (`SkillSpec`, `PromptPlan`, `RunRecord`, ...) and one JSON extractor (direct → code fence → outer braces) |
| Tools & ledger | `tools.py` / `ledger.py` | `ToolRegistry` exposes `news_window` / `price_context` / `price_window` / `recent_prices`; the ledger appends each run to `cache/harness_runs.jsonl` (last 400 lines kept) |

Six built-in skills (`backend/app/harness/skills/`), each a declaration of "tools → prompt → parse → validate → fallback shape":

| Skill id | Name | Tools | Output | Host service (data / cache / persistence) |
|---|---|---|---|---|
| `bullish_factors` | Bullish factors | `news_window` + `price_context` | up to 5 bullish factors + summary | `bullish_factor_service.py` |
| `bearish_factors` | Bearish factors | `news_window` + `price_context` | up to 5 bearish factors + summary | `bearish_factor_service.py` |
| `institution_predictions` | Institutional views | `news_window` | each institution's latest verifiable forecast (date + source) | `institution_prediction_service.py` |
| `investment_advice` | Investment advice | `news_window` + `price_window` + `recent_prices` | conservative / balanced / opportunity strategies + risk notes | `investment_advice_service.py` |
| `market_summary` | Market summary | — (input assembled by the caller) | core logic + risks + overall judgement | `market_summary_service.py` |
| `news_translation` | News translation | — | English title/summary → Chinese title + 2–3 sentence brief | `news_translation.py` |

Every run goes through five steps:

1. **prepare**: the skill loads data via `ctx.tool(...)` and builds the prompt; when there is no usable news or input it returns `blocked` (e.g. `blocked:no_news`) **before** any model call — recorded in the ledger, nothing spent.
2. **Fingerprint gate**: volatile parts of the prompt (such as the clock) are declared explicitly, replaced with placeholders and hashed (sha256); unchanged input with a live cache returns the cached result (`skipped_unchanged`); pressing "re-analyse" passes `force=True` to bypass it.
3. **ModelGateway.invoke**: the only real call entry; `llm_provider` builds clients from `LLM_*`, `llm_gate` enforces the daily budget and keeps counts; an exhausted budget degrades as `budget_exceeded`.
4. **parse and validate**: one JSON extractor, then skill-specific validation (four-layer factor validation, advice-contract normalisation in `advice_contract.py`, institutional claim sanitising in `claim_guard.py`); only a parsed result with real content records its fingerprint and writes the cache, so an empty shell is never skipped forever.
5. **Ledger**: `RunRecord` (run_id / skill / generation / status / duration / model calls / fingerprint / tool calls) is appended to `harness_runs.jsonl`.

Two capabilities that come with it:

- **Traceable generations**: the skill list, tool list and every skill's prompt digest hash into a content-addressed `gen-xxxxxxxxxxxxxxxx`; change one prompt word and the generation changes, so you always know which generation is live.
- **Read-only observation endpoints** (no model calls): `GET /api/gold/harness` overview, `GET /api/gold/harness/skills` skill manifest, `GET /api/gold/harness/runs?limit=20` recent runs.

**Adding a skill** means: drop a module in `app/harness/skills/` declaring a `SkillSpec` plus `prepare / parse / fallback`, register it in `skills/__init__.py` — no changes to the runtime, router or scheduler.

> The news input merges `gold_news` with the message board's high-authority items, deduplicated by
> normalised URL (message-board items win); every prompt line carries a title plus a cleaned,
> truncated summary. News, price context and the capability statement come from one shared input
> packet (`build_analysis_input`, same window, same definitions): `backend/app/services/analysis_input.py`.

---

## 🌟 Our vision

**GoldMind** aims to be a **genuinely usable AI-agent platform for international gold-market
analysis and price forecasting**, built with the community.

Through technical work we want to:

- 📉 **Reduce the information gap** — give every investor professional-grade market analysis
- 🛡️ **Strengthen risk resistance** — multi-dimensional risk assessment and warnings
- 💡 **Offer actionable advice** — strategies grounded in data and reasoning

> 🤝 **You are welcome to join!** Code, feature ideas and feedback all move the project forward.

If this project helps or inspires you, a ⭐ **Star** is the best thank-you.

---

## 📸 Screenshots

> All 15 screenshots were taken on **2026-10-03 against a real running stack** (real backend,
> real data, real LLM endpoint) by
> [`app/scripts/capture_screenshots.mjs`](app/scripts/capture_screenshots.mjs). Before saving,
> the script checks every block for substantial text and for the absence of empty-state markers;
> if any block degrades into "loading" / "unavailable", it exits with an error and **never writes
> a half-empty image**. You can reproduce them exactly (see "Common commands").

**The groups below follow the page's reading order** (order is priority). The "Where" column names
the anchor in the left sidebar; the research page is a separate entry (`research.html`).

| # | Group | Where | What this shot shows | Shots |
|---|---|---|---|:--:|
| ① | Masthead · conclusion | sidebar + `#conclusion` | Gold price / dollar index, per-block data freshness, the day's conclusion with its confidence, the target-price reference | 1 |
| ② | Market | `#market` | The two quote cards (each with its basis and data as-of) and the all-fields snapshot table | 1 |
| ③ | Price trend | `#market` → trend (collapsed) | The last 100 trading days of New York gold, with its source | 1 |
| ④ | Bullish vs bearish | `#drivers` | Both sides of the same news flow, factor by factor | 2 |
| ⑤ | Institutional views | `#drivers` | The four institutions' latest verifiable target price, forecast date and confidence | 1 |
| ⑥ | Messages | `#messages` | High-authority messages in the 24-hour window, ranked by importance | 1 |
| ⑦ | Quantitative forecast | `#quant` | 1-year probabilities and scenarios, fair-value decomposition, the 22-row monitor, the 1-quarter backtest | 4 |
| ⑧ | Investment strategy | `#strategy` | Conservative / balanced / opportunity strategies and their execution rules | 1 |
| ⑨ | Research page | `research.html` | Pre-registered verdict, how many trading days the forward window still needs, five-horizon skill overview | 3 |
| | **Total** | | | **15** |

### ① Masthead · conclusion

| Sidebar (today's brief + data freshness) and the conclusion |
|:--:|
| <img src="docs/images/screenshots/dashboard.png" width="820" alt="Masthead: the sidebar brief and the day's conclusion"> |
| The sidebar permanently shows **today's brief** (gold price, 12-month move, dollar index) and **data freshness** (each block's own date and whether it is current); the main column carries one headline conclusion plus current price / confidence / time frame / advice, and the target-price reference. |

### ② Market

| New York gold and dollar-index quote cards, plus the all-fields snapshot |
|:--:|
| <img src="docs/images/screenshots/market.png" width="800" alt="Market: quote cards and the all-fields snapshot table"> |
| Every price carries its basis (`basis`), source and data as-of; when a source is down the page says so instead of substituting a built-in series. |

### ③ Price trend

| The last 100 trading days of New York gold |
|:--:|
| <img src="docs/images/screenshots/price-trend.png" width="800" alt="Market: the last 100 trading days"> |
| The chart lives inside the collapsed "trend" disclosure on the market section (expanded before the shot); its footer states the window length and the source. |

### ④ Bullish vs bearish factors

| Bullish factors | Bearish factors |
|:--:|:--:|
| <img src="docs/images/screenshots/news-analysis-up.png" width="440" alt="Drivers: bullish factors"> | <img src="docs/images/screenshots/news-analysis-down.png" width="440" alt="Drivers: bearish factors"> |
| Each factor with its source and data as-of | The same fields, fetched independently |

> The two sides fetch and refresh independently; one side failing does not affect the other.
> The prompt explicitly says "rather return fewer items than pad the list with common-sense
> inventions"; when nothing can be found the page says "temporarily unavailable" and offers a
> re-run, with no built-in fallback text. Every model response then passes a deterministic
> structure check (max 5 factors / dedupe by id / allowed-id enum / best-effort numeric
> citation); a factor that fails is dropped entirely (`services/factor_validation.py`).

### ⑤ Institutional views

| The four institutions' latest verifiable target price |
|:--:|
| <img src="docs/images/screenshots/institutional-views.png" width="800" alt="Institutional views: target prices and forecast dates"> |
| The `GS` / `UBS` / `MS` / `C` marks are **text badges, not images**: the API's `logo` field is an abbreviation by design, and since 2.0.3 it renders as a badge (it used to be fed to an image tag, which put a broken-image icon in every row). |

> The only verifiable forecast that day was **Morgan Stanley: $4,000 is the support after the
> pullback, with a long-term view of $5,000 in H2 2027** (forecast date 2026-10-01, from real
> coverage inside the 30-day news window). Goldman Sachs, UBS and Citi had no verifiable target
> price in the window, so the page says "no recent forecast" — having all four say "none", or
> inventing numbers for them, are both explicitly unwanted behaviours here.
> Web search is off by default (`LLM_SEARCH_ENABLED=false`): it uses MiMo's plugin-style
> `web_search`, not a generic OpenAI capability. With the plugin disabled the endpoint returns
> `HTTP 400 · web search tool found in the request body, but webSearchEnabled is false`
> (reproducible with `backend/scripts/smoke_llm.py`).

### ⑥ Messages

| High-authority messages in the 24-hour window, ranked by importance |
|:--:|
| <img src="docs/images/screenshots/messages.png" width="800" alt="Messages: high-authority items in the 24-hour window"> |
| Messages are a first-class section in the sidebar (`#messages`): sources are limited to central banks, wire services, industry bodies and specialist financial media; the 24-hour / 7-day / 30-day windows each return the top 10, and every item carries importance, confidence, publish time, source tier and same-story grouping. |

> The sources are all English, so every item shows a **Chinese headline and a 2–3 sentence Chinese
> summary** in its collapsed state (the model compresses only facts already present in the source
> title and summary; the English original is kept verbatim for item-by-item checking); when
> translation fails the page says "Chinese translation unavailable (reason)". If fetching fails,
> the page says so with the reason instead of showing built-in copy.

### ⑦ Quantitative forecast

| 1-year horizon: probabilities, base / target price and the three scenarios | Fair-value decomposition |
|:--:|:--:|
| <img src="docs/images/screenshots/quant-prediction.png" width="440" alt="Quant forecast: 1-year probabilities and scenarios"> | <img src="docs/images/screenshots/quant-fair-value.png" width="440" alt="Fair-value decomposition"> |
| The 1-year **direction is deliberately not published** (with the reason); probabilities, target price, uncertainty and the scenarios are | Fair value vs market price, the deviation, R² and the four blocks |

| Monitor dashboard (22 rows) | Backtest: hit rate, baselines and coverage (1 quarter) |
|:--:|:--:|
| <img src="docs/images/screenshots/quant-monitor.png" width="440" alt="Monitor dashboard (22 rows)"> | <img src="docs/images/screenshots/quant-accuracy.png" width="440" alt="Backtest accuracy, baselines and coverage (1 quarter)"> |
| Six of the 22 rows are information-only: values and observation dates, no bull/bear label | Hit rate, the always-bullish and momentum baselines, Brier / CRPS skill and coverage |

> The quantitative engine calls no LLM: all 14 factors come from free public sources; missing
> factors and indicators are marked "unavailable" with a reason, and fewer than 3 usable factors
> means "forecast unavailable". On the capture day 12/14 factors were usable (geopolitical
> strength and GLD shares lacked samples); forecast and backtest share one horizon tab strip,
> so the shots above are the 1-year and 1-quarter tabs, and the definitions live in the
> "Quant strategy" section. Six of the 22 monitor rows are **information-only** (the second
> round's five series plus the 2.0.2 digest-derived message intensity): none cleared the gates,
> so they show values and dates but no bull/bear label. Stored forecasts keep one row per
> (model version, horizon, as_of): same-day recomputes update in place, a new day appends,
> so the table is the forecast archive.

### ⑧ Investment strategy

| Conservative / balanced / opportunity strategies and their execution rules |
|:--:|
| <img src="docs/images/screenshots/investment-advice.png" width="620" alt="Investment strategy: three strategies and execution rules"> |
| The three strategies line up field by field (position sizing, entry, stop, pros and cons, who it suits); each card ends with its execution steps. |

> The three strategies come from one LLM call; the output budget is `LLM_MAX_TOKENS`
> (default 8192, raise it for your endpoint). Too small a budget truncates the large JSON and
> parsing fails — the page then says "temporarily unavailable" instead of showing a built-in
> strategy; the backend logs `finish_reason` and token usage to make the next diagnosis easy.

### ⑨ Research page (pre-registered verdict + skill overview)

| Verdict (forward window not yet decidable) | How many trading days the forward window still needs |
|:--:|:--:|
| <img src="docs/images/screenshots/research-verdict.png" width="440" alt="Research page: verdict"> | <img src="docs/images/screenshots/research-forward-window.png" width="440" alt="Research page: the forward window countdown"> |
| The verdict counts only independent bets in the forward holdout; the historical holdout is record-only | Per horizon, how many trading days are still missing; below it sits the Beta posterior table (all dashes today, so the shot stops here) |

| Skill overview across five horizons |
|:--:|
| <img src="docs/images/screenshots/research-overview.png" width="800" alt="Research page: skill overview across five horizons"> |
| Direction hit rate, the always-bullish baseline, Brier / CRPS skill scores and interval coverage, horizon by horizon; results that did not clear the gate are listed too. |

> The research page spells out why no edge can be claimed yet: the verdict only counts independent
> bets in the forward holdout (**from 2026-10-03**, after the pre-registration seal). On the capture
> day all five horizons still stood at 0/20 bets — the 1-day horizon needed about 20 more trading
> days, the 5-day about 100 and the 1-year about 5000. The historical-holdout column (from
> 2023-10-02) is explicitly labelled "already seen by the first two rounds — record only" and never
> substitutes for the verdict. The page header also surfaces the **data window** (start/end, trading
> days, years; on the capture day 2000-10-02 → 2026-10-02 · 6538 trading days · about 26 years):
> every number is recomputed from exactly that window (1-hour cache); where the counts disagree with
> the snapshots cited in this README / historical lab reports, the research page wins.

> "Data and methods" is a table of definitions (source, window and algorithm per field) with nothing
> to look at, so it is not among the 15 shots above.

---

## 📐 Quant strategy

This section explains **how "the four layers of drivers" become the numbers on the page**, and
**where those numbers can be wrong**. The factor list, weights, direction priors and freshness
caps are defined in exactly one place — `backend/app/services/quant/definitions.py`; this section
does not restate them, and code wins over prose.

### 1. Four layers, 14 factors

The framework classifies the drivers of the international gold price into four layers:

| Layer | What it maps to | Factors | The question it answers |
|---|---|---|---|
| Monetary policy & rates | real rates, policy path, the dollar | 4 | Is the opportunity cost of holding gold rising or falling? |
| Risk & credit | volatility, credit stress, geopolitics | 3 | What is the market afraid of, and where is money hiding? |
| Supply & demand | central-bank buying, positioning, ETF flows | 3 | Who is really buying, and how much? |
| Market & technicals | momentum, seasonality, alternatives, risk appetite | 4 | What does price inertia itself say? |

Full definitions of the 14 factors (prior `+1` = the factor rising is bullish for gold, `-1` = bearish):

| Factor | Layer | Unit | Source | Prior | Weight 1d/1w/1m/1q/1y | Freshness cap |
|---|---|---|---|---|---|---|
| US 10-year real yield | Monetary policy & rates | % | US Treasury (TIPS real yield curve) | −1 | 0.25 / 0.5 / 1.0 / 1.0 / 0.8 | 7 days |
| Market-implied policy expectation | Monetary policy & rates | % | US Treasury (2-year) − NY Fed (EFFR) | −1 | 0.2 / 0.4 / 1.0 / 0.8 / 0.6 | 7 days |
| 10-year inflation expectation | Monetary policy & rates | % | US Treasury (nominal − real yields) | +1 | 0.1 / 0.2 / 0.5 / 0.5 / 0.4 | 7 days |
| Dollar index | Monetary policy & rates | points | Yahoo Finance (DX-Y.NYB) | −1 | 0.3 / 0.5 / 0.9 / 0.7 / 0.5 | 7 days |
| VIX | Risk & credit | points | Yahoo Finance (^VIX) | +1 | 0.6 / 0.5 / 0.4 / 0.3 / 0.2 | 7 days |
| Credit-market risk appetite | Risk & credit | % (20d) | Yahoo Finance (HYG/IEF ratio) | −1 | 0.5 / 0.4 / 0.3 / 0.2 / 0.2 | 7 days |
| Geopolitical risk strength | Risk & credit | % (news share) | this system's RSS corpus (keyword-intensity proxy) | +1 | 0.5 / 0.5 / 0.4 / 0.3 / 0.3 | 3 days |
| Central-bank gold reserves (China) | Supply & demand | 10k oz | Sina Finance (PBoC official reserve assets) | +1 | 0.2 / 0.4 / 0.7 / 1.0 / 1.0 | 62 days |
| COMEX speculative net long | Supply & demand | contracts | CFTC positioning report (contract 088691) | +1 | 0.8 / 0.7 / 0.4 / 0.3 / 0.2 | 14 days |
| Gold ETF shares (GLD) | Supply & demand | shares | Yahoo Finance (GLD share snapshot, accumulating since collection began) | +1 | 0.3 / 0.4 / 0.5 / 0.7 / 0.8 | 7 days |
| Gold trend momentum | Market & technicals | % (60d) | Yahoo Finance (GC=F close) | +1 | 1.0 / 1.0 / 0.4 / 0.3 / 0.2 | 7 days |
| Seasonality (month's historical mean) | Market & technicals | % (historical mean) | own price series (calendar month, prior years only) | +1 | 0.2 / 0.3 / 0.2 / 0.2 / 0.2 | 7 days |
| Bitcoin (digital-gold narrative) | Market & technicals | points | Yahoo Finance (BTC-USD) | −1 | 0.2 / 0.2 / 0.2 / 0.2 / 0.3 | 7 days |
| Equity risk appetite | Market & technicals | points | Yahoo Finance (SPY) | −1 | 0.5 / 0.4 / 0.3 / 0.2 / 0.2 | 7 days |

Direction priors come from economic reasoning and are **not guaranteed to hold** — the backtest
reports per-factor hit rates and IC (the "factor breakdown" section of the research page), and
the page shows contrary evidence as it is. Besides these 14 factors, the
`factor_observations` table also stores 12 **monitor-only** series (USDCNY, the CNY gold
reference, the TGA balance, RRP, open interest, GVZ, the gold/silver ratio, the copper/gold
ratio, the CFTC net-long share, official daily GPR, GLD close for the benchmark comparison and
the digest-derived message intensity). They never enter composition — see
section 8.

### 2. Five horizons, each with its own dominant layer

The first methodological step is **choose the horizon, then the variables** — the same factor
carries different weights at different horizons:

| Horizon | Label | Real-world span | Dominant layer | Comment |
|---|---|---|---|---|
| 1 trading day | 1d | intraday–1 week | market & technicals → supply & demand | flows, technicals and positioning dominate; macro weighs least |
| 5 trading days | 1w | intraday–1 week | market & technicals → risk & credit | weekly flows and event impulses; macro still secondary |
| 20 trading days | 1m | 1–3 months | monetary policy & rates → supply & demand | policy expectations, data and the dollar dominate |
| 60 trading days | 1q | 1–3 months | monetary policy & rates → supply & demand | policy path and demand structure both matter |
| 250 trading days | 1y | 6–18 months | supply & demand → monetary policy & rates | real-rate cycles, the easing path and central-bank buying dominate; **no direction is published** (it matched "always long" day by day in the holdout) — only the fair-value deviation and the annual calibrated interval |

This is why each of the 14 factors carries five weights instead of one global weight: explaining
tomorrow's gold price with central-bank buying, or next year's with VIX, gets the horizon wrong.

### 3. One calibrated distribution feeds every output (`quant-v7`)

The composite `score` is an **uncalibrated** input — it appears only in the factor table and the
"factor tilt (uncalibrated)" details block. Everything on the page comes out of the same
`engine.build_prediction_frame` exit:

```
signed_z_i = sign_i × z(x_i)                    per-factor direction alignment (5-year rolling z)
score_h    = Σ w_i(h) · signed_z_i / Σ w_i(h)   weights per horizon, renormalised

μ_h        = α + β · score_h                    expanding-window OLS on pairs with s + h ≤ t
scale_h    = std(e_s | s + h ≤ t)               std of walk-forward errors
F̂_h        weighted empirical distribution of recent realised e_s/scale_h; the nominal miss
            rate α is updated online by ACI

interval   = μ + scale · [ F̂⁻¹(α/2),  F̂⁻¹(1−α/2) ]
scenarios  = μ + scale · [ F̂⁻¹(0.25), F̂⁻¹(0.75) ]
p_up       = 1 − F̂( −μ / scale )               same distribution as the interval and scenarios
target     = base price × (1 + μ)               base = COMEX front-month daily close (gold_close)
direction  = sign(μ)                            exactly 0 is reported as "flat"
```

Model version **`quant-v7`**. Six hard conventions:

1. **No look-ahead.** Rolling statistics and regression samples are all shifted before t;
   sources published after the gold close carry `publication_lag_days` in the factor table
   (Treasury yield curve and NY Fed EFFR: 1 business day each; CFTC positioning and central-bank
   reserves are already tagged with their usable date at the source layer) — the engine aligns
   by visibility time, and the displayed age uses the same convention.
   Guard: `backend/tests/unit/quant/test_no_lookahead.py` — replace post-t data with garbage and
   the signal at t must stay bit-for-bit identical.
2. **No "assume unchanged" fallback.** With fewer than 60 regression pairs the horizon is
   "unavailable + reason": no score sign as a stand-in direction, no pretending μ = 0. With fewer
   than 60 realised errors, `scale` falls back to the expanding std of realised h-day returns,
   still using only past data.
3. **Expected return is capped**: `|μ| ≤ EXPECTED_CAP_SIGMAS × expanding std of realised h-day
   returns`. In windows where the score barely moves, the univariate OLS denominator approaches
   zero and β can reach 10⁴ — a real 20-year panel produced +126167% at 60 days. The cap keeps
   displayed targets and intervals from flying off.
4. **Missing factors are renormalised by remaining weights**, never treated as 0; fewer than 3
   usable factors means "forecast unavailable".
5. **Stale means disabled.** Observations past `max_age_days` become NaN in `align_series`: they
   enter no z, no composite and no backtest factor count — no three-month-old number pretending
   to be today's level.
6. **Time flows in one timezone** (`app.utils.timeutil`, default `Asia/Shanghai`).

The probability is **not** `Φ(μ/σ_display)` — that divides by the scale already widened for the
interval, pushing every probability toward 50%. Before 2.0.1 this was exactly the mechanism
behind the negative Brier skill score; now probability and interval are different reads of the
same distribution. `σ_display` still exists, for display only ("equivalent normal scale").

**The interval convention is asymmetric ACI (adaptive conformal inference)**: the nominal miss
rate α updates online as each forecast is issued. 2.0.1 fixed a misalignment that systematically
depressed coverage — α was updated by judging the bet sent h days ago with today's row, which
biases longer horizons more and pushes coverage down. After the fix, development coverage went
76.7% → 79.3% (20d) and 72.6% → 73.6% (60d) as measured through the research API.

### 4. Fair value in four layers

`decompose.py` uses a walk-forward expanding-window OLS:

```
log gold price ~ real yield + log dollar index + log central-bank reserves + VIX
```

and splits the price into **macro anchor + demand premium + risk premium + sentiment residual**.
The display convention lives only in `decompose.py`: demand and risk premia are chained
multiplicatively (the risk premium is applied to "anchor + demand premium"), so both
"anchor + demand + risk = fair value" and "the three blocks + residual = market price" hold by
construction. Regression coefficients at t use only realised samples with `s ≤ t−1`; fewer than
120 samples or a missing regressor returns "unavailable + reason". Deviation = market / fair − 1.

Since 2.0.1 the decomposition **no longer extrapolates beyond the regression's support**: if a
fitted value leaves the `6σ` / `12 log-premium` envelope, that block is reported as
`unsupported_by` and refuses to produce a number — a premium "computed" on inputs the historical
sample never covered is extrapolation noise, not information.

> With this, "is it expensive now" stops being a feeling: it becomes "the market trades X% above
> the model's fair value; of that, how much is demand, how much is risk, how much is sentiment" —
> plus "is this judgement inside the range the model has actually seen".

### 5. Scenario triggers and invalidation

The three scenarios are not hand-written: Base takes the middle 50% of the distribution
(q25–q75 of F̂), Bull and Bear take the top and bottom 25%, so their probabilities always sum to
100%. Each scenario also carries **trigger** and **invalidation** conditions generated from the
horizon's heaviest factor and the 200-day moving average — checkable sentences, not adjectives.
Non-positive scale, a missing base price or no usable factors returns "unavailable + reason"
without blocking the main forecast.

### 6. Backtest conventions: four periods, independent bets, three baselines

The backtest (`backtest.py`) is **walk-forward**: every historical point uses only what was
available then. Since 2.0.1 the sample is cut into four periods first — mixing them would be
evidence laundering:

| Period | Start | Purpose |
|---|---|---|
| development | data start | the only stretch where parameters and candidates may be tuned |
| historical holdout | 2023-10-02 | already seen by the first two rounds; **record only, never a selection basis** |
| forward holdout | 2026-10-02 (pre-registration seal) | the **only** judging window; below 20 independent bets the status is `pending` and the report says how many trading days are still missing |
| full sample | data start | display only; never used for verdicts |

Second, **overlapping samples are not independent evidence**. The 250-day historical holdout has
754 overlapping observations, which at stride = h become **3** genuinely independent bets. Every
skill judgement also reports `independent_bets` (754 / 151 / 37 / 12 / 3 across horizons); too
few samples are labelled "undecidable". Hit rates always sit next to three baselines:

| Baseline | Meaning |
|---|---|
| Always long | ignore every signal and guess up every day |
| Momentum | extrapolate the recent trend |
| Coin flip | 50% |

Measured 2026-10-02 (`quant-v6` conventions, 26-year panel; pending real-stack recomputation after the v7 publication-lag fix):

| Horizon | Development hit | Historical-holdout hit | Always-long (holdout) | Diff | Development coverage | Historical-holdout coverage | Full-sample coverage |
|---|---|---|---|---|---|---|---|
| 1d | 52.5% | 54.6% | 56.4% | −1.7pp | 79.9% | 78.4% | 79.7% |
| 1w | 53.4% | 60.9% | 62.1% | −1.2pp | 80.0% | 77.9% | 79.7% |
| 1m | 54.6% | 68.1% | 68.1% | +0.0pp | 79.0% | 76.9% | 78.8% |
| 1q | 60.8% | 83.4% | 83.4% | +0.0pp | 74.5% | 65.3% | 73.5% |
| 1y | 71.8% | 100.0% | 100.0% | +0.0pp | 61.2% | 28.4% | 58.4% |

Read this carefully: the historical holdout is a three-year one-way gold rally, so "always long"
alone scores 56–100%. At 20 days and beyond the model matches it day by day (+0.0pp); **at 1 day
and 1 week it does worse** (−1.7pp / −1.2pp) — on short horizons it does call down moves, and in
this rally a down call is simply wrong. Its Brier skill score is negative
(−0.006 / −0.029 / −0.096 / −0.388); at 1 year the base rate is 100%, so the constant forecast has
zero loss and the skill score is **undefined** — no number is printed there. A
distribution-level CRPS is reported alongside with its own skill score against the zero-drift
benchmark (Brier scores up/down, CRPS scores how well the whole distribution matches). **That record proves
neither an edge nor its absence — it only proves the historical holdout has been seen.**

From 2.0.2 the research page puts two **first-class KPIs** next to the hit rate:

- **Edge vs always-long with a 95% confidence interval** (`direction_edge_vs_up_ci95`):
  the point estimate is almost always negative in a one-way market; whether the interval
  crosses zero decides whether the edge can be called a result. The interval uses a
  block bootstrap with block length = the horizon, so overlapping samples do not
  artificially narrow it.
- **Dare-to-call-down quality** (`down_call_edge_vs_up`): the number of down calls, their
  hit rate, and the difference against "always long" **on the same down-call days** —
  calling down is easy in a bear market; the difference shows whether the model dares to
  bet against a benchmark that is making money from rallies. With fewer than 30 down
  calls the hit rate is `None`, never "100% of zero calls".

The forward verdict now also prints a **Beta posterior** (fixed uniform Beta(1,1) prior
plus independent-bet counts: mean, 95% credible interval, P(better than always-long))
and the **CRPS** skill score side by side. The selection rules are unchanged — the
posterior only makes "how much independent evidence backs this hit rate" visible.

Hence 2.0.1 moves the
judging window forward, and coverage gaps are audited by volatility bucket (thresholds from the
expanding past distribution only, independent bets inside each bucket, counts reported when
fewer than 30).

### 7. Research bench and pre-registration: improvements must clear the line first

`scripts/quant_lab.py` **freezes the candidate list and the pass lines before running the numbers**,
then evaluates them over three sample periods. The candidates are not arbitrary: baseline B0,
drift D1/D3/D5, composite S1–S4, interval P1–P4, calibration C0/C1/C2, factor-set F1–F4 and
ensemble E0 and multivariate M1/M2 — 27 in total (round four adds five; see the end of this section; defined in one place,
`scripts/quant_lab.py`). The M family (multivariate walk-forward Ridge) is a research-bench
comparison against "compose first, then regress" and does not change the live `quant-v7`.

**The first round (17 candidates, before 2.0) concluded "no conclusion"**: 17 candidates × 5
horizons, none cleared the line on the holdout, and after the engine fixes they are
statistically indistinguishable from each other
(full table: [`docs/specs/2026-10-02-研究台报告.md`](docs/specs/2026-10-02-研究台报告.md)).
**That negative result is the most valuable output of this round**: it redirected the budget from
"keep tuning" to "new information sources and a longer history" — the panel was backfilled to 20
years, evaluation moved to independent bets + HAC, and five new series were wired in (section 8).

The same discipline now has an executable form: the **factor gate layer**
(`backend/app/services/quant/screen.py`, driven by `scripts/screen_factors.py`). Any new factor
must pass three gates before it may enter composition:

1. **Significance**: covariance after de-meaning (not raw correlation) with HAC (Newey–West)
   t-statistics, plus a Bonferroni correction and a hard `|t| ≥ 3` threshold (p-values alone get
   fooled by borderline sampling);
2. **Cross-horizon agreement**: the sign must agree across short/medium/long horizons — one
   significant cell is not enough;
3. **Forward-window confirmation**: after the pre-registration seal
   (`ACTIVE_HOLDOUT_START = 2026-10-02`) the series must accumulate `max(20, ⌈300/h⌉)`
   independent bets; until then the status is `pending` with the number of trading days still
   missing.

Measured on all 255 cells of a 26-year panel: **no signal passed gates ①②**; "reversed
significance" is recorded but never adopted (a pre-committed direction rule — no post-hoc sign
flips), and the list came out empty with the closest entry at `|t| = 2.98`; gate ③ is `pending`
everywhere (about 299 trading days short at 1d/5d, 399 at 20d, 1199 at 60d, 4999 at 250d).
In other words: today no new series deserves a bull/bear label.

**Round three (2.0.1)** pre-registered one candidate, C2 (calibration counted per bet + a lookback
window), with the bar written down first: 60-day development coverage must land in [0.78, 0.82],
the width must not widen, and the cross-bucket coverage spread must stay within 2pp. Measured:

| Horizon | Live B0 coverage | C1 (per bet) | **C2 (per bet + window)** | Width ratio (C2/B0) |
|---|---|---|---|---|
| 5d | 0.7997 | 0.8097 | 0.8161 | 1.054× (widening — vetoed) |
| 20d | 0.7895 | 0.8055 | 0.7984 | 0.991× |
| 60d | 0.7437 | 0.7720 | **0.7679** | 0.881× |

**Verdict: C2 is eliminated.** Its 60-day coverage is 1.2pp short of the pre-registered 0.78, and
the bar does not move for it. The control candidate C0 equals live B0 value for value (proving
the machinery itself has no side effects). The record is in
[`docs/specs/2026-10-02-量化引擎第三轮预注册.md`](docs/specs/2026-10-02-量化引擎第三轮预注册.md);
reproduce with `python scripts/quant_lab.py --group calibration --horizons 20,60`.

**Round four (2.0.2)** pre-registers two research-bench-only groups (registration text in
[`docs/specs/2026-10-03-2.0.2-整改与自动化.md`](docs/specs/2026-10-03-2.0.2-整改与自动化.md),
"第四轮预注册"; definitions implemented once in `backend/app/services/quant/regimes.py`):

- **Three regime candidates** (state switching): R1 real-rate cycle / R2 dollar cycle (hold only
  while the series sits below its 504-trading-day rolling median) and R3 central-bank-buying era
  (hold only while official reserves rose over the last 252 trading days). When the state does
  not hold the score is a neutral 0 (never flipped); the rolling window needs at least 252
  observations and only ever looks backwards.
- **Two benchmark candidates**: G1 = the production benchmark GC=F (control) and G2 = GLD close
  (an ETF with no roll effect). Switching the benchmark switches only the evaluation target; the
  factors and signals stay untouched — it answers "does the conclusion survive a different ruler".

The benchmark convention itself is now stated on the page and in the docs: **the production
benchmark is the GC=F continuous contract and it carries roll effects** (calendar spreads enter
the return; no roll adjustment is applied; the research page exposes a dedicated field for it).
Two "cleaner-looking" alternatives are **not landed** this round: XAUUSD spot (Yahoo chart API
returned 404 on 2026-10-03) and a roll-adjusted continuous series (needs month-by-month contracts
and roll spreads, with no free compliant source) — the reasons live in
`regimes.BENCHMARK_CHOICES`, and no substitute numbers are invented.
Reproduce with `python scripts/quant_lab.py --group regime --group benchmark`.
Neither group enters live signals or the live benchmark before clearing the forward window.

> The honest summary: 2.0.1 did not replace the model with a "looks stronger" version, because
> the evidence does not support one. It made every future improvement clear the line first — and
> made "not there yet" visible by itself.

### 8. Monitor dashboard: 22 water-level rows

`monitor.py` covers **22 rows**. Each row carries frequency, source, current value, signal
(bullish / bearish / neutral / information) and as-of date. Signal rules are deterministic
thresholds centralised in `_rule`; rows without data or without enough history honestly return
"unavailable + reason". Each row updates at its own source cadence (daily / weekly / monthly) —
this is not one uniform refresh:

| # | Indicator | Freq | Unit | Source | Signal rule / note |
|---|---|---|---|---|---|
| 1 | US 10y real yield (TIPS) | D | % | US Treasury TIPS curve | 5-obs change ≤ −0.10pp bullish, ≥ +0.10pp bearish |
| 2 | Breakeven inflation (10y nominal − real) | D | % | US Treasury yield curve | 5-obs change ≥ +0.10pp bullish, ≤ −0.10pp bearish |
| 3 | Dollar index (DXY) | D | pts | Yahoo Finance (DX-Y.NYB) | 5-obs change ≥ +1% bearish, ≤ −1% bullish |
| 4 | Market-implied policy expectation (2y − EFFR) | D | % | US Treasury − NY Fed | 5-obs change ≥ +0.10pp bearish, ≤ −0.10pp bullish |
| 5 | Central-bank gold reserves | M | 10k oz | Sina Finance (official reserves) | MoM increase bullish, decrease bearish |
| 6 | Gold ETF shares (GLD) | D | shares | Yahoo Finance | last two observations: increase bullish (subscription), decrease bearish |
| 7 | CFTC net long (crowding) | W | contracts | CFTC positioning report | net z ≥ +1.5 bearish, ≤ −1.5 bullish |
| 8 | Shanghai gold premium | D | CNY/g | SGE Au99.99 (measured reachable) | information row: SGE close minus the converted international price (gold x USDCNY / 31.1035); the premium has not passed pre-registered gates, so no direction |
| 9 | VIX | D | pts | Yahoo Finance (^VIX) | ≥ 25 bullish, ≤ 15 bearish |
| 10 | Credit appetite (HYG/IEF 20d change) | D | % | Yahoo Finance | ≥ +2 bearish, ≤ −2 bullish |
| 11 | Gold vs 200-day MA | D | USD | own price series | deviation ≥ +0.5% bullish, ≤ −0.5% bearish |
| 12 | USD/CNY | D | CNY | Yahoo Finance (CNY=X) | information only: conversion reference, no direction |
| 13 | CNY gold reference | D | CNY/g | gold close × USDCNY ÷ 31.1035 | information only: price anchor for domestic investors |
| 14 | US Treasury TGA balance | D | USD mn | US Treasury Fiscal Data | 20-obs increase ≥ 50bn bearish, decrease ≥ 50bn bullish |
| 15 | NY Fed reverse repo (RRP) | D | USD 100mn | NY Fed open-market results | 20-obs increase ≥ 5bn bearish, decrease ≥ 5bn bullish |
| 16 | COMEX gold open interest | W | contracts | CFTC positioning report | information only: participation gauge, no direction |
| 17 | Gold implied volatility (^GVZ) | D | pts | Yahoo Finance (^GVZ) | information only: 18-year panel, \|t\| < 0.6 at all horizons |
| 18 | Gold/silver ratio | D | ratio | Yahoo Finance (GC=F ÷ SI=F) | information only: best cell 60d t=+2.30 (iid +10.76), gate not cleared |
| 19 | Copper/gold ratio | D | ratio | Yahoo Finance (HG=F ÷ GC=F) | information only: 250d t=+1.27 over 26 years, gate not cleared |
| 20 | CFTC net long share of open interest | W | % | CFTC positioning report | information only: crowding as a share, 250d t=+0.73, gate not cleared |
| 21 | Geopolitical risk (official daily GPR) | D | pts | Iacoviello & Papaioannou GPR | information only: 20d t=−2.64 (reversed), short of \|t\| ≥ 3, no direction |
| 22 | High-authority message intensity (daily count) | D | items | digest board (13 high-authority sources, counted in-house) | information only: round-four pre-registration candidate, not in this round's signal |

> Rows 17–21 are the second round's five new sources and row 22 is the 2.0.2 digest-derived
> intensity. Whether they carry directional information
> was tested on a 26-year panel through the strict gates (section 7) and none cleared — so these
> six **never get a bull/bear label**, they are water levels only. Rows 12–16 are likewise
> monitor-only series stored in the same table (`factor_observations`) without entering
> composition; order and count are fixed by `monitor.ROW_SPECS` and guarded line by line in
> `backend/tests/unit/quant/test_monitor.py`.

### 9. Data sources and freshness

- **All free, no keys**: US Treasury yield curve and Fiscal Data (TGA), NY Fed RRP and EFFR,
  CFTC positioning reports, Yahoo Finance (DXY / GC=F / SI=F / HG=F / GLD / SPY / BTC-USD /
  ^VIX / ^GVZ / HYG / IEF / CNY=X), Iacoviello & Papaioannou's official daily GPR series,
  Sina Finance (central-bank reserves), the Shanghai Gold Exchange Au99.99 daily series, and this
  system's own RSS corpus.
- **Per-source throttling**: the sync engine gives each source its own 6–24h window and fetches
  increments; one source failing does not affect the others, and the failure reason is written
  into the sync report. The page keeps per-source status (ok / not due / unavailable) in a folded
  "data source status" block instead of spending space on it.
- **Per-factor freshness caps** (last column of the section-1 table): 7 days for daily series to
  cover long holidays, 62 days for monthly ones to cover publication delays. Observations past
  the cap become NaN **at composition time** (not filled forward and then labelled), so "stale"
  really means excluded.
- **Wherever a gold price appears, its last refresh time appears with it** (since 2026-10-03).
  Six places show the international gold price: the sidebar brief, the market section and its quote
  block, the "current price" in today's conclusion, the degraded strategy snapshot, the quant
  "base price", and the fair-value "market price". Each one carries that price's **own** as-of,
  basis and source — the timestamp is a field the backend sends together with the price, never
  derived from the browser clock. When no price is available all four fields are `null` and the page
  says "gold price refresh time unknown (not returned by the backend)" rather than inventing a
  "just now". The wording is assembled in exactly one component
  (`app/src/components/GoldPriceAsOf.vue`), referenced by all six places.
- **Observations have a revision ledger; historical panels can be rebuilt.**
  `factor_observations` is append-only: repeating a fetch for the same `(factor_key, obs_date)` is
  idempotent, and a revised value appends a new observation. Any historical verdict can therefore
  be recomputed with `--as-of 2026-09-01` against the revision state visible that day —
  pre-registration has to be re-checkable, otherwise it is just a slogan. When upgrading an old
  database, `migrate_quant.py` backfills the ledger from existing observations; without it
  `--as-of` would silently return an empty panel, so the migration prints the number of rows it
  is backfilling.
- **Future observations are rejected**: any row whose `obs_date` is later than "today" is
  refused at the door (timezone rule #5), so the backtest can never read data that had not
  happened yet.
- **First backfill defaults to 10 years** (`QUANT_HISTORY_YEARS`, raise it if you like), then
  increments only. To stretch the panel to 20 years in one go, use
  `backend/scripts/backfill_quant.py --apply --years 20`; `--dry-run` only prints what each
  series is missing and writes nothing.

### 10. Known limitations (stated without polish)

1. **The 1-year coverage is still well below nominal.** Development 55.9%, full sample 52.8%,
   historical holdout 28.8% (nominal 80%). Width calibration cannot repair a biased centre (μ),
   and the gap grows monotonically with horizon (development coverage 80.2 / 80.1 / 79.3 / 73.6 /
   55.9% for 1/5/20/60/250 days). This heads the next round's agenda; none of the 20 candidates
   (including round-three C2) changed that.
2. **The forward window is not yet decidable.** The verdict counts only independent bets from
   2026-10-02: 1/20 at 1d, about 19 trading days short; 0/20 at 5d (about 99 short), 20d about
   399, 60d about 1199, 250d about 4999. Until then neither the page nor the research page
   claims "edge" or "no edge".
3. **No directional edge in the historical holdout.** Across the five horizons direction matched
   "always long" day by day (+0.0pp) and the Brier skill score was negative — that record cannot
   serve as a selection basis.
4. **The Shanghai gold premium is now wired up, but it is a level, not a signal.** SGE Au99.99's
   public `Dailyhq` endpoint was measured reachable (2026-10-03) and returns daily quotes from
   2016-12-19; the row value is the SGE close minus the converted international price
   (gold x USDCNY / 31.1035). The premium itself has not passed pre-registered gates, so it is
   shown without direction and stays out of signal composition; if the SGE source is temporarily
   unreachable the row honestly falls back to "unavailable + reason".
5. **Web search is off by default.** It uses MiMo's plugin-style `web_search`, not a generic
   OpenAI capability; with the plugin disabled the endpoint returns `HTTP 400 · web search tool
   found in the request body, but webSearchEnabled is false` (reproducible). To enable it:
   `LLM_SEARCH_ENABLED=true` plus an endpoint with the plugin switched on; while off,
   institutional views fall back to the RSS news window and no doomed request is sent.
6. **Geopolitical risk strength is a corpus proxy** (share of related coverage in recent news),
   not an official index. The official daily GPR series is on the monitor table as an
   information row, but it does not enter composition until it clears the gates; the two are
   never mixed.
7. **No authentication, no multi-tenancy.** Every endpoint is public, including
   `POST .../refresh`, which triggers paid LLM calls.
8. **Not a trading system.** No brokerage, no orders, no custody; every output carries a
   disclaimer.

---

## 🚀 Quick start

### Requirements

| Dependency | Version | Purpose | Check |
|---|---|---|---|
| Node.js | ≥22.22.2 (or 24.15+/26+) | frontend runtime incl. npm. The floor comes from the strictest dependency in the lockfile (jsdom `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0`); Node 22.2.0 runs, but Vite prints a version warning | `node -v` |
| Python | 3.11 - 3.12 | backend runtime | `python --version` |
| SQLite | bundled with Python | storage: single file `backend/goldmind.db`, **zero install, zero config** | nothing to check |
| Google Chrome (or Edge) | any recent version | browser E2E reuses the locally installed Chrome; without Chrome, Windows' built-in Edge works (`E2E_BROWSER=msedge`). Neither path **downloads** Playwright browsers | open Chrome → `chrome://version` |

### Local development (the documented path: zero-config SQLite)

#### 1. Get the code

```bash
git clone https://github.com/JasonBuildAI/GoldMind.git
cd GoldMind
```

#### 2. Install dependencies

**Backend:**

```bash
cd backend

# create a virtualenv (recommended; the .venv below is this one)
python -m venv .venv

# activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# install
pip install -r requirements.txt
```

> **Versions are pinned** (`==`, not `>=`), pinned to the versions the tests actually ran
> against. Loose ranges mean `pip install` can pull a breaking major any day, and you only find
> out in deployment. Same on the frontend — `package-lock.json` is committed, so use `npm ci`,
> not `npm install`.

**Frontend:**

```bash
cd app

# use ci rather than install: strictly lockfile-driven and reproducible
npm ci
```

#### 3. Configure (only the three LLM values are required)

```bash
cd backend
cp .env.example .env
```

Open `backend/.env` and fill in three values. The database needs nothing — SQLite is the default:

```ini
LLM_API_KEY=your_key
LLM_BASE_URL=https://api.deepseek.com/v1   # any OpenAI-compatible endpoint
LLM_MODEL=deepseek-chat
```

Common providers (pick one; the endpoint must speak the OpenAI protocol):

| Provider | `LLM_BASE_URL` | `LLM_MODEL` |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| Qwen | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| Kimi | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| Ollama (local) | `http://localhost:11434/v1` | `qwen2.5:14b` |
| Xiaomi MiMo | `https://api.xiaomimimo.com/v1` | `mimo-v2.6-flash` |

> ⚠️ Keys live only in `.env` (git-ignored): never in the repo, logs or commits. To check your
> environment, run `python scripts/verify_setup.py` (read-only, no DB, no network).
> Every other optional setting (scheduler, rate limits, quant backfill years, web-search switch)
> is commented in `backend/.env.example`; **the defaults just work**.
>
> For a public deployment, set `REFRESH_TOKEN=<random string>`: the seven
> `POST .../refresh` routes then require the `X-Refresh-Token` header (missing or wrong
> returns 401 before any side effect runs). Unset keeps the old open behaviour. Callers
> (curl, deploy scripts, the page) must send the header once it is enabled — see
> [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) section 9.

#### 4. Start it (no initialisation command needed)

```bash
cd backend

# tables, migrations, history backfill and the first analyses are handled by the
# startup bootstrap (idempotent; restart at any time)
python -m uvicorn app.main:app --port 8000
```

Open `http://localhost:8000/health`: `bootstrap.status` walks from `running` to `done` and
`bootstrap.step` shows the phase progress (N of M). Missing data (empty database, short
history, stale news) is backfilled automatically; when the database is already up to date,
each phase reports `skipped` with a reason. The manual scripts (`init_db.py`, `migrate_*.py`,
`backfill_quant.py`, sanity checks, backups) are still shipped but demoted to **optional ops
tools** - see "Fully automatic operation".

#### 5. Run the services

Two terminals — there is **no** `start_all.ps1` one-liner:

```bash
# terminal 1: backend (from backend/)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# terminal 2: frontend (from app/)
npm run dev
```

> You can skip the second terminal and run only the frontend: without a backend the page says
> "API unavailable" and shows no built-in numbers.

**Cold-start expectations:**

- The header shows "initialising (step N of M)"; when the data phases finish the first AI
  analyses start automatically (usually a few minutes - blocks show "in progress", not errors).
- Everything appears by itself - **no** re-run button needs to be pressed. The multi-year
  factor backfill the quant forecast needs happens in the same bootstrap.
- The page polls the market endpoint every 30 seconds (paused while the tab is hidden, with an
  immediate catch-up on return); default limits are 60 req/min (6 req/min for LLM endpoints).
  429 / 5xx / network errors are retried with backoff (429 honours `Retry-After`), so normal
  browsing does not turn the page into a wall of failures.

**URLs:**
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs

#### 6. Zero-key self-check (no LLM key required)

No API key, but still want to run the whole thing? The repo ships a fake OpenAI-compatible
service; with SQLite it drives the entire "news → analysis → cache → page" path without spending
quota or touching the internet.

```powershell
# terminal 1: fake LLM (OpenAI-compatible, pick any port)
cd backend
.venv\Scripts\python.exe scripts\dev_mock_llm.py --port 8099

# terminal 2: SQLite tables + deterministic seed data (offline, repeatable), then point the
# backend at the fake LLM
cd backend
$env:DATABASE_URL = "sqlite:///./goldmind.db"
.venv\Scripts\python.exe scripts\dev_seed_sqlite.py --db goldmind.db
$env:LLM_API_KEY  = "zero-key"                          # placeholder, not a real key
$env:LLM_BASE_URL = "http://127.0.0.1:8099/v1"
$env:LLM_MODEL    = "dev-mock"
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# terminal 3: frontend
cd app
npm run dev
```

Open http://localhost:5173: the five analysis sections show the fake LLM's sample content. The
quant sections compute for real and need real public market data (no key) — if data is missing,
follow the page's "re-fetch" prompt, or seed real history via step 4.

> This is also exactly what `npm run test:e2e` automates. For a real LLM, fill the three values
> in `backend/.env`; environment variables win over `.env`, so the self-check never touches your
> real configuration.

### Optional: MySQL / Docker (not exercised by this repository)

The quick start, gate commands and CI in this README go through **SQLite only** — the only
reproduction path covered by this repo's tests. Two optional MySQL/container assets remain for
people who need them, with **no guarantee they work out of the box at this version**:

- `docker-compose.yml` + `backend/schema.sql`: a three-container setup (mysql / backend /
  frontend). MySQL is initialised from `schema.sql`; the backend's `DATABASE_URL` is injected by
  compose.
- Local MySQL: set
  `DATABASE_URL=mysql+pymysql://user:password@localhost:3306/gold_analysis` in `backend/.env`,
  then `python init_db.py` (the MySQL path creates the database first, then runs `schema.sql`).
- Backups: `python scripts/backup_db.py` does **not** run mysqldump for MySQL — it prints a
  command template and exits 2 (`-p` prompts for the password; it never enters shell history
  or the script). The SQLite path is backed up directly with per-table row-count verification.

> ⚠️ These paths **have not run the same gates** as the default SQLite path; known behavioural
> differences exist (ENUM storage, case-sensitive string comparison, transaction semantics).
> Before relying on them, establish a baseline with
> `GOLDMIND_TEST_DATABASE_URL="mysql+pymysql://root:pw@localhost:3306/goldmind_test" python -m pytest`.

---

## 🤖 Fully automatic operation (2.0.2)

**The only human input is `backend/.env`** (the three LLM settings are required; every other
option has a working default). After that the system creates tables, migrates, backfills,
fetches, analyses, backs up and health-checks itself - no commands to run.

| When | What happens automatically | Where to watch |
|---|---|---|
| Every start | create tables -> apply the migration registry (`schema_migrations`, applied once; SQLite is backed up to `backend/backups/` before DDL) | `/health` -> `bootstrap.migrations` |
| Start with missing data | align the local research long store -> gold / dollar history -> RSS news + authoritative digest -> quant factor history (`QUANT_BACKFILL_YEARS`, resumable) -> factor revision ledger | `/health` -> `bootstrap` |
| Start with LLM configured | the five first AI analyses (bullish / bearish / institutions / advice / summary), gated by input fingerprints and `LLM_DAILY_CALL_BUDGET` | page blocks, `/health` -> `services.ai_config` |
| Running, every 10s | watch `.env`: `LLM_*` appearing / changing hot-reloads the settings (clients and fingerprint cache reset) and triggers one forced analysis round - **no restart** | `/health` -> `config_watch` |
| Running, scheduled | missed windows are caught up (coalesce + misfire); a one-off catch-up run (prices / news / digest) fires ~20s after boot | `/health` -> `services.scheduler` |
| Daily 04:00 | SQLite backup (newest 7 kept) then the data health check; automatic fixes are limited to future-date cleanup and run **only after a backup actually succeeded** | server log `[维护]`; MySQL has no automatic backup (stated honestly) |

- **Degradation**: without an LLM the data layer keeps running and each analysis block shows
  "temporarily unavailable + reason"; fill the three LLM settings into `.env` and the watcher
  reloads and runs one round automatically.
- **Restart-only settings**: non-`LLM_*` changes (e.g. `DATABASE_URL`) are never hot-applied;
  `/health` -> `config_watch.note` says a restart is required.
- **MySQL**: automatic migrations apply; automatic backups do **not** run mysqldump (stated as
  unsupported rather than pretended).
- **Docker**: `backend/docker-entrypoint.sh` only waits for the database and execs uvicorn;
  initialisation is the startup bootstrap's job.

**Optional ops tools** (kept, but no longer part of any required path; skipping them costs no
functionality): `init_db.py`, `scripts/backfill_quant.py`, `scripts/migrate_*.py`,
`scripts/check_data_sanity.py`, `scripts/backup_db.py`, `scripts/verify_setup.py`.

> The revision ledger is the prerequisite for `--as-of` rebuilds. For backfilled rows,
> `recorded_at` is the day the row **entered this system**; historical backfill happens in one
> go, so asking for an earlier date returns an empty panel - that is the **correct** answer, not
> a bug.

## 🧪 Common commands

**The single source of truth for gate commands.** After any change, everything must be green
(the rules are in [`AGENTS.md`](AGENTS.md)).

### Backend

```bash
cd backend

# install (first time)
pip install -r requirements.txt -r requirements-dev.txt

# config-level self-check (read-only: no DB, no network; failures print the fix, exit code 0/1)
python scripts/verify_setup.py

# back up the database: SQLite is copied via the backup API with per-table row-count
# verification (default output backend/backups/, gitignored); MySQL is not run here —
# the script prints a mysqldump template and exits 2 instead of pretending success
python scripts/backup_db.py
python scripts/backup_db.py --out D:/goldmind-backups

# data sanity: future dates / invalid values / cross-store consistency (report only, exit 0/1)
python scripts/check_data_sanity.py
python scripts/check_data_sanity.py --strict   # cross-store drift also fails
python scripts/check_data_sanity.py --fix      # delete future-dated rows (irreversible: back up first!)

# tests — the full gate
python -m pytest

# one layer at a time
python -m pytest tests/unit          # unit: no DB, no network
python -m pytest tests/integration   # integration: in-memory SQLite + fake LLM
python -m pytest tests/e2e           # end-to-end: the real usage order, chained

# optional: rerun under the MySQL dialect (**only if you truly need MySQL**; SQLite is the
# default and the CI convention). ENUM storage, JSON columns and string case-sensitivity all
# differ. Point it at a **separate test database**: the suite truncates every table.
GOLDMIND_TEST_DATABASE_URL="mysql+pymysql://root:pw@localhost:3306/goldmind_test" \
    python -m pytest

# Test-database guard: the database name above **must contain "test"**, otherwise the suite
# refuses to start. The suite drops/clears every table it connects to; on 2026-10-02 it was
# once pointed at the dev database gold_analysis and wiped 9 business tables. Leave it unset
# to use in-memory SQLite (the default, safe path).

# static check: full syntax
python -m compileall -q app

# do the API docs (both languages) still match the router table?
python scripts/gen_api_doc.py --check     # exit code 1 when stale
python scripts/gen_api_doc.py             # regenerate docs/API.md and docs/en/api.md

# database init (SQLite: tables + history; the file is created automatically)
python init_db.py
SKIP_SEED=1 python init_db.py        # tables only, no data (works offline)

# fix enum values in old databases (idempotent; only affects databases created by early schema.sql)
python scripts/fix_enum_columns.py --dry-run
python scripts/fix_enum_columns.py

# one manual factor-sync round (first run backfills QUANT_HISTORY_YEARS, default 10; then increments)
python -c "from app.database import SessionLocal; from app.services.quant.sync import run_sync; db=SessionLocal(); print(run_sync(db, force=True).to_dict()); db.close()"

# stretch the historical panel: 20 years by default; --dry-run prints what is missing, writes nothing
python scripts/backfill_quant.py --dry-run
python scripts/backfill_quant.py --apply --years 20

# quant research bench: pre-registered candidates × horizons × three sample periods (reads the DB)
python scripts/quant_lab.py
python scripts/quant_lab.py --out docs/specs       # output dir (quant_lab.md / quant_lab.csv)
python scripts/quant_lab.py --horizons 20,60       # subset of horizons
python scripts/quant_lab.py --group calibration    # one candidate group (repeatable)
python scripts/quant_lab.py --as-of 2026-09-01     # rebuild the panel as seen that day
python scripts/quant_lab.py --holdout-start 2023-10-02   # reproduce a historical verdict

# factor gate: the three gates over candidates (--include-holdout is off by default, to respect
# the pre-commitment)
python scripts/screen_factors.py
python scripts/screen_factors.py --horizons 20,60 --as-of 2026-09-01
```

### Frontend

```bash
cd app

# install (Vue 3 + Pinia + Vite)
npm ci

# build + type check (vue-tsc) — the full gate
npm run build

# static check
npm run lint

# unit + integration tests (vitest + @vue/test-utils)
npm test

# browser end-to-end (Playwright) — requires npm run build first
npm run test:e2e

# local development
npm run dev

# re-shoot the 15 README screenshots (needs the real stack running: backend 8000 + frontend 5173)
node scripts/capture_screenshots.mjs
# optional: SCREENSHOT_BASE_URL / SCREENSHOT_OUT / SCREENSHOT_BROWSER=chrome|msedge|chromium
#           SCREENSHOT_ONLY=dashboard,market -> re-shoot only those (no need to wait for a full run)

# layout self-check (needs the real stack running): no horizontal overflow at two viewports,
# two columns filling the page, live tokens, no decorative gradients/glow.
# Unit tests run in happy-dom, which has no layout engine, so it cannot see "the page scrolls
# sideways" — that check needs a real browser.
node scripts/verify_layout.mjs
```

### Browser end-to-end tests

`npm run test:e2e` really starts three services and drives a real browser:

1. a fake LLM service (`backend/scripts/dev_mock_llm.py`, OpenAI-compatible, no quota),
2. the real backend (uvicorn + SQLite, seeded by `backend/scripts/dev_seed_sqlite.py`),
3. the production build (`vite preview`, proxying `/api` to the backend).

It reuses the locally installed Chrome and **does not download** Playwright browsers; on Windows
without Chrome, the built-in Edge works (`E2E_BROWSER=msedge`). If your Python is not on `PATH`,
point `E2E_PYTHON` at it:

```powershell
$env:E2E_PYTHON = "path\to\python.exe"
cd app
npm run build
npm run test:e2e              # default: reuse local Chrome

$env:E2E_BROWSER = "msedge"   # no Chrome: use local Edge
npm run test:e2e
```

> The E2E run uses an isolated database and cache directory (`backend/e2e.db`,
> `backend/e2e-cache/`) and never touches your development data; both are git-ignored.

### End-to-end smoke test (real LLM)

```bash
cd backend
python scripts/smoke_llm.py
```

> ⚠️ Requires `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` in `backend/.env` and really spends
> quota. It probes auth, `max_tokens` and Chinese JSON output; web search is probed only when
> `LLM_SEARCH_ENABLED=true` (skipped by default). Results land in
> `backend/scripts/smoke_llm_result.json` (git-ignored).

### Continuous integration (GitHub Actions)

The default branch only accepts green merges: `.github/workflows/ci.yml` runs three parallel
jobs on PRs and pushes to `main`, using exactly the gate commands above —

| Job | Runs | Environment |
|---|---|---|
| `Backend (pytest)` | `python -m pytest` | Python 3.11 + in-memory SQLite (no MySQL) |
| `Frontend (lint + test + build)` | `npm run lint` / `npm test` / `npm run build` | Node 22 |
| `Browser E2E (Playwright)` | `npm run test:e2e` | Python 3.11 + Node 22 + Chromium + fake LLM |

In CI the E2E job passes `E2E_BROWSER=chromium` into `app/playwright.config.ts` and installs the
browser via `npx playwright install --with-deps chromium`; locally the variable stays empty so
the installed Chrome is reused, or set it to `msedge` for Windows' built-in Edge.

Dependency updates go through `.github/dependabot.yml`: pip / npm / github-actions each open a
small number of PRs weekly, **never auto-merged** — every PR still has to pass the three checks,
and a human decides when to merge.

> Branch protection (required checks, PR-only merges) is a GitHub repository setting, not
> version-controlled; enable it under Settings → Branches. After the workflow has succeeded
> once, tick the three checks as required.

### Troubleshooting

- **httpx raises `Invalid port: ':1]'` or `Missing dependencies for SOCKS support`**
  — the machine has proxy environment variables (`ALL_PROXY` / `HTTP_PROXY` …) or `NO_PROXY`
  contains `[::1]`, which httpx cannot parse. Clear them before running tests:

  ```powershell
  $env:ALL_PROXY=''; $env:HTTP_PROXY=''; $env:HTTPS_PROXY=''; $env:NO_PROXY=''
  ```

- **Tests report `no such table`** — tests use in-memory SQLite, so this should not happen; if
  it does, check whether you bypassed `backend/tests/conftest.py`'s fixtures.

- **Windows console raises `UnicodeEncodeError: 'gbk' codec can't encode ...`** — a GBK console
  cannot print non-GBK characters such as `−` or `≈`. The repo's entry scripts handle this
  contract; for your own one-off scripts use `python -X utf8 script.py`, or write results to a
  UTF-8 file.

- **`--as-of` returns an empty panel** — first check the revision ledger is backfilled:
  `python scripts/migrate_quant.py --dry-run` prints how many rows are missing. Ledger rows from
  the historical backfill carry the backfill day, so earlier dates correctly return empty.

- **Whole sections fail to "analyse / fetch", and a refresh sometimes fixes it** — the error text
  now distinguishes the causes:
  - *Too many requests*: the dashboard polls every 30 s (paused when hidden) and 429s are retried
    with backoff. If it persists, multiple tabs or clients share one backend's rate budget; raise
    `RATE_LIMIT_PER_MINUTE`.
  - *Data tables missing … run `python init_db.py`*: the API answers **503** (no longer a bare
    500) with the fix command, and startup logs a `[启动自检]` line. Rebuild, then backfill.
  - The quant section's "missing gold price series" has one more cause: Yahoo Finance rate-limits
    this host (`YFRateLimitError: Too Many Requests`). The engine then falls back to the locally
    synced `gold_prices` / `dollar_index` tables (source labelled "本地行情表…兜底") instead of
    going dark.

- **Tests refuse to start with "database name does not contain test"** — that is the guard, not a
  bug: the suite drops every table it connects to. Point `GOLDMIND_TEST_DATABASE_URL` at a
  dedicated database whose name contains `test`, or leave it unset for in-memory SQLite.

---

---

## 🗂️ Directory layout

```
GoldMind/
├── app/                          # frontend (Vue 3 + TypeScript + Pinia)
│   ├── src/
│   │   ├── views/dashboard/     # dashboard sections (verdict / market / drivers / messages / quant / strategy / data)
│   │   ├── views/research/      # research page: pre-registered evaluation, verdict window, reliability bins
│   │   ├── components/          # reusable components (incl. hand-drawn SVG charts in charts/)
│   │   ├── layout/              # sidebar (wordmark / nav / brief / freshness) and footer
│   │   ├── services/            # API client and types (api.ts)
│   │   ├── stores/              # Pinia: market / freshness / AI config
│   │   ├── composables/         # useAsyncBlock / useFreshnessBlock
│   │   ├── styles/              # design tokens and base styles (single source of truth)
│   │   ├── entries/             # two entries: dashboard / research page
│   │   └── test/                # fixtures and mount helpers
│   ├── scripts/
│   │   └── capture_screenshots.mjs  # README screenshots: checks real content, never writes blanks
│   └── package.json
├── backend/                      # backend (FastAPI + SQLAlchemy; single-file SQLite by default)
│   ├── app/
│   │   ├── harness/             # **analysis Harness: fixed kernel + declarative skills**
│   │   │   ├── contracts.py     # SkillSpec / ToolSpec / PromptPlan / RunRecord / Generation
│   │   │   ├── registry.py      # skill registry + immutable generation (content-addressed gen-<hash>)
│   │   │   ├── runtime.py       # HarnessRuntime: gate → gateway → parse → validate → ledger
│   │   │   ├── gateway.py       # ModelGateway: the only real model-call entry (budget / retry / count)
│   │   │   ├── tools.py         # ToolRegistry: news_window / price_context / price_window / recent_prices
│   │   │   ├── parsing.py       # one JSON extractor (direct → code fence → brace slice)
│   │   │   ├── ledger.py        # append-only run ledger cache/harness_runs.jsonl
│   │   │   └── skills/          # 6 declarative skills + prompt template source _templates.py
│   │   ├── services/            # business logic
│   │   │   ├── llm_provider.py  # **the only LLM client factory** (OpenAI-compatible endpoints)
│   │   │   ├── llm_gate.py      # input fingerprints and daily call budget
│   │   │   ├── claim_guard.py   # institutional-claim honesty guard (neutral pure functions)
│   │   │   ├── advice_contract.py # investment-advice contract normalisation (neutral pure functions)
│   │   │   ├── news_digest.py   # message board: crawl / deterministic scoring / three-window top 10 (no LLM)
│   │   │   ├── analysis_input.py # shared analysis input packet: dedupe-merge news + price context + capability statement
│   │   │   └── quant/           # quant engine: sources / derive / storage /
│   │   │                        #   sync / engine / decompose / scenarios /
│   │   │                        #   backtest / monitor / screen /
│   │   │                        #   preregistered / stats / service
│   │   ├── routers/             # API routes (incl. harness.py read-only observation endpoints)
│   │   ├── models/ schemas/     # data models and response contracts
│   │   ├── tasks/ scheduler.py  # scheduled tasks (single timezone policy)
│   │   └── utils/timeutil.py    # **the only source of "now" and "today"**
│   ├── scripts/                 # migrations, backfill, research bench, factor screen, doc generation, smoke tools
│   ├── tests/                   # unit / integration / e2e (incl. harness and doc-guard tests)
│   ├── schema.sql               # MySQL (optional path) schema; SQLite uses model create_all
│   ├── goldmind.db              # default SQLite DB (generated at runtime, git-ignored)
│   └── requirements*.txt
├── docs/                         # Chinese docs
│   ├── en/                      # English mirror (one-to-one with Chinese)
│   ├── specs/                   # per-round specs and plans (records, not a second authority)
│   ├── 00-产品方向.md · 10-密钥与隐私.md · 20-前端设计规范.md
│   ├── ARCHITECTURE.md · API.md
│   └── images/screenshots/      # README screenshots (generated by capture_screenshots.mjs)
├── .github/
│   ├── workflows/ci.yml          # CI gate: backend / frontend / browser e2e
│   └── dependabot.yml            # dependency bot
├── AGENTS.md                     # how we work: rules, gates, process
├── CHANGELOG.md / CHANGELOG_EN.md
├── CONTRIBUTING.md / CONTRIBUTING_EN.md
├── README.md / README_EN.md
└── docker-compose.yml            # optional path (not exercised by this repo's tests)
```

---

## 🗺️ Documentation map

The single "what to change → what to read" map. The Chinese version is authoritative; the
English one mirrors it.

| Document | English | Contents | Read it when |
|---|---|---|---|
| [`AGENTS.md`](AGENTS.md) | — (Chinese only) | how we work: rules, gates, process | before touching anything |
| [`docs/00-产品方向.md`](docs/00-产品方向.md) | [`docs/en/product-direction.md`](docs/en/product-direction.md) | what the product should be; **current vs target** | before changing requirements |
| [`README.md`](README.md) | [`README_EN.md`](README_EN.md) | layout, commands, configuration, Harness overview (this file) | when looking for a command or setting |
| [`docs/10-密钥与隐私.md`](docs/10-密钥与隐私.md) | [`docs/en/secrets-and-privacy.md`](docs/en/secrets-and-privacy.md) | key handling rules and the historical leak | before touching config/keys |
| [`docs/20-前端设计规范.md`](docs/20-前端设计规范.md) | [`docs/en/frontend-design.md`](docs/en/frontend-design.md) | frontend visual language: tokens, typography, copy rules | before UI changes |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | [`docs/en/architecture.md`](docs/en/architecture.md) | architecture (section 3 Harness, section 11 quant engine) | before structural changes |
| [`docs/API.md`](docs/API.md) | [`docs/en/api.md`](docs/en/api.md) | API spec (**both generated from the router table**) | before changing endpoints |
| [`CHANGELOG.md`](CHANGELOG.md) | [`CHANGELOG_EN.md`](CHANGELOG_EN.md) | what changed per release | before upgrading |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | [`CONTRIBUTING_EN.md`](CONTRIBUTING_EN.md) | contribution process | before opening a PR |
| [`docs/specs/`](docs/specs/) | — (Chinese only) | per-round specs and plans (records, not a second authority). Quant trail: `2026-10-02-量化策略提升路线图.md`, `2026-10-02-研究台报告.md`, `2026-10-02-量化引擎第三轮预注册.md`, `2026-10-02-量化引擎口径一致性修正.md` | when tracing a decision |

> 📌 `docs/API.md` and `docs/en/api.md` are **not hand-written** — they are generated from the
> FastAPI router table by `backend/scripts/gen_api_doc.py`, and
> `backend/tests/integration/test_api_doc.py` compares them in the gate: change a route without
> regenerating and the gate goes red.

---

## 🔄 Workflow

1. **Collection**: Tencent Finance real-time gold; Sina Finance ICE dollar index; history backfill
   from Sina / Eastmoney / Yahoo; news via RSS
2. **Persistence**: prices, the dollar index and news go into SQLite (single file by default;
   `DATABASE_URL` switches to MySQL)
3. **Analysis**: the five analysis services assemble a `HarnessContext` → `HarnessRuntime` executes it (gate → gateway → parse → validate → ledger) → the result lands back in the service cache
4. **Quant**: public sources → factor observations (current value + revision ledger) → rolling z →
   per-horizon weights → one calibrated distribution → walk-forward backtest and monitor table
5. **Caching**: two levels, in-memory + JSON files (2-hour TTL), surviving restarts and shared
   across processes
6. **Presentation**: the frontend polls the market endpoint every 30s (paused while the tab is hidden); analyses are fetched on
   demand; a stored quant forecast carries the measured skill of its own horizon

---

## 🤖 About the harness skills

Early docs called these five services "LangChain agents"; that never matched the implementation.
Since 2.1.0 they are **Harness skills**: each a declarative single-turn structured analysis, with no
inter-skill messaging and no shared state, executed by `HarnessRuntime` which gates, calls, parses
and records uniformly; every model call goes through `ModelGateway`, and every client is built by
`backend/app/services/llm_provider.py`.

| Skill | Skill module | Host service | Input | Output |
|---|---|---|---|---|
| Bullish factors | `app/harness/skills/bullish_factors.py` | `app/services/bullish_factor_service.py` | last 24h news + gold price | 5 bullish factors + summary |
| Bearish factors | `app/harness/skills/bearish_factors.py` | `app/services/bearish_factor_service.py` | last 24h news + gold price | 5 bearish factors + summary |
| Institutional views | `app/harness/skills/institution_predictions.py` | `app/services/institution_prediction_service.py` | last 30 days of news + (optional) web search | each institution's latest verifiable forecast (date + source) |
| Investment advice | `app/harness/skills/investment_advice.py` | `app/services/investment_advice_service.py` | market state + factors + views | three strategies + risk notes |
| Market summary | `app/harness/skills/market_summary.py` | `app/services/market_summary_service.py` | all of the above | core logic + risks + judgement |
| News translation | `app/harness/skills/news_translation.py` | `app/services/news_translation.py` | untranslated English items | Chinese title + 2–3 sentence brief |

**Model**: decided by `LLM_MODEL` in `backend/.env` (same for the provider — see "Local
development"); the model name in the footer comes from `/health`'s `ai_config` and is never
hard-coded.

**Degradation**: when a data source is unavailable, the model is unconfigured, the budget is spent
or output parsing fails, a skill returns its declared empty shape (`fallback`) with the reason in
the contract; the page honestly shows "temporarily unavailable" and never invents data. Every
degradation can be found in the run ledger with its status and timestamp.

When the frontend has no data it **shows "temporarily unavailable" with the reason** and no
built-in numbers or conclusions. This used to be documentation only: each section carried its
own hard-coded fallback (gold 2823, targets 5400/5000/4500/2700, a 14-point price series …) and
rendered it as real content whenever an API failed. All those constants are gone, and tests pin
"no built-in copy on failure".

**Removed**: the early `backend/app/agents/` package (`BaseAgent` / `MarketAnalyzerAgent` /
`NewsAnalyzerAgent`) was never instantiated anywhere and has been deleted.

---

## ⚠️ Honest statement (implementation boundaries)

This section is for anyone whose expectations come from the project description. The following
capabilities **do not exist**; please do not read the project as if they did:

| Rumoured capability | Reality |
|---|---|
| Multi-agent collaboration | The six Harness skills are **independent single-turn structured analyses**: load data → build prompt → gateway call → parse JSON → validate. Harness is a fixed-kernel execution shell for pluggable skills, not agent orchestration: no tool-calling loop, no inter-agent messages, no autonomous planning |
| RAG / vector search | no vector store, no embeddings, no retrieval step. Prices and news are pasted into the prompt context |
| ReAct reasoning loop | not implemented; no Thought / Action / Observation cycle |
| Live web search | off by default (`LLM_SEARCH_ENABLED=false`). It uses MiMo's plugin-style `web_search`, not a generic OpenAI feature; with the plugin disabled the endpoint returns `HTTP 400 · web search tool found in the request body, but webSearchEnabled is false`, and the service falls back to the RSS news window |
| Sentiment analysis | none: 2.0.2 removed the dead `sentiment` field from `/news` responses and dropped the `/news/sentiment/summary` endpoint (the DB column and its filter stay for history); the page shows no sentiment conclusions |
| Redis / message bus / WebSocket / K8s / WAF / auth middleware | none. Caching is in-memory + JSON files; the run ledger is a local JSONL file |
| Trade execution | no broker, no orders, no custody |
| A quant forecast with a statistical edge | **the forward window is not decidable yet** (1/20 bets at 1d, 0/20 elsewhere). In the historical holdout the direction matched "always long" day by day (+0.0pp) with a negative Brier skill score; the page and the research page report this as-is instead of overselling the model |

**"A section says unavailable" is designed behaviour, not a bug**: reasoning models share
`LLM_MAX_TOKENS` (default 8192) between thinking and output. That budget truncates large JSON
such as the three-strategy payload, parsing fails, and the section honestly reports
"investment strategy unavailable" instead of showing a fabricated strategy (old versions pinned
4096, so this section stayed empty for a long time. Raising `LLM_MAX_TOKENS` on the deployment
side fixes it; 32768 returned reliably during this repo's development). Endpoints also carry
content filters and occasionally return `finish_reason=content_filter` (message: "The request
was rejected because it was considered high risk"); the backend retries once and then reports
"unavailable", and `finish_reason` plus token usage are in the logs for diagnosis.

**Why so verbose**: the project's core promise is "**no fabrication**". When a source or a search
is unavailable, it says so and why — instead of letting the model invent institutional target
prices, central-bank purchases or price levels from memory. Better an honest "data unavailable"
than a confident lie.

---

## 🤝 Contributing

All forms of contribution are welcome! See the
[contribution guide](./CONTRIBUTING_EN.md) ([中文](./CONTRIBUTING.md)) to get involved.

### Contributors

<a href="https://github.com/JasonBuildAI/GoldMind/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=JasonBuildAI/GoldMind" alt="Contributors" />
</a>

---

## 📄 License

Released under the [MIT License](./LICENSE).

---

## 🙏 Acknowledgements

- Any OpenAI-compatible LLM endpoint (development used [Xiaomi MiMo](https://platform.xiaomimimo.com/)) — language model and web-search capability
- [FastAPI](https://fastapi.tiangolo.com/) — high-performance web framework
- [Vue 3](https://vuejs.org/) — frontend UI framework (with Pinia and Vite)
- US Treasury, NY Fed, CFTC, Yahoo Finance, Sina Finance and Iacoviello & Papaioannou (GPR) — key-free public data

---

## 📧 Contact

Questions, suggestions or collaboration ideas:

- 🐛 **Issues & ideas**: please open a [GitHub Issue](https://github.com/JasonBuildAI/GoldMind/issues)

---

<p align="center">
  <sub>Built with ❤️ by <a href="https://github.com/JasonBuildAI">JasonBuildAI</a></sub>
</p>