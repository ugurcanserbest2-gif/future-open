# Future Investing — public data feed

Only public source-attributed observations and independently summarized primary-source research. No application source, secrets, portfolio data, vendor-restricted quotations or investment scores.

- `data/latest.json`: schema 1, Android snapshot; UTC publication timestamp.
- `data/research.json`: separately reviewed research notes; only changed primary-source evidence.
- Brent and Henry Hub spot observations: US EIA, public-domain federal data (see https://www.eia.gov/about/copyrights_reuse.php). Prices have publication lags and holidays; no interpolation. Sources and dates are retained. Failure preserves the last good observations.
- Daily GitHub Actions schedule 05:23 UTC (08:23 Türkiye), subject to GitHub runner scheduling. Manual workflow dispatch is available. Changes in research notes trigger the same publisher. No commit on unchanged data; no paid service or AI dispatch.
- No claim of live prices, returns or scoring. Other assets remain missing until a permitted source is validated.
