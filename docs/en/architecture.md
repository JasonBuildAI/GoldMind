# GoldMind Architecture

> 🌐 [中文](../ARCHITECTURE.md) | **English**

This document describes the **current implementation**. For what the product should do, see
[`product-direction.md`](./product-direction.md); for commands and configuration,
[`../../README_EN.md`](../../README_EN.md); for the API spec, [`api.md`](./api.md).

> This file was once a 765-line "enterprise architecture whitepaper" where much of the content
> (Redis, message bus, WebSocket, K8s/Istio, WAF, auth middleware, a RAG engine) **does not exist**
> in this project. It is rewritten to match the implementation: **every fact has one authority**,
> and the capability list lives in `product-direction.md`. Since 2.1.0, the analysis layer in
> section 3 is a **Harness architecture** (fixed kernel plus declarative skills).

---

## 1. Components

```
┌──────────────┐   /api/**   ┌──────────────┐            ┌─────────────────────┐
│  browser     │ ──────────► │  FastAPI     │ ─────────► │ SQLite (default)    │
│  Vue 3       │             │  (uvicorn)   │            │ or MySQL (optional) │
└──────────────┘             └──────┬───────┘            └─────────────────────┘
                                    │
                          HarnessRuntime (the only analysis execution path)
                          prepare → gate → gateway → parse → validate → ledger
                                    │
                          ModelGateway (the only real model-call entry)
                                    │
                          llm_provider (the only client factory)
                                    ▼
                             ┌──────────────────┐
                             │ any OpenAI-      │
                             │ compatible       │
                             │ endpoint         │
                             └──────────────────┘
```

The frontend **always uses relative paths** `/api/**`:

- in development `vite.config.ts`'s `server.proxy` forwards to `localhost:8000`
- in production `app/nginx.conf`'s `location /api/` forwards to `backend:8000`

So the browser makes no cross-origin requests and CORS only needs local dev origins.

---

## 2. Directory layout

```
GoldMind/
├── AGENTS.md              how we work: rules, gates, process
├── README.md              layout, commands, configuration (single source of truth)
├── docs/
│   ├── 00-产品方向.md      what the product should be; current vs target
│   ├── 10-密钥与隐私.md    key rules and the historical leak
│   ├── ARCHITECTURE.md    this file
│   └── API.md             API spec
├── app/                   frontend (Vue 3 + Pinia + Vite; visual and copy rules in docs/20-前端设计规范.md)
│   ├── src/views/dashboard/  seven dashboard sections: verdict / market / drivers / messages / quant forecast / strategy / data
│   ├── src/views/research/   research page, eight sections: verdict / forward holdout / coverage / diagnostics / regimes / factors / benchmarks / sync
│   ├── src/components/    section primitives (SectionBlock / StateBlock / DataTable / quote / hand-drawn SVG charts …)
│   ├── src/layout/        sidebar (wordmark / nav / brief / freshness) and footer
│   ├── src/styles/        design tokens and base typography
│   ├── src/services/api.ts  the only HTTP exit
│   ├── src/stores/        Pinia: market polling / freshness / AI config
│   ├── src/entries/       two entries: dashboard (index.html) and research page (research.html)
│   └── e2e/               Playwright end-to-end tests
└── backend/
    ├── app/
    │   ├── main.py        app entry, rate limit, CORS
    │   ├── config.py      all settings (pydantic-settings)
    │   ├── database.py    engine and session (SQLite by default; MySQL optional)
    │   ├── models/        ORM definitions (table list in section 6)
    │   ├── harness/       analysis-layer Harness (fixed kernel + declarative skills, see section 3)
    │   │   ├── contracts.py / parsing.py / tools.py / gateway.py /
    │   │   ├── ledger.py / registry.py / runtime.py
    │   │   └── skills/    six built-in skills and _templates.py (prompt template source of truth)
    │   ├── routers/       API routes (incl. harness.py read-only observation endpoints)
    │   ├── services/      business logic (llm_provider / llm_gate / claim_guard / advice_contract /
    │   │                  quant/ …; analysis services keep their data / cache / persistence seams)
    │   ├── tasks/ scheduler.py  scheduled tasks and timezone policy
    │   └── utils/         timeutil / rate_limit / refresh_auth …
    ├── scripts/           smoke_llm / dev_mock_llm / dev_seed_sqlite / quant_lab / gen_api_doc …
    └── tests/             unit / integration / e2e (incl. test_harness.py)
```

---

## 3. Harness architecture (analysis layer)

**This is not a multi-agent system, and not a fixed pipeline framework (nor the "LangChain"
early docs claimed).** Since 2.1.0 every LLM analysis capability runs as a **declarative skill**
on one fixed kernel — a harness design borrowed from Hearth OS: **the kernel is fixed,
capabilities plug in**. Execution stays deliberately simple: each run is one **single-turn
structured analysis**; there is no multi-step ReAct loop and skills never talk to each other.

### 3.1 The kernel (fixed, not replaceable)

| Part | File | Responsibility |
|---|---|---|
| Contracts | `app/harness/contracts.py` | `SkillSpec` / `ToolSpec` / `PromptPlan` / `ParseOutcome` / `HarnessContext` / `RunRecord` / `Generation` / `Skill` protocol; pure data and Protocol, no FastAPI / SQLAlchemy / LLM client dependency |
| Registry & generation | `app/harness/registry.py` | `SkillRegistry` + `ToolRegistry`; hashes the skill list, tool list and every skill's prompt digest into a content-addressed `gen-<16hex>`, producing an **immutable `Generation` snapshot**; process-level singletons `get_registry` / `get_runtime` / `get_generation` |
| Runtime | `app/harness/runtime.py` | `HarnessRuntime.execute(skill, ctx, force)`: the only execution path, see 3.2; never raises by default and degrades to `skill.fallback(ctx)`; `raise_errors=True` exists only for callers that need the failure reason (the news translation report) |
| Model gateway | `app/harness/gateway.py` | `ModelGateway`: the **only entry** for real model calls; wraps `llm_provider.invoke_with_retries`, reports the call count, keeps call counters and links with the `llm_gate` daily budget |
| Tools | `app/harness/tools.py` | `ToolRegistry`: four read-only data tools `news_window` / `price_context` / `price_window` / `recent_prices`; skills call them via `ctx.tool(id, **kwargs)` and the call names are recorded in the ledger |
| Parsing | `app/harness/parsing.py` | `extract_json_object`: direct parse → code fence → outer-brace slice, one extractor for every skill |
| Ledger | `app/harness/ledger.py` | append-only run ledger `CACHE_DIR/harness_runs.jsonl` (last 400 lines kept), `record_run` / `recent_runs` / `summarize_runs` |

