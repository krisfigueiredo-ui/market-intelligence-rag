# Northstar Market Intelligence

Northstar is a polished Python market-research and portfolio-accountability dashboard. It combines daily and weekly cross-sector leader screens, crypto monitoring, a local portfolio ledger, S&P 500 benchmarking, annual scorecards, live news, TradingView, Python-generated Plotly charts, and a cited retrieval-augmented research assistant.

> **Important:** Northstar is an educational research and paper-tracking tool. It does not connect to a brokerage, execute trades, determine suitability, or promise that a portfolio will outperform the S&P 500.

## Product preview

The interface is designed as an institutional research terminal rather than a generic generated dashboard: restrained typography, dense information hierarchy, responsive navigation, explicit data provenance, source-attributed publisher and issuer identity, premium loading/error states, green/red market semantics, and a clear separation between evidence, inference, and missing data.

![Northstar dashboard preview](docs/dashboard-preview.png)

## What it does

- Ranks a curated universe of liquid U.S. equities by daily and weekly return.
- Surfaces five diversified leaders without repeating a sector.
- Provides per-sector top-five tables across all eleven GICS-style sectors.
- Tracks SPY, QQQ, DIA, IWM, Bitcoin, Ethereum, and Solana in a market tape.
- Embeds a configurable TradingView advanced chart.
- Stores transactions, settings, RAG documents, and scorecard snapshots locally in SQLite.
- Calculates holdings, cost basis, unrealized P&L, concentration, total and annualized return, volatility, maximum drawdown, and benchmark-relative alpha.
- Generates a 52-week return heatmap and peak-to-trough drawdown history in Python.
- Maintains compact trade, contribution, and threshold-based rebalancing review logs.
- Builds a yearly scorecard for portfolio return, S&P 500 return, and alpha.
- Models weekly contributions and illustrative compounding from a user-controlled amount.
- Loads current headlines through Finnhub when configured, with a Yahoo Finance fallback.
- Displays domain-derived publisher and security-identity marks with fixed-size text fallbacks, distinguishing issuer, ETF-sponsor, and crypto-network context without obscuring the ticker label.
- Indexes headline summaries with OpenAI embeddings or a deterministic local fallback.
- Generates cited research briefs with the OpenAI Responses API when a key is present.
- Keeps a useful offline mode when live feeds or an LLM key are unavailable.
- Exports a source-aware JSON dashboard snapshot.

## Architecture

```mermaid
flowchart LR
    Browser[Institutional research interface] --> API[FastAPI application]
    API --> Market[MarketDataService]
    API --> News[NewsService]
    API --> Portfolio[PortfolioService]
    API --> RAG[RagService]
    API --> Charts[Python Plotly figures]
    Market --> Yahoo[Yahoo Finance / yfinance]
    News --> Finnhub[Finnhub optional]
    News --> Yahoo
    Portfolio --> SQLite[(Local SQLite)]
    RAG --> SQLite
    RAG --> OpenAI[OpenAI Responses + embeddings]
    Charts --> Browser
```

The app is intentionally service-oriented:

| Area | Python module | Responsibility |
| --- | --- | --- |
| Web/API | `app/main.py` | FastAPI routes, dashboard composition, static/template serving |
| Configuration | `app/config.py` | Typed environment configuration and safe defaults |
| Persistence | `app/db.py` | SQLite schema and bounded data access |
| Market data | `app/services/market_data.py` | Quotes, histories, sector universe, leader ranking, TTL cache |
| Brand metadata | `app/services/branding.py` | Curated issuer domains, publisher-domain normalization, resilient logo metadata |
| Analytics | `app/services/analytics.py` | Return math, holdings, concentration, projection calculations |
| Portfolio | `app/services/portfolio.py` | Transaction ledger, settings, snapshot construction |
| News | `app/services/news.py` | Finnhub/Yahoo headline normalization and deduplication |
| RAG | `app/services/rag.py` | Document indexing, embeddings, cosine retrieval, cited LLM briefs |
| Charts | `app/services/charts.py` | Plotly figures created in Python and rendered responsively |
| Scorecard | `app/services/scorecard.py` | Annual benchmark/alpha snapshot history |
| Frontend | `app/templates/index.html` | Accessible application shell and dashboard structure |
| Design system | `app/static/styles.css` | Responsive terminal-grade visual system |
| Interaction | `app/static/app.js` | Data binding, forms, filters, RAG chat, TradingView, exports |

