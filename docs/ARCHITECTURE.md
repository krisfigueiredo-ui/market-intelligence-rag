# Architecture

Northstar uses a thin FastAPI composition layer around independently testable services. The browser never receives provider credentials. Python owns calculations, rankings, retrieval, and Plotly chart construction; JavaScript owns display and local interaction only.

## Request flow

1. `GET /api/dashboard` requests benchmark quotes, portfolio tickers, sector leaders, crypto, and news.
2. The portfolio service reconstructs open holdings from the transaction ledger.
3. Analytics enriches holdings with quotes and calculates cost, value, P&L, return, and concentration.
4. The scorecard service records one bounded daily snapshot.
5. Python creates six Plotly figure specifications, including weekly returns and drawdown history.
6. The branding service attaches curated issuer domains and normalized publisher identity without proxying remote images.
7. The frontend renders data, charts, source labels, fixed-size brand marks, demo state, and warnings.

Brand metadata is presentation context, not analytical evidence. The Python service generates HTTPS favicon URLs from sanitized domains; the browser displays adjacent text labels and deterministic monogram fallbacks, so a missing or generic icon never hides an issuer, ETF sponsor, crypto network, or publisher identity.

## Live-data posture

Public market feeds can fail, throttle, or change shape. `MarketDataService` therefore:

- batches quote and leader calls;
- normalizes multi-index `yfinance` results;
- caches responses for a bounded TTL;
- uses a visibly labeled demo fallback only when configured;
- never silently treats demo values as live.

The default sector universe is deliberately curated. A production deployment should replace it with a licensed, point-in-time constituent source to avoid survivorship bias.

## Portfolio data model

The transaction ledger records ticker, asset type, side, quantity, price, fees, timestamp, and notes. Open quantity and cost basis are reconstructed in chronological order. This is useful for a personal research ledger but does not replace tax-lot accounting, corporate-action processing, or brokerage reconciliation.

## RAG path

1. Recent normalized headline documents are inserted or updated by stable ID.
2. OpenAI embeddings are used when configured; otherwise a deterministic local hashed vector keeps retrieval available.
3. Query and document vectors are ranked by cosine similarity.
4. The highest-ranked evidence is passed to the Responses API with exact source IDs.
5. The prompt requires fact/inference separation, point-of-use citations, uncertainty, and a no-execution boundary.
6. The response and evidence ledger are rendered separately so citations remain auditable.

The local vector fallback is a resilience feature, not a quality-equivalent substitute for semantic embeddings.

## Production hardening path

- Add application authentication and per-user database isolation.
- Replace SQLite with Postgres for multi-user deployments.
- Use a licensed market-data source with exchange entitlements and point-in-time constituents.
- Move slow data refreshes to a background queue and materialize dashboard snapshots.
- Add structured LLM output validation and evaluation cases.
- Encrypt sensitive portfolio fields at rest and use a managed secret store.
- Add rate limits, CSRF protection if cookie auth is introduced, audit events, and data-retention controls.
