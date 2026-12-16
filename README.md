<p align="center">
  <img src="docs/images/6779ac1d5f10d9ad61b395a725e21bbd.png" alt="GoldMind Logo" width="420">
</p>

<h1 align="center">🥇 GoldMind</h1>

<p align="center">
  <strong>面向国际黄金市场的 AI 数据分析与量化预测看板</strong><br>
  <em>An AI analysis and quant forecasting dashboard for the international gold market</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v2.1.0-brightgreen?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License">
  <img src="https://img.shields.io/badge/Python-3.11--3.12-3776AB?style=flat-square&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Vue-3-4FC08D?style=flat-square&logo=vuedotjs" alt="Vue 3">
</p>

<p align="center">
  <a href="./README_EN.md">English</a> | <strong>中文</strong>
</p>

<p align="center">
  <a href="#-项目简介">项目简介</a> ·
  <a href="#-核心能力">核心能力</a> ·
  <a href="#-harness-架构">Harness 架构</a> ·
  <a href="#-快速开始">快速开始</a> ·
  <a href="#-常用命令">常用命令</a> ·
  <a href="#-截图">截图</a> ·
  <a href="#-量化与监测仪表盘">量化与监测</a> ·
  <a href="#-文档">文档</a>
</p>

---

## ⚡ 项目简介

GoldMind 是一个开源的黄金市场分析看板：自动采集金价、美元指数、新闻与免费公开宏观数据，
用大语言模型生成多空因子、机构观点、投资建议和市场总结，并用一套走查式回测过的量化引擎
给出 1 / 5 / 20 / 60 / 250 个交易日的方向、目标价与情景区间，最后以一张浅色研究简报呈现。
分析层是「固定内核 + 声明式技能」的 **Harness 架构**（2.1.0 起）；LLM 供应商不写死，
任何 OpenAI 兼容端点改 `backend/.env` 即可接入。当前版本 **2.1.0**，改动见 [`CHANGELOG.md`](./CHANGELOG.md)。

## 🧩 核心能力

- **行情与新闻**：实时金价、美元指数、RSS 新闻与高权威消息精选（确定性评分，不调用 LLM，附中文导语）。
- **AI 分析**：看涨 / 看跌因子、机构观点、三档投资建议、市场总结，带输入指纹门控与每日调用预算。
- **量化预测**：14 个免密钥因子 → 一份校准分布 → 方向 / 目标价 / 区间 / 情景，配走查回测、研究页与 22 行监测表。
- **全自动运行**：填好 `backend/.env` 后自动建表、回填、抓取、分析与每日备份。
- **前端**：Vue 3 单页看板 + 独立研究页；没有数据时如实显示「暂不可用（原因）」。

## 🧩 Harness 架构

```
定时任务 / 手动刷新 ─► HarnessRuntime（固定内核）
  prepare → blocked 检查 → 输入指纹门控 → ModelGateway → 解析校验 → 运行账本
                              │                  │
                         llm_gate（预算）  llm_provider（唯一客户端工厂）→ 任意 OpenAI 兼容端点
```

- **固定内核**（`backend/app/harness/`）：运行时、技能注册表（不可变代际 `gen-<哈希>`）、模型网关、数据工具、统一 JSON 解析、追加式账本 `cache/harness_runs.jsonl`。
- **可插拔技能**（`backend/app/harness/skills/`）：看涨因子、看跌因子、机构观点、投资建议、市场总结、消息翻译六个声明式技能。加技能只需新增一个模块并注册，不改内核。
- **只读观测**：`GET /api/gold/harness`、`/harness/skills`、`/harness/runs`。

细节见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) 第三节。

## 🚀 快速开始

需要 Python 3.11–3.12、Node.js ≥22.22（前端）；数据库默认是零配置的 SQLite。

```bash
git clone https://github.com/JasonBuildAI/GoldMind.git
cd GoldMind

# 后端
cd backend
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # 填 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
python -m uvicorn app.main:app --port 8000

# 前端（另开一个终端）
cd app
npm ci
npm run dev
```

打开 `http://localhost:8000/health` 查看启动进度；首次启动会自动建表、回填数据并跑首轮分析。其余配置项见 `backend/.env.example`。

## 🧪 常用命令

改完代码必须全部跑绿，规矩见 [`AGENTS.md`](AGENTS.md)。