More detail is available in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/METRICS.md](docs/METRICS.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Quick start

Python 3.11 or newer is required.

```bash
git clone https://github.com/krisfigueiredo-ui/market-intelligence-rag.git
cd market-intelligence-rag
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

Northstar renders without an API key. Add a key only if you want hosted OpenAI responses and embeddings:

```dotenv
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-5.6
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

The implementation uses the OpenAI Responses API and reads text from `response.output_text`. It uses `text-embedding-3-small` for semantic retrieval and cosine similarity for local ranking. The API key remains server-side and is excluded by `.gitignore`.

## Optional news provider

Add a Finnhub key to `.env` for company-news coverage:

```dotenv
FINNHUB_API_KEY=your_key_here
```

Without it, Northstar attempts to normalize Yahoo Finance news through `yfinance`. Headlines are external content; publisher availability, summaries, timestamps, and links may be incomplete.

## Development

```bash
# Run tests
pytest

# Coverage
pytest --cov=app --cov-report=term-missing

# Lint
ruff check .

# Start with production-style settings
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Or use the Make targets:

```bash
make install
make test
make lint
make run
```

## Key API routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/dashboard` | Complete dashboard payload and Python chart specifications |
| `GET` | `/api/market/quote/{ticker}` | Latest available quote |
| `GET` | `/api/market/history/{ticker}` | Price history for an allowed window |
| `GET` | `/api/leaders` | Daily/weekly diversified and per-sector leaders |
| `GET` | `/api/news` | Normalized recent headlines |
| `POST` | `/api/portfolio/transactions` | Add a completed transaction to the local ledger |
| `PUT` | `/api/settings` | Update contribution, benchmark, alpha, and projection inputs |
| `POST` | `/api/agent/refresh-index` | Refresh the evidence index from recent headlines |
| `POST` | `/api/agent/ask` | Produce a cited research brief or paper-allocation review |

Interactive OpenAPI documentation is available at `/docs` while the app is running.

## Metric and research guardrails

- A leader screen is a research-priority signal, not a buy list.
- Diversified top five selects one security per sector; it does not optimize a portfolio.
- Portfolio history is a mark-to-market approximation unless reconciled to brokerage-grade time-weighted returns.
- Contributions are not returns and demo values are never labeled as personal performance.
- The compounding curve is an illustration using a constant return assumption, not a forecast.
- Alpha is portfolio return minus benchmark return for the same displayed window.
- The research agent must cite retrieved source IDs and state when evidence is missing.
- Weekly allocation mode produces a **paper-allocation research plan** with position limits and a cash option. It does not execute trades.
- Beating the S&P 500 is tracked as a goal, never described as guaranteed or likely.

## Data quality and privacy

- Market values may be delayed, adjusted, incomplete, or temporarily unavailable.
- The included universe is curated for a fast public-data demo and is not the full investable market.
- SQLite data stays on the machine at `data/northstar.db` by default.
- `.env`, the database, caches, and secrets are ignored by Git.
- No broker credentials are requested or stored.
- Brand marks are requested by domain from Google's public favicon endpoint; no portfolio values, article text, or credentials are included in those image requests.
- If OpenAI is configured, the question, retrieved evidence, and a bounded portfolio snapshot are sent to the API to produce a response. Do not enter account numbers, credentials, or other sensitive identifiers.

## Deployment

A container definition is included:

```bash
docker build -t northstar-market-intelligence .
docker run --rm -p 8000:8000 --env-file .env northstar-market-intelligence
```

For a hosted deployment, attach a persistent volume to `/app/data`, configure secrets in the host's secret manager, enforce authentication before storing real portfolio data, and place TLS plus rate limiting in front of the app.

## License

MIT. See [LICENSE](LICENSE).

## Sources and documentation used for the LLM layer

- [OpenAI model guidance](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-5.6)
- [OpenAI Responses API migration guide](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings)
