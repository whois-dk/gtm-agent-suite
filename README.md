# GTM Agent Suite — 4 Production-Ready Revenue Agents

[![GTM Agent Suite CI](actions/workflows/ci.yml/badge.svg)](actions/workflows/ci.yml)

Four original, high-leverage AI GTM agents built to solve the exact bottlenecks where B2B SaaS pipeline actually leaks—designed for **Founding AEs, Enterprise AEs, Solutions Engineers, and GTM Engineers** at AI-native startups.

Unlike generic "cold email writers" or "call summarizers," every agent in this suite pairs a **100% deterministic Python scoring/math engine** (zero hallucinated ROI, zero fuzzy CRM math) with a **zero-dependency multi-provider LLM router** (Anthropic Claude, OpenAI, or Google Gemini—plus full offline `--demo` execution).

---

## The 4 Agents

| Agent | Revenue Bottleneck Solved | Core Engine | Outputs Produced |
|---|---|---|---|
| **1. `ShadowChampion`** | Single-threaded deals dying in closed-door CFO/InfoSec/Legal reviews | Buying-committee graph gap analyzer + transcript political red-flag scanner + Political Fragility Score (0–100) | Champion-voice Slack forward, 1-page Internal Executive Memo, ghostwritten multi-thread intros, HubSpot CRM Note payload, HTML/MD/JSON |
| **2. `SignalArbitrage`** | Commoditized Clay triggers ("raised Series B") that 500 reps spam the same day | Compound public-record signal scorer (SEC/ADV filings + JD manual-pain extraction + tech debt) with noise stripping | Ranked Arbitrage Queue, verbatim smoking-gun quotes, artifact-backed POV outbound sequence, Clay webhook JSON & CSV |
| **3. `DealMathEngine`** | Generic "3x ROI" decks shredded by skeptical CFOs in procurement | Deterministic Python financial engine (Conservative/Base/Upside 3-Yr NPV, IRR, Payback Months, Cost of Delay/Week) | Board-ready CFO Business Case (HTML/MD/JSON), missing discovery checklist, 5-question CFO Red-Team Q&A |
| **4. `LossAutopsy`** | 60–80% of historical pipeline rotting in Closed-Lost under fake CRM reasons ("Timing") | Forensic "Polite CRM Lie" detector + product changelog matcher + Competitor Renewal Cliff calculator (30–120d strike window) | Recoverable ARR dashboard, Resurrection Priority Queue CSV, surgical re-entry emails |

---

## 10-Second Quickstart (Zero Dependencies)

Requires **Python 3.10+**. No `pip install` required to run offline or with live API keys.

```bash
# Run all 4 agents on realistic B2B enterprise sample data
python3 -m gtm_agents run-all --demo

# Run an individual agent on your own JSON export
python3 -m gtm_agents shadow-champion --input sample_data/shadow_champion_deal.json
python3 -m gtm_agents signal-arbitrage --input sample_data/signal_arbitrage_accounts.json
python3 -m gtm_agents deal-math --input sample_data/deal_math_discovery.json
python3 -m gtm_agents loss-autopsy --input sample_data/loss_autopsy_crm.json --as-of 2026-12-14

# Run the full automated test suite
python3 -m unittest discover -s tests -v
```

### Enable Live LLM Synthesis (Optional)

Copy `.env.example` and export any one provider key:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."   # or OPENAI_API_KEY / GEMINI_API_KEY
python3 -m gtm_agents run-all --demo --provider auto
```

Every score, NPV/IRR figure, renewal cliff, and risk weight stays **100% deterministic in Python**; the LLM sharpens the executive prose, ghostwritten multi-thread intros, and outbound copy.

---

## Repository Layout

```text
gtm_agent_suite/
├── gtm_agents/
│   ├── cli.py                     # Unified CLI entrypoint (`gtm-agents`)
│   ├── core/
│   │   ├── llm.py                 # Zero-dependency Claude / OpenAI / Gemini router + offline fallback
│   │   └── exporters.py           # HubSpot CRM Note, Clay webhook, CSV, Markdown, & HTML report renderers
│   └── agents/
│       ├── shadow_champion.py     # Agent 1: Deal Political & Multi-Thread Power-Map Agent
│       ├── signal_arbitrage.py    # Agent 2: Compound Public-Record Pain Arbitrage Agent
│       ├── deal_math_engine.py    # Agent 3: Deterministic CFO Business Case & Red-Team Agent
│       └── loss_autopsy.py        # Agent 4: Closed-Lost Forensic Autopsy & Resurrection Agent
├── sample_data/                   # Realistic enterprise PE, FinTech, CRE, & LegalTech datasets
├── sample_outputs/                # Live pre-rendered HTML, Markdown, CSV, and JSON outputs
└── tests/
    └── test_all_agents.py         # Automated unit & end-to-end CLI verification suite
```