### 3.2 The fixed flow of one run

```
skill.prepare(ctx)               skill loads data via tools / params and builds the prompt, or decides to degrade before calling
  └─ blocked? ── yes ──► return degraded result (no model call), ledger status=blocked:*
llm_gate.prompt_fingerprint      sha256 after replacing declared volatile values
  └─ not forced and input unchanged ──► reuse cache, ledger status=skipped_unchanged
gateway.invoke(llm, prompt)      the only real model call: budget / retry / call counting
  └─ budget spent / not configured / call error ──► skill fallback, ledger budget_exceeded / not_configured / unavailable
skill.parse(response, ctx)       shared JSON extraction + skill-specific validation / sanitising
  └─ parsed and has_content ──► record fingerprint and write cache (empty shells never record a fingerprint and are retried)
ledger RunRecord                 run_id / skill / generation / status / duration / calls / fingerprint / tools
```

Ledger statuses: `succeeded`, `skipped_unchanged`, `degraded`, `blocked` (prefixed such as
`blocked:no_news`), `budget_exceeded`, `not_configured`, `unavailable`, `error`. Every
degradation is traceable in the ledger with its timestamp and reason.

`HarnessContext` carries `db`, `params`, `llm` (an explicit instance), `llm_factory` (a lazy
factory callback), `cache` and `tool_calls`. `llm_factory` guarantees that paths which must not
call the model never construct a client early (construction raises when unconfigured), and tests
that replace a service's `llm` attribute (spies) keep working.

### 3.3 The six built-in skills

Skills live in `app/harness/skills/`; each module implements the `Skill` protocol four ways:
`spec` (`SkillSpec`: id / title / tools / cache_key / temperature / uses_fingerprint_gate / requires_content),
`prompt_digest()`, `prepare(ctx) -> PromptPlan`, `parse(response, ctx) -> ParseOutcome` and
`fallback(ctx) -> dict`.

| Skill id | Module | Tools | Output | Host service |
|---|---|---|---|---|
| `bullish_factors` | `skills/bullish_factors.py` | `news_window`, `price_context` | up to 5 bullish factors + summary | `services/bullish_factor_service.py` |
| `bearish_factors` | `skills/bearish_factors.py` | `news_window`, `price_context` | up to 5 bearish factors + summary | `services/bearish_factor_service.py` |
| `institution_predictions` | `skills/institution_predictions.py` | `news_window` | each institution's latest verifiable forecast (date + source) | `services/institution_prediction_service.py` |
| `investment_advice` | `skills/investment_advice.py` | `news_window`, `price_window`, `recent_prices` | three strategies + risk notes | `services/investment_advice_service.py` |
| `market_summary` | `skills/market_summary.py` | — (input assembled by the caller) | core logic + risks + overall judgement | `services/market_summary_service.py` |
| `news_translation` | `skills/news_translation.py` | — | English title/summary → Chinese title + 2–3 sentence brief | `services/news_translation.py` |

- The five analysis services **keep every public seam**: class names, `GATE_KEY`, `_ANALYSIS_KEY`,
  cache keys and response contracts are unchanged; a service builds a `HarnessContext`, calls
  `get_runtime().execute(Skill(), ctx, force=force)`, then adds its own response metadata.
- Prompt templates live in one source of truth, `skills/_templates.py`; skills no longer inline prompts.
- Pure functions were extracted into neutral modules: `services/claim_guard.py` (institutional
  claim honesty guard) and `services/advice_contract.py` (advice contract normalisation); the
  original services re-export the same names.
- `news_translation.translate_pending()` uses `execute(..., force=True, raise_errors=True)`;
  each translation batch contains new items, so the fingerprint gate is off
  (`uses_fingerprint_gate=False`, `requires_content=False`).

### 3.4 How the kernel enforces the promises

| Promise | Kernel implementation |
|---|---|
| Never call the model without news | the skill's `prepare` returns `PromptPlan(blocked=True, blocked_status="blocked:no_news")`; the runtime returns before the gateway |
| Never pay twice for unchanged input | the runtime calls `llm_gate.prompt_fingerprint` and `gate.skip_if_unchanged`; `force=True` bypasses it |
| Retry failed parses | only `parsed_ok and (has_content or not requires_content)` triggers `gate.record` and the cache write |
| No invented content on an exhausted budget | the gateway raises `LLMBudgetExceeded` → ledger `budget_exceeded` → return `fallback` |
| Never cache dirty factors | the skill's `parse` runs the four-layer `services/factor_validation.py` checks; losing all factors yields `has_content=False` |
| Never fabricate institutional data | the `market_summary` skill's `parse` calls `claim_guard.sanitize_institution_claims` |
| Traceability | every run is appended to `harness_runs.jsonl` with its `generation`; read-only endpoints in 3.5 |

### 3.5 Generations and read-only observation endpoints

- **Generation**: `gen-<16hex>` is the content hash of the skill list + tool list + each skill's
  prompt digest; change one prompt word and the generation changes.
- `GET /api/gold/harness`: current generation, skill/tool counts, ledger summary (status mix,
  calls in the last 24 hours, latest run).
- `GET /api/gold/harness/skills`: skill manifest with each skill's `manifest_entry`.
- `GET /api/gold/harness/runs?limit=20`: recent runs (`limit` 1–200).
- All three are read-only: no model calls, no ledger writes.

### 3.6 Adding a skill

1. Add a module in `app/harness/skills/` defining `SPEC = SkillSpec(...)` and implementing `prepare / parse / fallback`;
2. for new data, register a tool in `tools.py` first (tools are read-only and unit-testable);
3. register it in `register_builtin_skills` in `skills/__init__.py`;
4. the new generation includes it automatically and `/api/gold/harness/skills` shows it — no runtime, router or scheduler changes.

### 3.7 Behaviour on a cache miss

`GET .../xxx-ai` **never** calls the model when the cache is empty: it returns the empty-shape
default and triggers one background analysis, with `metadata.status = "analyzing"` in the
response. Only `POST .../refresh` or scheduled jobs make real model calls. The frontend uses a
single line of copy to distinguish "real analysis" from "default content".

### 3.8 Analysis input and deterministic validation

News and price context are assembled into one shared "analysis input packet" by
`services/analysis_input.py` (`build_analysis_input`: `news_items` / `news_block` / `price` /
capability statement); bullish/bearish factors, institutional views, investment advice and the
market summary consume the same entry. Every prompt states explicitly "single turn, no web,
no tools; say so when data is missing" so the model does not fill numbers from memory.
Factors returned by the model also pass the deterministic structure checks in
`services/factor_validation.py`: at most 5 items, dedupe by id/title, ids must be in the allowed
set, numbers in the body must appear in the reference news (best effort). Failing factors are
dropped whole; if all are dropped the result degrades to the empty structure and no half-dirty
data is written to cache or database.

