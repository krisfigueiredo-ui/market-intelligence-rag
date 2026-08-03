# Metric definitions

| Metric | Definition | Important caveat |
| --- | --- | --- |
| Daily return | Latest adjusted close / prior adjusted close − 1 | Not intraday performance; provider adjustments may change |
| Weekly return | Latest adjusted close / close five sessions earlier − 1 | Holiday weeks can use a shorter available anchor |
| Diversified top five | Highest-ranked names with no repeated sector | Research screen, not optimization or advice |
| Market value | Current price × open quantity | Quote may be delayed |
| Cost basis | Remaining reconstructed purchase cost plus recorded fees | Not tax-lot or corporate-action complete |
| Unrealized P&L | Market value − cost basis | Excludes taxes and unrecorded costs |
| Position weight | Position market value / total tracked market value | Cash outside the ledger is excluded |
| Portfolio return | (Tracked market value / tracked cost basis) − 1 | Not time weighted; contribution timing matters |
| Annualized return | Geometric annualization of the available portfolio mark-to-market series | Sensitive to the available observation window and current-quantity approximation |
| Annualized volatility | Sample standard deviation of daily returns × √252 | Historical dispersion is not a forecast of future risk |
| Maximum drawdown | Worst peak-to-trough decline in the available portfolio series | Depends on series frequency and start date |
| Positive weeks | Weeks with a positive week-over-week close / total observed weeks | Does not measure return magnitude or risk-adjusted performance |
| Benchmark return | Latest benchmark close / first displayed close − 1 | Must use the same displayed window as the portfolio comparison |
| Alpha | Portfolio return − benchmark return | Does not adjust for beta, volatility, factor exposure, or taxes |
| Projection | Future value of initial balance plus end-of-week contributions at a constant assumed annual return | Illustration only; not a forecast |

## Scorecard quality bar

A production scorecard should reconcile to a brokerage or portfolio-accounting system and include time-weighted return, money-weighted return, drawdown, volatility, concentration, tax impact, fees, and benchmark suitability. Northstar keeps missing inputs visible instead of manufacturing precision.
