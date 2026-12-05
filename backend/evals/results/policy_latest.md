# Phase 6: 120-Day Inventory Policy Simulation (20 Random Seeds)

- **Horizon:** 120 simulated days per run (after 30-day warm-up) across `n=20` paired seeds (`100..119`)
- **Matched Stream Guarantee:** Both policies see the exact same daily Poisson+calendar demand stream and fixed lead time (`2` days) per `(profile, seed, SKU)`.
- **Policies:** `(a) baseline`: reorder up to `2*reorder_level` when `stock + in_transit <= reorder_level`; `(b) forecast + safety`: causal EWMA (`alpha=0.15`) / Croston-SBA forecast + ABC safety factor `{'A': 1.65, 'B': 1.28, 'C': 1.0}`.
- **Intervals:** Mean +/- 95% Student-t CI across 20 seeds (`df=19`).

## Policy Comparison Across Shop Profiles (Mean +/- 95% CI)

| Profile | Policy | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |
| --- | --- | --- | --- | --- | --- |
| healthy | Baseline (`<= reorder_level`) | 3.03% +/- 0.13% | 96.44% +/- 0.19% | Rs 20,393 +/- 70 | Rs 26,766 +/- 1,613 |
| healthy | Forecast + Safety Stock | 0.50% +/- 0.04% | 99.62% +/- 0.04% | Rs 34,802 +/- 235 | Rs 3,686 +/- 367 |
| average | Baseline (`<= reorder_level`) | 1.74% +/- 0.09% | 97.65% +/- 0.16% | Rs 22,045 +/- 108 | Rs 14,594 +/- 1,041 |
| average | Forecast + Safety Stock | 0.53% +/- 0.05% | 99.52% +/- 0.06% | Rs 31,617 +/- 310 | Rs 3,789 +/- 598 |
| stressed | Baseline (`<= reorder_level`) | 0.41% +/- 0.07% | 99.25% +/- 0.17% | Rs 25,386 +/- 135 | Rs 3,260 +/- 731 |
| stressed | Forecast + Safety Stock | 0.56% +/- 0.05% | 99.26% +/- 0.10% | Rs 24,667 +/- 383 | Rs 4,001 +/- 491 |

## Safety-Stock `z` Sweep on `average` Profile (Stockout vs Working Capital Tradeoff, n=20 seeds)

| Safety Factor `z` | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |
| ---: | --- | --- | --- | --- |
| `0.50` | 1.59% +/- 0.08% | 98.44% +/- 0.11% | Rs 25,441 +/- 256 | Rs 14,009 +/- 1,052 |
| `0.85` | 1.02% +/- 0.07% | 99.02% +/- 0.08% | Rs 27,551 +/- 281 | Rs 8,825 +/- 757 |
| `1.00` | 0.87% +/- 0.06% | 99.18% +/- 0.08% | Rs 28,432 +/- 275 | Rs 7,237 +/- 728 |
| `1.28` | 0.59% +/- 0.05% | 99.46% +/- 0.05% | Rs 30,226 +/- 281 | Rs 4,870 +/- 581 |
| `1.65` | 0.35% +/- 0.04% | 99.67% +/- 0.05% | Rs 32,604 +/- 319 | Rs 2,883 +/- 485 |
| `2.00` | 0.21% +/- 0.04% | 99.81% +/- 0.05% | Rs 34,792 +/- 320 | Rs 1,604 +/- 403 |