---

## 4. LLM integration

Every client must be constructed by `app/services/llm_provider.py`, the **only client factory**;
every real model call must go through `ModelGateway` in `app/harness/gateway.py`, the **only call
entry** (skills never hold a client; `ctx.llm` in the runtime exists for test injection only).
Changing provider, endpoint or model means editing `config.py` or `.env`.

Key points:

- **Explicit httpx clients** (`http_client` + `http_async_client`, `trust_env` controlled by
  `LLM_TRUST_ENV`). If the host sets a SOCKS proxy or `NO_PROXY` contains `[::1]`, httpx raises
  during **construction**; `ChatOpenAI` prepares both sync and async clients, so passing only the
  sync one still builds a default async client that reads the environment. The exception used to
  be swallowed by the caller and replaced with defaults, showing "analysis on the page" while
  no model was ever called.
- **`web_search` stays off by default**: it is a MiMo plugin feature (not a generic OpenAI
  capability) that must be enabled on the endpoint and with `LLM_SEARCH_ENABLED=true`; when it
  is not enabled the endpoint returns `HTTP 400 · web search tool found in the request body, but
  webSearchEnabled is false` (measured in `scripts/smoke_llm.py`). Search failure falls back to
  database and RSS — **no fabricated data**.
- **Call gates (`services/llm_gate.py`)**: both valves serve one purpose — paid calls are only
  spent where there is new information. The Harness runtime enforces them before the gateway.
  1. **Input fingerprint**: volatile values explicitly declared by the caller (`PromptPlan.volatile`,
     such as the `current_time` each service puts into its prompt) are replaced with placeholders
     and hashed (sha256). If the fingerprint matches the last **successful output** and the cache
     is alive → reuse the cache, no model call. A fingerprint is recorded only after a successful
     parse with content; failures are retried next time. `force=True` (an explicit `POST .../refresh`)
     bypasses the gate; the scheduler's `refresh_analysis_sync` is gated by default.
  2. **Daily budget**: `config.LLM_DAILY_CALL_BUDGET` (default 200, ≤0 = no cap). Counting happens
     right before the real `invoke` inside `llm_provider.retry_on_content_filter`, so failures and
     content-filter retries count too; once exhausted `LLMBudgetExceeded` is raised, the runtime
     records `budget_exceeded` and returns the skill's `fallback` — **never invented content**.

  State lives in `CACHE_DIR/llm_gate.json` (same directory as CacheManager, git-ignored); dates
  follow `timeutil.today()`. Processes each read and write their own view, so the budget is a
  rough cap rather than a billing system — the endpoint's invoice is authoritative. Guards:
  `tests/unit/test_llm_gate.py` (key pairs `GATE_KEY == Service._ANALYSIS_KEY` aligned with skill
  `cache_key`), `tests/unit/test_harness.py` (15 runtime and ledger cases).

---

## 5. Caching

Two levels, implemented in `services/cache_manager.py`:

| Level | Where | Notes |
|---|---|---|
| Memory | in-process dict | fastest; not shared across processes |
| File | `CACHE_DIR/*.json` | atomic write (temp file + rename); survives restarts |

TTL is defined by two constants (`services/cache_manager.py`):

| Constant | Value | Purpose |
|---|---|---|
| `AI_ANALYSIS_CACHE_TTL` | 7200 (2 hours) | the five AI analysis results |
| `REALTIME_PRICE_CACHE_TTL` | 30 | real-time quotes (cache for one external quote fetch) |

**The analysis cache TTL must be >= the scheduler refresh interval.** When the cache expires,
**one user request triggers one on-demand paid LLM analysis** (see each service's
`get_xxx(use_cache=True)`), while the scheduler refreshes the same result on
`UPDATE_AI_ANALYSIS_CRON` anyway:

```
TTL >= refresh interval  ->  the scheduler has already written fresh results, no extra spend
TTL <  refresh interval  ->  every cycle pays for one extra analysis
```

Institutional forecasts once used **3600** (1 hour) while the scheduler refreshed every
**2 hours** — one wasted analysis per cycle. Now all five services share one constant and
`tests/unit/test_cache_ttl_vs_schedule.py` parses the cron and guards the relationship.

`CACHE_DIR` is configurable (default `backend/cache`), tests use their own directory. The run
ledger `harness_runs.jsonl` also lives there (append-only, last 400 lines kept). Cache files and
the ledger are **not committed** (`.gitignore`).

---

## 6. Data model

| Table | Purpose |
|---|---|
| `gold_prices` | gold OHLC, `date` unique |
| `dollar_index` | dollar index, `date` unique |
| `gold_news` | news; `published_at` indexed |
| `news_digest_items` | high-authority message-board items (storage isolated from `gold_news`); `url` is `TEXT` (Google News links exceed 500 chars in practice, `VARCHAR(500)` failed whole batches on MySQL; old databases migrate with `scripts/migrate_news_digest_url.py`), dedupe via a 191-char prefix index, `published_at` indexed |
| `market_factors` | bullish/bearish factors (split by `type`) |
| `institution_views` | institutional views; `as_of_date` / `source` record when each forecast was last verified and where the lead came from (`web_search` / `news_scan` / `legacy`); old databases migrate with `scripts/migrate_institution_views.py` (add columns/backfill only, never deletes rows) |
| `predictions` | quant engine (`services/quant/service.py`) forecast archive: one row per `(model version, horizon, as-of date)` — recomputed in place on the same day, appended across days; carries direction, horizon, base price, target price, score, expected return, uncertainty and model version |
| `factor_observations` | quant factor observations, `(factor_key, obs_date)` unique; only successful observations are stored, failures are explained in the sync report |
| `factor_observation_revisions` | **append-only revision ledger** for factor observations: one row per write (first seen or revised) with `recorded_at` (project timezone). It is what makes rebuilding the panel "as it was visible then" possible (`storage.load_series_as_of`, research bench `--as-of`) and pre-registered verdicts reproducible |
| `model_evaluations` | walk-forward backtest results (hit rate / benchmark comparison / Brier / per-factor metrics), appended per evaluation |

> `update_logs` was deleted: nothing wrote, read or exposed it, and the product direction never
> listed it as a target — a pure dead table. Likewise, `schema.sql` vs models is guarded by
> `tests/unit/test_schema_matches_models.py` — the two schemas once disagreed on enum values,
> and MySQL ENUM comparison is case-insensitive, producing "writes succeed, reads fail".

