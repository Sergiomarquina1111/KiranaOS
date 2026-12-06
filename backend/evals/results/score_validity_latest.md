# Phase 6: Dukaan Score Internal-Consistency Check (200 Random Synthetic Shops)

- **Dataset:** `200` random synthetic shops (`seed=2026`, `30d` POS history) driven by `latent_z ~ Uniform(0, 1)` + independent Gaussian driver noise.
- **Spearman Rank Correlation (`rho`):** **0.9619** (95% bootstrap CI `[0.9455, 0.9708]`)
- **Pearson Linear Correlation (`r`):** **0.9429**

> **Internal Consistency Check (Not Predictive Validation):** The synthetic generator's latent health parameter `z` directly drives the same shop KPIs (`sales_mult`, `stock_mult`, `udhaar_balance_mult`, `aging_shift`, `dead_stock_mult`, `upi_share`, `skip_day_prob`, `volatility`) that the scorecard aggregates. Therefore, high correlation is expected and verifies that the pipeline is monotonic and bug-free on synthetic data; it does **not** establish predictive credit validity on real merchant defaults. Decile progression is broadly monotonic with realistic Gaussian noise visible in middle deciles (notably noisy decile D5 dipping to `min 573`).

## Dukaan Score by Latent Health Decile (Decile 1 = Lowest Health, Decile 10 = Highest Health)

| Latent Decile | n | Mean `z` (`z` range) | Mean Score (300-900) | Std Dev | Min..Max |
| :---: | ---: | --- | ---: | ---: | :---: |
| D1 | 20 | 0.075 [0.02, 0.11] | **582.5** | 56.4 | 485..662 |
| D2 | 20 | 0.150 [0.12, 0.19] | **602.0** | 36.3 | 538..668 |
| D3 | 20 | 0.242 [0.19, 0.29] | **654.2** | 29.5 | 581..705 |
| D4 | 20 | 0.350 [0.30, 0.39] | **687.5** | 20.8 | 653..725 |
| D5 | 20 | 0.454 [0.39, 0.50] | **703.9** | 38.2 | 573..753 |
| D6 | 20 | 0.559 [0.50, 0.60] | **740.5** | 24.0 | 693..788 |
| D7 | 20 | 0.648 [0.60, 0.70] | **759.5** | 17.1 | 723..785 |
| D8 | 20 | 0.767 [0.71, 0.82] | **787.5** | 22.3 | 748..829 |
| D9 | 20 | 0.876 [0.83, 0.93] | **820.8** | 13.8 | 796..845 |
| D10 | 20 | 0.962 [0.93, 1.00] | **834.0** | 13.7 | 801..851 |