```bash
cd backend
python -m pytest                      # 后端全量测试
python scripts/verify_setup.py        # 配置自检（只读、不出网）
python scripts/gen_api_doc.py --check # 接口文档与路由表一致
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

## 📸 截图

以下 15 张截图拍自 2026-10-03 的真实运行栈，由 `app/scripts/capture_screenshots.mjs` 生成。

| 页面 | 截图 |
|---|---|
| 首屏 · 今日结论 | <img src="docs/images/screenshots/dashboard.png" width="700" alt="首屏：左栏速览与今日结论"> |
| 行情 | <img src="docs/images/screenshots/market.png" width="700" alt="行情：报价卡与全字段快照表"> |
| 走势 | <img src="docs/images/screenshots/price-trend.png" width="700" alt="走势：近 100 个交易日"> |
| 多空对照 | <img src="docs/images/screenshots/news-analysis-up.png" width="340" alt="看涨因素"> <img src="docs/images/screenshots/news-analysis-down.png" width="340" alt="看跌因素"> |
| 机构观点 | <img src="docs/images/screenshots/institutional-views.png" width="700" alt="机构观点：目标价与预测日期"> |
| 消息 | <img src="docs/images/screenshots/messages.png" width="700" alt="消息：24 小时窗口里的高权威消息"> |
| 量化预测 / 公允价值 | <img src="docs/images/screenshots/quant-prediction.png" width="340" alt="量化预测"> <img src="docs/images/screenshots/quant-fair-value.png" width="340" alt="公允价值分解"> |
| 监测 / 回测 | <img src="docs/images/screenshots/quant-monitor.png" width="340" alt="监测仪表盘（22 行水位表）"> <img src="docs/images/screenshots/quant-accuracy.png" width="340" alt="回测命中率与覆盖率"> |
| 投资策略 | <img src="docs/images/screenshots/investment-advice.png" width="560" alt="投资策略：三档策略与执行细则"> |
| 研究页：裁决 / 前向窗口 | <img src="docs/images/screenshots/research-verdict.png" width="340" alt="研究页：版本与裁决"> <img src="docs/images/screenshots/research-forward-window.png" width="340" alt="研究页：前向留出期倒计时"> |
| 研究页：技能总览 | <img src="docs/images/screenshots/research-overview.png" width="700" alt="研究页：五个尺度的技能总览"> |

## 📐 量化与监测仪表盘

14 个免密钥因子按四层驱动合成得分，再由一份校准分布给出各尺度预测；详细口径、回测成绩与已知限制见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) 第十一节。

### 八、监测仪表盘：22 行水位表

`monitor.py` 覆盖 **22 行**指标，每行给出频率、来源、当前值、信号（看涨 / 看跌 / 中性 / 信息）
与数据截至日。信号规则是确定性阈值，集中在 `_rule` 一处；取不到数据或历史不足的行如实返回
「不可用 + 原因」。每行的更新频率跟随它自己的数据源（日 / 周 / 月），不是统一刷新：

| # | 指标 | 频率 | 单位 | 来源 | 信号规则 / 备注 |
|---|---|---|---|---|---|
| 1 | 美债 10 年期实际利率（TIPS） | 日 | % | 美国财政部 TIPS 曲线 | 5 个观测变化 ≤ −0.10pp 看涨、≥ +0.10pp 看跌 |
| 2 | 盈亏平衡通胀（10Y 名义 − 实际） | 日 | % | 美国财政部收益率曲线 | 5 个观测变化 ≥ +0.10pp 看涨（通胀对冲）、≤ −0.10pp 看跌 |
| 3 | 美元指数（DXY） | 日 | 点 | Yahoo Finance（DX-Y.NYB） | 5 个观测涨跌 ≥ +1% 看跌、≤ −1% 看涨 |
| 4 | 市场隐含政策预期（2Y − EFFR） | 日 | % | 美国财政部 − 纽约联储 | 5 个观测变化 ≥ +0.10pp 看跌、≤ −0.10pp 看涨 |
| 5 | 央行黄金储备 | 月 | 万盎司 | 新浪财经（官方储备数据） | 环比增加看涨、减少看跌 |
| 6 | 黄金 ETF 份额（GLD） | 日 | 份 | Yahoo Finance | 最近两次观测增加看涨（申购）、减少看跌 |
| 7 | CFTC 净多头（拥挤度） | 周 | 张 | CFTC 持仓报告 | 净头寸 z ≥ +1.5 看跌、≤ −1.5 看涨 |
| 8 | 上海金溢价 | 日 | 元/克 | 上海黄金交易所 Au99.99（实测可达） | 信息行：SGE 收盘 − 国际金价折算（黄金 × USDCNY ÷ 31.1035）；溢价未过预注册检验，不给方向 |
| 9 | VIX 恐慌指数 | 日 | 点 | Yahoo Finance（^VIX） | ≥ 25 看涨、≤ 15 看跌 |
| 10 | 信用偏好（HYG/IEF 20 日变化） | 日 | % | Yahoo Finance | ≥ +2 看跌、≤ −2 看涨 |
| 11 | 金价 vs 200 日均线 | 日 | 美元 | 自有价格序列 | 偏离 ≥ +0.5% 看涨、≤ −0.5% 看跌 |
| 12 | 美元兑人民币（USDCNY） | 日 | 元 | Yahoo Finance（CNY=X） | 信息行：只作换算参考，不参与多空 |
| 13 | 人民币金价参考 | 日 | 元/克 | 黄金收盘 × USDCNY ÷ 31.1035 | 信息行：国内投资者视角的价格锚 |
| 14 | 美国财政部 TGA 余额 | 日 | 百万美元 | 美国财政部 Fiscal Data | 20 个观测增加 ≥ 500 亿看跌、减少 ≥ 500 亿看涨 |
| 15 | 纽约联储逆回购（RRP） | 日 | 亿美元 | 纽约联储公开市场操作结果 | 20 个观测增加 ≥ 50 亿看跌、减少 ≥ 50 亿看涨 |
| 16 | COMEX 黄金未平仓合约 | 周 | 张 | CFTC 持仓报告 | 信息行：衡量参与度，不直接给方向 |
| 17 | 黄金隐含波动率（^GVZ） | 日 | 点 | Yahoo Finance（^GVZ） | 信息行：18 年面板五个尺度 \|t\| 全 < 0.6 |
| 18 | 金银比（金价 ÷ 银价） | 日 | 倍 | Yahoo Finance（GC=F ÷ SI=F） | 信息行：26 年最好一格 60 日 t=+2.30（iid +10.76），未过闸门 |
| 19 | 铜金比（铜价 ÷ 金价） | 日 | 倍 | Yahoo Finance（HG=F ÷ GC=F） | 信息行：26 年实测 250 日 t=+1.27，未过闸门 |
| 20 | CFTC 净多头占未平仓比 | 周 | % | CFTC 持仓报告 | 信息行：拥挤度的占比口径，250 日 t=+0.73，未过闸门 |
| 21 | 地缘风险指数（GPR 官方日度） | 日 | 点 | Iacoviello & Papaioannou GPR | 信息行：20 日 t=−2.64（反向），离 \|t\| ≥ 3 还差，不给方向 |
| 22 | 高权威消息强度（每日条数） | 日 | 条 | 消息板块（13 个高权威源，本库统计） | 信息行：第四轮预注册候选，不进本轮信号合成 |

> 第 17–21 行是第二轮新接入的五条信息源、第 22 行是 2.0.2 接入的高权威消息强度 ——
> 六条都还没过严格闸门（第七节），因此**一律不给多空**，只当水位展示。
> 等前向窗口攒够观测、真过了闸门，再谈加规则。第 12–16 行同样是监控专用序列，
> 与因子同表（`factor_observations`）存储但不参与信号合成，顺序与数量由
> `monitor.ROW_SPECS` 唯一确定（`backend/tests/unit/quant/test_monitor.py` 逐行守住）。


### 九、数据来源

全部免费、无需密钥（美国财政部、纽约联储、CFTC、Yahoo Finance、新浪财经、上海黄金交易所等）；取不到数据一律显示「不可用 + 原因」。

## 📚 文档

| 文档 | 内容 |
|---|---|
| [`AGENTS.md`](AGENTS.md) | 开发规矩与闸门流程 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 架构（第三节 Harness、第十一节量化引擎） |
| [`docs/00-产品方向.md`](docs/00-产品方向.md) | 产品方向与实现边界 |
| [`docs/API.md`](docs/API.md) | 接口规范（由路由表生成） |
| [`docs/10-密钥与隐私.md`](docs/10-密钥与隐私.md) · [`docs/20-前端设计规范.md`](docs/20-前端设计规范.md) | 密钥规则 · 前端规范 |
| [`CHANGELOG.md`](./CHANGELOG.md) · [`CONTRIBUTING.md`](./CONTRIBUTING.md) | 更新日志 · 贡献指南 |
| English: [`README_EN.md`](./README_EN.md) · [`docs/en/architecture.md`](docs/en/architecture.md) · [`docs/en/api.md`](docs/en/api.md) | 英文镜像 |

## ⚠️ 诚实声明

- 不是多 Agent 系统：六个技能是各自独立的单轮结构化分析，没有 ReAct 循环、没有 RAG、没有 Agent 间通信。
- 不接券商、不下单；没有 Redis / 消息队列 / WebSocket / 通用鉴权。
- 量化预测目前**没有可证实的统计优势**（前向窗口尚不可判），页面与研究页如实展示。
- 数据源不可用、预算用尽或解析失败时显示「暂不可用（原因）」，绝不编造内容。

---

MIT License · Built with ❤️ by [JasonBuildAI](https://github.com/JasonBuildAI)