The engine defaults to SQLite (single file `backend/goldmind.db`) and also supports MySQL:
SQLite needs `check_same_thread=False` and in-memory DBs need `StaticPool`, otherwise each
connection sees its own empty database. `init_db.py` uses model `create_all` on SQLite and only
on MySQL first creates the database and then runs `schema.sql`.

> Tests default to in-memory SQLite; to verify MySQL, point `conftest.py`'s
> `GOLDMIND_TEST_DATABASE_URL` switch at a dedicated test database and run the same suite again
> (the tests clear all tables). The two differ in enum storage, JSON columns and string case
> comparison.
>
> **Hard guard** (added after the 2026-10-02 incident): the database name in that URL must
> contain `test` (same for SQLite files), otherwise the tests refuse to run at import time and
> name the database — the cases call `drop_all`, and the incident was exactly this URL pointing
> at the development database `gold_analysis`, wiping 9 business tables in one session.
> Implementation: `backend/tests/safety.py`.

---

## 7. Configuration

All settings live in `app/config.py` and can be overridden by environment variables. Common ones:

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///backend/goldmind.db` | single-file SQLite by default, zero install; can point at MySQL (optional, not exercised by this repo) |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | — (must be filled) | LLM access; any OpenAI-compatible endpoint, configured only when all three are set |
| `LLM_MAX_TOKENS` | `8192` | per-call output cap shared by reasoning and answer |
| `LLM_DAILY_CALL_BUDGET` | `200` | daily model-call budget (≤0 = no cap); once spent, skills degrade to "temporarily unavailable" |
| `LLM_SEARCH_ENABLED` | `false` | plugin-style web-search switch (ineffective unless enabled on the endpoint) |
| `LLM_TRUST_ENV` | `false` | whether to read host proxy environment variables |
| `CACHE_DIR` | `backend/cache` | file cache directory (holds gate state and the `harness_runs.jsonl` run ledger) |
| `NEWS_RSS_SOURCES` | four built-in sources | format `name\|URL,name\|URL` |
| `NEWS_DIGEST_SOURCES` | 13 built-in high-authority sources | message-board pool, format `name\|URL\|tier\|relevance`; empty uses the built-in default pool |
| `NEWS_TRANSLATE_ENABLED` | `true` | message-board Chinese translation switch; off means no LLM call at all (page shows English + reason) |
| `NEWS_TRANSLATE_BATCH` | `30` | max items per translation batch (= visible items across three windows); leftovers continue next round |
| `CORS_ALLOW_ORIGINS` | local dev origins | never `*` |
| `RATE_LIMIT_PER_MINUTE` | `60` | per-IP cap for ordinary endpoints |
| `RATE_LIMIT_AI_PER_MINUTE` | `6` | cap for endpoints that call the LLM |
| `SCHEDULER_ENABLED` | `true` | master switch for scheduled tasks |
| `SCHEDULER_TIMEZONE` | `Asia/Shanghai` | **the single timezone policy for the whole project**, see below |

### Timezone policy

`SCHEDULER_TIMEZONE` is not just the cron timezone; it is **the project's time policy**:

> Data is converted to it the moment it enters the system, and converted back only when it leaves.

This rule is not perfectionism — two real incidents forced it, both visible only in certain
deployments:

| Incident | Symptom |
|---|---|
| A scheduled task took "today" via `datetime.now().date()` | cron fired in UTC+8, the container defaulted to UTC, and the same quote was recorded on **the previous day** in Docker |
| RSS `published_parsed` is UTC and was stored via `datetime(*parsed[:6])` | the DB held UTC wall time while reads assumed local time — the "last 24 hours" window actually covered **about 32 hours** |

The same root cause appeared in the frontend: `new Date().toISOString().split('T')[0]` gives a
**UTC date** — between 00:00 and 08:00 UTC+8 it returns yesterday and the real-time dollar index
silently stopped updating.

Existing entry points (do not invent new ones):

| Need | Use |
|---|---|
| backend "now" / "today" | `app.scheduler.scheduler_now()` / `scheduler_today()` |
| external timestamps (RSS UTC struct_time) | `app.services.news_service.to_local_naive()` |
| source-reported trading date (string) | `app.scheduler.parse_source_date()` |
| frontend "is this today" | **do not compute it** — use the trading-date field the backend sends (e.g. `DollarRealtime.date`) |

Forbidden: `datetime.now().date()` for "today", `datetime.utcnow()`,
`new Date().toISOString()` for dates. Tests must build scenarios from fixed instants, never from
the wall clock — this machine is UTC+8, where many timezone bugs **cannot be reproduced**.

### Price basis and refresh time (as-of)

The same "gold price" has different bases on the page; basis names and Chinese labels are
defined once in `app/services/price_basis.py` (`realtime` live quote / `close` daily close /
`quant_basis` quant base). Since 2026-10-03 a second rule applies: **a price and its refresh
time must ship from the same source and instant**.

- Six places show the international gold price: the sidebar brief, the market section and quote
  block, the verdict's "current price", the strategy fallback snapshot, the quant forecast base
  price, and the fair-value "market price".
- The backend gives each place **its own** as-of:
  `GET /api/gold/stats`'s `price_as_of` (from the quote itself),
  `GET /api/analysis/market-summary-ai`'s `price_as_of` / `price_basis` /
  `price_basis_label` / `price_source` (written through one `_apply_price_meta` in **all three
  response branches** — new numbers with a stale timestamp mislead more than no timestamp),
  the strategy fallback snapshot's `as_of` / `basis` / `basis_label` / `source` (the last daily
  close of the window), and the quant forecast's `as_of` / `price_basis` (last `gold_close` point,
  already present).
- **When no price is available all four fields are `null`**, and the page says "gold price refresh
  time unknown (backend did not return it)" — never fabricate "just now" from `datetime.now()` or
  the frontend clock.
- Frontend wording is defined in one component (`app/src/components/GoldPriceAsOf.vue`) used in six places.
- Guards: `backend/tests/unit/test_price_asof_exposure.py` (same fields in three branches, null
  when missing, labels only from `price_basis`), `app/src/components/__tests__/GoldPriceAsOf.test.ts`.

---

### Query-parameter contract

Nothing guarantees parameter-name agreement between frontend and backend: the type system
cannot see URL strings, and FastAPI **silently ignores** undeclared query parameters. Round 19
missed exactly one:

```ts
`/api/gold/prices/correlation?days=${days}`   // the frontend always sent it
```

```python
async def get_correlation_data(limit: int = Query(...), include_realtime: bool = Query(...))
#                                            ^ days was never declared
```

As a result `days=30` / `days=5` / `days=365` / omitted all returned the same thing. The same
handler had earlier fixed `limit` (declared, validated, never used) — both were "each side wrote
its own half of the contract" with no error on either side.

So two rules:

| Direction | Requirement | Guard |
|---|---|---|
| frontend sends | the endpoint must declare it | `tests/unit/test_api_params_contract.py` |
| endpoint declares | the function body must actually use it | same |

The guard only checks **names match**; "the parameter actually changes behaviour" is covered by
per-endpoint behaviour tests (e.g. `test_correlation_days_actually_filters`).

---

## 8. Scheduled tasks

`app/scheduler.py`, APScheduler, timezone `Asia/Shanghai`:

| Task | Default cron | Notes |
|---|---|---|
| Update gold price | `30 6 * * *` | daily 06:30, skipped on weekends |
| Update dollar index | same as gold | |
| Update news | even hours | RSS crawl |
| Update message digest | `25 * * * *` | full crawl of the message board (high-authority sources, scoring calls no LLM) + one batch of Chinese translation (one chat call, see section 12) |
| Update AI analysis | even hours | run the 4 analysis services in order |
| Sync quant factors | `15 */2 * * *` | each source skips fetches not yet due (`QUANT_ENABLED=false` disables all) |
| Recompute quant forecasts | `45 */2 * * *` | recompute 1 / 5 / 20 / 60 / 250 trading-day forecasts; backtest throttled to 24 hours |

---

## 9. Request protection

Middleware in `app/main.py`, implemented in `app/utils/rate_limit.py`:

- **Rate limit**: sliding window per client IP; ordinary endpoints and "calls the LLM" endpoints
  are counted separately, the latter stricter. `/health` is exempt. Expired keys are pruned so
  memory stays bounded.
- **CORS**: explicit origin list; if `*` appears among origins the middleware disables credentials.
- **Failure propagation** (hardened 2026-10-02):
  - Missing database/table (MySQL 1146/1049, SQLite `no such table`) is translated into
    **503 + a `python init_db.py` repair hint** instead of a raw 500; a schema self-check at
    startup logs ERROR for missing tables. Other SQL errors stay 500 and are not masked by the hint.
  - The frontend retries idempotent GETs on **429 / 5xx / network errors** with exponential
    backoff (±25% jitter), up to 3 attempts; 429 prefers `Retry-After` (then body `retry_after`).
    `POST` and `GET ...?refresh=true` are never retried — they may trigger a paid LLM call.
  - In-flight GETs to the same URL are coalesced (StrictMode double mounts, polling and manual
    refresh colliding no longer double the request count); dashboard polling runs on a 30-second
    cadence, pauses when `document.hidden`, and refreshes immediately when visible again.

> There is **no general authentication**, only an optional refresh gate (2.0.2 item 20): with
> `REFRESH_TOKEN` set, every `POST .../refresh` must carry the `X-Refresh-Token` header
> (`app/utils/refresh_auth.py`, compared with `secrets.compare_digest`; missing or wrong is 401
> before any side effect); unset means the old behaviour. Other endpoints still need access
> control at the reverse proxy — this gate only protects the refresh entry points that "spend
> money / reach the internet".

---

## 10. Deployment

**The documented reproduction path is local SQLite** (see "Quick start" in `README.md`): no
database server, no containers; `python init_db.py` creates `backend/goldmind.db` and its tables.

The optional MySQL / container assets remain in the repo and are **not exercised by this
round's gate**:

- `docker-compose.yml` starts three containers: `mysql` / `backend` / `frontend`(nginx); the
  backend entry waits for the database, runs `init_db.py`, then starts uvicorn; nginx proxies
  `/api/` and `/health` to the backend; LLM credentials come from `backend/.env` (`LLM_*`)
- MySQL's first start runs `backend/schema.sql` (read-only mount at
  `/docker-entrypoint-initdb.d/01-schema.sql`): the script only contains `CREATE TABLE IF NOT EXISTS`
  and **no CREATE DATABASE / USE** (a hard-coded database name would break configuration); the
  mysql image selects the database from `MYSQL_DATABASE` before running it, so it is repeatable

> For a local MySQL, set `DATABASE_URL` in `backend/.env` and run `python init_db.py` (the MySQL
> path creates the database, then runs `schema.sql`). The known behavioural differences between
> both MySQL paths and the default SQLite path (enum storage, string case, transaction semantics)
> are documented; before going live run the full suite once with `GOLDMIND_TEST_DATABASE_URL`.

---

## 11. Quant prediction engine

`app/services/quant/`: turns "the four classes of factors that affect the international gold price"
(monetary policy and rates / hedging and credit / supply-demand structure / market and technicals)
into backtestable signals. The factor list, weights, direction priors and freshness caps are
defined **in one place only**, `app/services/quant/definitions.py`, and the API outputs according to
it — documentation does not copy a second version.

| Stage | Location | Key points |
|---|---|---|
| Data sources | `sources/*.py` | all free, no keys required (including the Treasury DTS TGA, the New York Fed RRP, CFTC open interest, Yahoo USDCNY); the HTTP client is injectable, and tests never really go online. When the external quote source (Yahoo) fails, the gold benchmark and the dollar factor fall back to the locally synced `gold_prices` / `dollar_index` tables (source labelled "本地行情表…兜底"): only the provenance changes, never the factor set or weights |
| Derivation | `derive.py` | raw series → factor values; units and conventions are fixed in this layer only |
| Persistence | `storage.py` | `factor_observations`, unique constraint `(factor_key, obs_date)`, idempotent |
| Sync | `sync.py` | per-source throttling (6h ~ 24h), incremental fetching, per-source degradation, and a sync report |
| Signals | `engine.py` | rolling z → direction alignment → weights by horizon (`definitions.horizon_weights`) → one calibrated distribution giving expected return, uncertainty, upside probability, target price and interval |
| Fair value | `decompose.py` | walk-forward expanding-window OLS (`log gold price ~ real rate + log dollar index + log central bank reserves + VIX`) splits the gold price into macro anchor + demand premium + risk premium + sentiment residual; deviation = market price / fair value − 1 |
| Scenarios | `scenarios.py` | quantiles of the predictive distribution N(μ, σ²) → Base [q25, q75] (50%) / Bull top 25% / Bear bottom 25%; the trigger and invalidation conditions are generated from this horizon's heaviest factor + the 200-day moving average |
| Backtest | `backtest.py` | walk-forward hit rate (scoring the calibrated direction) + three benchmarks + a separate score for the uncalibrated score direction + 80% interval coverage + segments split at 2022-01-01 + per-factor hit rate and IC + distribution-level CRPS (skill score against the zero-drift benchmark) |
| Monitoring | `monitor.py` | a weekly dashboard giving frequency / source / value / signal / data as-of date row by row; signal rules are centralised in `_rule`, informational rows have `signal=null`, and missing data is marked "unavailable + reason" |
| Exit | `service.py` | the scheduled task and `POST /api/gold/quant/refresh` share the same chain |
| Statistics | `stats.py` | significance toolbox for overlapping samples: Newey–West HAC standard errors, circular block-bootstrap intervals, HAC t / Diebold–Mariano, Brier skill score and reliability bins (no scipy) |
| Multivariate (lab) | `multivariate.py` | research bench only: walk-forward Ridge on the factor matrix (only realized pairs with `j + h ≤ t`; means / stds estimated inside the same window), compared against "compose first, then regress"; **not used by the live service** — candidates M1/M2 in the lab list |
| Pre-registration | `preregistered.py` | **the only implementation** of the candidate list, selection rules and pass lines: register first, test second; changing a constant after seeing holdout results breaks pre-registration |
| Screening | `screen.py` | three pre-registered gates a new series must clear before it may enter the factor set: HAC significance with a Bonferroni correction **plus** an effect-size floor, the same sign across at least two horizons, and an unchanged sign on the forward window. It has **no adoption power**: `Verdict.adopted` is always `False` and nothing under `app/` imports it, so it can only reject or park a candidate |
| Regimes and benchmark conventions (research) | `regimes.py` | the round-four pre-registered state candidates (R1 real-rate cycle / R2 dollar cycle / R3 central-bank-buying era; the rolling window only looks backwards and a state that does not hold scores a neutral 0) and the benchmark registry (live = GC=F continuous contract, **roll effects included**; comparison = GLD; unreachable = XAUUSD spot 404 and a roll-adjusted series with no free source). Research-bench only; the read API publishes the benchmark convention and the candidate registry |
| Research bench | `scripts/quant_lab.py` | pre-registered candidates × horizons × four sample periods (development / spent historical holdout / **forward** holdout / full), reading the project database directly and adjudicating on the forward window only, feeding the "Research" page and the bench report |

Three conventions that must not be broken:

1. **No look-ahead.** Rolling statistics and regression samples are all `shift`ed to before t; data
   sources published after the gold close (the Treasury yield curve, the New York Fed EFFR, CFTC
   positioning) are shifted wholesale by one business day by
   `sources/base.py::shift_to_next_trading_day`.
   Guard: `backend/tests/unit/quant/test_no_lookahead.py` — turn the data after t into garbage
   values, and the signal at t must be bit-for-bit unchanged.
2. **Never fabricate.** Fewer than 3 usable factors, a missing price series, or stale single-factor
   data (past that factor's update cadence) all return "unavailable + reason"; missing factors are
   renormalised over the remaining weights and are not treated as 0.
3. **Time flows in one time zone only.** Every "now" uses `app.utils.timeutil` (the scheduler time
   zone), the same convention as section 7.

Predictions have a single distribution exit (`engine.build_prediction_frame` +
`engine.calibrate_distribution`): at time t, μ = α + β·score (expanding-window OLS, with sample pairs
satisfying s + h ≤ t) and **|μ| ≤ `EXPECTED_CAP_SIGMAS` × the expanding standard deviation of
realised h-day returns** (an OLS over a nearly constant score can push β to 1e4; on 2019-01-08 it
produced a 60-day expected return of +1261, so the cap is mandatory);
scale = std(e_s | s + h ≤ t) (the standard deviation of the **walk-forward prediction error**, not
the regression residual; with fewer than 60 realised errors it falls back to the expanding standard
deviation of realised h-day returns, still using past data only);
F̂ = the **half-life-weighted empirical distribution** of the last `CALIBRATION_WINDOW` studentized
errors `e_s/scale_s`, with the nominal miss rate α updated online by ACI
(`α ← α + γ(α_target − miss)`). Two details were forced by measurement:

- **`miss` scores the interval that was issued for that bet**, not the interval shown on the current
  row: the error series is already shifted right by `horizon` rows, so the error on row t belongs to
  the bet issued on row `t − horizon` (`calibrate_distribution(issued_lag=)`). Mixing the two up
  leaves long horizons systematically under-covered (development period, before the fix: 20-day
  0.767, 60-day 0.726; after: 0.791 / 0.744);
- calibration samples come in three modes (`engine.CALIBRATION_MODES`, research-bench candidates
  C0 / C1 / C2): `row` counts every row (the delivered convention), `bet` counts every
  `horizon`-th row, and `bet_window` adds a calendar-equivalent look-back window on top of `bet` —
  h-day forward errors overlap at daily frequency, so one bet is counted h times and the conformal
  "exchangeable samples" premise breaks. All constants that belong to these modes are given in one
  place, `engine.calibration_settings()`: change the sampling unit and γ / half-life / look-back
  window must move with it. Which mode ships is decided by `engine.DEFAULT_CALIBRATION_MODE`; the
  candidate definitions and decision rules live in
  `docs/specs/2026-10-02-量化引擎第三轮预注册.md`.

All four outputs come from that one F̂:

```
80% interval    = μ + scale · [ F̂⁻¹(α/2),  F̂⁻¹(1−α/2) ]   ← asymmetric; default interval="aci"
scenario band   = μ + scale · [ F̂⁻¹(0.25), F̂⁻¹(0.75) ]    ← same quantile sample, nested by construction
upside prob.    = 1 − F̂( −μ / scale )                     ← not Φ(μ/σ)
displayed scale = (upper − lower) / (2 × 1.2816)           ← the `uncertainty` field
```

`uncertainty` only converts the interval width into a normal-scale display value: **under the
asymmetric convention the interval midpoint is not μ**, so "μ ± 1.2816·uncertainty" equals the shown
interval only in the symmetric modes (`normal` / `empirical`). It takes **no part** in the
probability: using it as the denominator of Φ once pushed every probability toward 50% (one of the
direct reasons the Brier skill score was negative across the board; fixed 2026-10-02).
The "direction" on the page = sign(μ) (exactly 0 is recorded as "flat"). Deriving it from the
distribution median was tried and lost 60-day hit rate on the real 20-year panel, because the
walk-forward error's location term is systematically negative: the location term sets the scale for
probability and interval, it does not make the decision (see `engine.SignalSnapshot.direction`).
The factor-composite score is an **uncalibrated** input: it appears only in the factor table and the
"factor tilt (uncalibrated)" details block, and backtests score it separately
(`metrics.score_direction_accuracy`). When there are fewer than 60 regression samples,
`expected_return` is NaN → the whole horizon returns "unavailable + reason"; it does not fall back to
"expected unchanged", and the sign of the score does not stand in for the direction. The actual
coverage of the 80% interval after empirical-quantile calibration (recomputed 2026-10-02, holdout
from 2023-10-02): 1 day → 1 year is 78.9% / 77.6% / 73.2% / 61.2% / 24.1%; over the same holdout the
direction hit rates are 56.3% / 62.2% / 68.2% / 83.3% / 100%, matching "always long" day by day
(+0.0pp), with a negative Brier skill score — the model has no directional edge in the holdout. The
1-year horizon is the number-one problem: interval-width calibration cannot repair the centre (μ)
bias, and more coverage does not buy better direction. The pre-registered verdict of 2026-10-02:
17 candidates × 5 horizons, none passed, so the live version is **kept and labelled "no
statistical edge"** (that was `quant-v4`; the second round fixed the ACI mismatch and moved it to
`quant-v5`, the same day's engine hardening moved it to `quant-v6` (alignment no longer drops
observations dated on a non-trading day and the alpha cap came down to 0.5), and the 2.0.2 release
of 2026-10-03 wrote the publication lag into the factor table (`publication_lag_days`, one business
day for the three rate factors) and moved it to `quant-v7` — the table above is the v6
recomputation, pending a real-stack recomputation under v7; the third-round C2 candidate was
likewise retired by its pre-registered bar —
details in `docs/specs/2026-10-02-研究台报告.md` and
`docs/specs/2026-10-02-量化引擎第三轮预注册.md`, rules in `preregistered.py`).
Following that verdict, the 1-year horizon **stops publishing a direction** from 2.0.2 on: the
prediction response carries `direction_status: not_published` plus the reason, the direction
fields are empty, and the fair-value deviation and calibrated interval are still published
(the policy table lives in `definitions.NOT_PUBLISHED_DIRECTION_REASONS`).
The page honestly shows coverage side by side with the "always long / momentum" benchmarks
(see section 4 of docs/00-产品方向.md).
Guard: `tests/unit/quant/test_engine.py` (four criteria — direction / probability / σ / empirical
quantile, each mutation-verified), `tests/unit/quant/test_backtest_metrics.py`.

The display convention of the four-layer decomposition is fixed in one place, `decompose.py`: the
demand and risk premiums multiply in a chain (the risk premium takes "anchor + demand premium" as
its base), so that both "anchor + demand premium + risk premium = fair value" and "the three blocks
+ sentiment residual = market price" hold by construction; the regression coefficients at time t use
only realised samples with `s ≤ t−1`, and when fewer than 120 realised samples exist or any
regressor is missing it returns "unavailable + reason".
Guard: `backend/tests/unit/quant/test_decompose.py`.

Scenarios (`scenarios.py`) turn the same μ/σ into Base / Bull / Bear plus checkable trigger and
invalidation conditions; when σ is non-positive, the base price is missing or no factors are usable
it returns "unavailable + reason" without blocking the main prediction output.
Guard: `backend/tests/unit/quant/test_scenarios.py`.

The backtest (`backtest.py`) reports, beyond the hit rate, the actual coverage of the 80% nominal
interval (`metrics.interval_coverage_80`) and the `metrics.regimes` segment results split at
2022-01-01; when a segment has too few samples it gives only the sample count and the reason, and
never pads the numbers. It also reports the distribution-level CRPS (`metrics.mean_crps`) and
its skill score against the zero-drift benchmark (`metrics.crps_skill_vs_flat`): Brier scores
up/down, CRPS scores how well the whole distribution matches the realised return (normal closed
form / exact empirical form, each checked against the defining integral in the tests).
Guard: `backend/tests/unit/quant/test_backtest_metrics.py`.

The monitoring dashboard (`monitor.py`) covers 22 rows of metrics; usdcny / cny_gold / tga / rrp /
cftc_oi plus the second round's gvz / gold_silver_ratio / copper_gold_ratio / cftc_net_oi_ratio /
gpr_daily, the round-four gld_close and the 2.0.2 digest_intensity are monitor-only series, stored in
the same table as the factors (`factor_observations`) but
not used in signal composition. The public endpoint for the Shanghai gold premium is unavailable in
practice, and its row honestly shows "unavailable + reason".
Guard: `backend/tests/unit/quant/test_monitor.py`.

---

## 12. Message board (high-authority news digest)

The "Messages" section has its own table and fetch cadence (storage-isolated from `gold_news`).
Since 2026-10-02 its high-authority items also serve as analysis input: `services/analysis_input.py`
merges them with `gold_news`, deduplicating by normalised URL (message-board items win), and feeds
the bullish/bearish factors, institutional views, investment advice and market summary prompts with
a title plus a cleaned, truncated summary per item (implementation: `services/news_digest.py`,
`services/analysis_input.py`).

- **Source pool**: 13 built-in, verified-working sources across four categories — central
  banks (Federal Reserve / ECB official RSS), wire services and industry bodies (Reuters / AP /
  World Gold Council via Google News `site:` filters, because their own RSS feeds are gone),
  and professional financial media (Bloomberg / FT / WSJ / CNBC / MarketWatch / Kitco /
  MINING.COM / Investing.com). `NEWS_DIGEST_SOURCES` overrides the whole pool; format
  `name|URL|tier|relevance`.
- **Admission rules**: an item must have both a link and a published time — anything missing
  either is skipped and counted in the fetch report, never backfilled with the fetch time.
  `gold` sources must match financial-context gold terms (`gold medal` and other sports uses
  are excluded, as are fashion and idiom metaphors such as `gold dream` and `go for gold`; the
  list is maintained from real misclassifications seen in the feeds); `monetary` sources
  additionally accept FOMC / rates / inflation / central-bank terms.
- **Deterministic scoring** (no LLM):
  `importance = 100×(0.40·authority + 0.25·relevance + 0.20·coverage + 0.15·recency)`,
  `confidence = 100×(0.45·authority + 0.30·coverage + 0.25·relevance)`; recency decays
  exponentially on a 7-day scale (`exp(-age_hours/168)`). Same-story items are clustered by
  title (Jaccard ≥ 0.6 and at least 2 shared terms); coverage counts distinct sources and the
  cluster representative is its highest-importance member.
- **Windows**: the last 30 days are scored once, then exposed as three filtered views —
  24 hours / 7 days / 30 days, each capped at the top 10. The same event scores identically in
  every window; **overlap is by design**.
- **An empty database is reported honestly**: `has_data=false` plus a reason (never crawled /
  every source failed / no qualifying item in 30 days); the page shows "unavailable" and never
  fabricates items.
- **API and schedule**: `GET /api/gold/news/digest` and `POST /api/gold/news/digest/refresh`
  (fetch report stored in cache_manager under `news_digest_fetch_status`); the
  `update_news_digest` job crawls every hour at minute 25.
- **Chinese translations (2026-10-03, `services/news_translation.py`)**: the source pool is all
  English RSS, so right after a crawl the titles and summaries are translated into a Chinese
  title plus a two-to-three sentence Chinese brief, stored **alongside** the English original
  (`title_zh` / `brief_zh` / `translated_at` / `translation_model`; old databases gain the columns
  via `scripts/migrate_news_digest_translation.py`).
  - One `translate_pending()` call makes exactly **one** chat call, covering
    `NEWS_TRANSLATE_BATCH` (default 30) **untranslated** items, newest first, so what the page
    shows first gets Chinese first. Already translated items are never paid for twice, and a
    `translation_model` that differs from the current model counts as stale and is retranslated.
    Calls go through `llm_provider` (red line 3) and spend from the daily budget in `llm_gate`.
  - **No fact may be added that the source does not state** (red line 1): the prompt only allows
    condensing what the source summary already says — numbers, institutions, targets, dates,
    background and causality are omitted unless the source wrote them. The response is then
    validated deterministically (the `id` must be in the batch, the Chinese title must be
    non-empty) and any entry failing that is dropped rather than stored.
  - **Every degradation explains itself**: `NEWS_TRANSLATE_ENABLED=false` / LLM not configured /
    daily budget exhausted / call failed / output unparsable — each yields its own sentence in
    `translation.reason`, and each item carries `translated`, so the page shows the English title
    plus "Chinese translation unavailable (reason)" instead of inventing Chinese.
  - **GET is a read path**: `translation_status()` only counts how many items still lack Chinese;
    it never calls the model.
  - Chinese **never** feeds scoring, clustering or ordering, and **never** enters an analysis
    prompt (changing the language would change model behaviour — that is a separate decision);
    analysis input stays the original English title and summary.
  - Guards: `tests/unit/test_news_translation.py` (batching / idempotence / validation /
    degradation / budget), `tests/unit/test_prompt_discipline.py` (the translation prompt must
    be inside the scan), `tests/integration/test_news_digest_api.py` (GET exposes the Chinese
    fields and reasons, and GET never calls the model).

---

## 13. Capabilities that explicitly do not exist

The following appeared in earlier documents but is not in the code:

Redis, message bus, WebSocket push, K8s / Istio, WAF, CSRF token, authentication/authorization
middleware, log tracing middleware, RAG (vector store / embedding / retrieval), ReAct reasoning
loops, multi-agent collaboration, TF-IDF / NER, news sentiment analysis (2.0.2 removed the
`sentiment` response field and the `/news/sentiment/summary` endpoint; the `gold_news.sentiment`
column stays for history and its filter keeps working).

The `app/agents/` package (`BaseAgent` / `MarketAnalyzerAgent` / `NewsAnalyzerAgent`) was never
instantiated anywhere and has been deleted.

---

## 14. Fully automated operation (2.0.2)

Hard goal: **configuring `backend/.env` is the only manual input**. Once it is filled in,
schema creation, migrations, history backfill, crawling, analysis, backups and health checks
all run themselves. The manual scripts (`init_db.py` / `migrate_*.py` / `backfill_quant.py` /
sanity check / backup) are demoted to **optional operations entry points** (see "Fully
automated operation" in README_EN.md).

### Startup bootstrap (`app/bootstrap.py`, hooked into the FastAPI lifespan)

1. A migration registry (`schema_migrations`) applies schema / column migrations. Before a
   migration that alters an existing table, SQLite copies the database file into
   `backend/backups/`; if the backup fails the migration is aborted (`run_migrations`).
   On MySQL only additive operations (create table / add column / change column type) run —
   never data deletion.
2. Data phases run in the fixed `STEPS` order: coverage probe → local research long-store
   alignment (`services/store_alignment.py`: long store → service store insert-only, service
   store → long store overwrite, reporting conflicts before alignment) → gold / dollar-index
   history → RSS news and the high-authority digest → quant factor history
   (`QUANT_BACKFILL_YEARS`, resumable) → factor revision ledger → a second alignment pass
   (`align_stores_final`, syncing this round's new rows back to the long store so one boot
   converges) → the five first-round AI analyses.
3. Every phase has exactly two outcomes: it really ran, or it states **why it was skipped**.
   A single failing phase is recorded in `/health` (`bootstrap.phases[].note`), never blocks
   the rest, and is retried on the next boot. The whole chain is idempotent: a restart does
   not duplicate backfill rows, and analyses whose input fingerprint is unchanged are not
   re-billed.
4. `/health` exposes `bootstrap` with `status` / `step.index` / `step.total` / `gaps`; the
   frontend shows "initializing (step N of M)" instead of "unavailable" while bootstrapping.

### Configuration hot reload (`app/config_watch.py`)

- Every 10 seconds the `.env` key/value snapshot is compared; when `LLM_*` appears / changes /
  is removed: `config.reload_settings` applies only the changed keys (removed string / secret
  keys are blanked so stale `os.environ` values cannot come back) →
  `llm_provider.reset_clients` drops the shared httpx client →
  `llm_gate.reset_fingerprints` clears input fingerprints (a cached answer from the old model
  is not an answer from the new one; the daily call counter stays) → a background thread
  immediately triggers a `force=True` analysis round.
- Non-`LLM_*` changes (e.g. `DATABASE_URL`) are not hot-applied; `config_watch.note` says a
  restart is required.
- With `CONFIG_WATCH=false`, or `SCHEDULER_ENABLED=false` (tests / external scheduling), the
  watcher thread does not start and `/health` honestly reports `disabled` with the reason.

### Scheduler self-healing and daily maintenance (`app/scheduler.py`, `app/services/maintenance.py`)

- Every job uses `coalesce=True`, `misfire_grace_time=3600`, `max_instances=1`: a missed
  window is caught up once, never run twice concurrently.
- About 20 seconds after startup, a catch-up round runs (quotes / dollar / news / digest)
  without waiting for cron.
- Daily at 04:00 (`SCHEDULER_TIMEZONE`): SQLite backup (last 7 kept) → `check_data_sanity`.
  **Backup first, then repair**: when the backup did not really happen (`AUTO_BACKUP=false`,
  in-memory DB, MySQL where mysqldump is not run for you) the check runs read-only. Automatic
  repair is limited to safe items such as clearing future-dated rows.

### Deployment paths

- Bare metal: `uvicorn app.main:app` (README quick start).
- Docker: `backend/docker-entrypoint.sh` only waits for the database, then starts uvicorn.
- MySQL: automatic migrations work the same; automatic backup is honestly documented as
  unsupported (no mysqldump invocation).
