# Phase 6b-fix: 120-Day Matched-Inventory Policy Simulation (20 Random Seeds)

- **Horizon:** 120 simulated days per run (after 30-day warm-up) across `n=20` paired seeds (`100..119`)
- **Matched Stream Guarantee:** Baseline (`m x reorder_level`) and Forecast + Safety (`z`) see identical daily Poisson+calendar demand streams and fixed lead time (`2` days) per `(profile, seed, SKU)`.
- **Asymmetric-Cost Forecast Models Used (`fast` / `medium` / `intermittent`):** `fast=ewma (alpha=0.15)`, `medium=lightgbm (pooled causal, 30d refit)`, `intermittent=croston_sba` (confirmed matching Phase 6b `3:1` asymmetric stockout-cost selection in `forecast_latest.md`).
- **Sweeps:** Baseline multiplier `m` in `[0.6, 0.8, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5]`; Forecast safety factor `z` in `[0.5, 0.85, 1.0, 1.28, 1.65, 2.0]` (plus ABC-tiered `z={'A': 1.65, 'B': 1.28, 'C': 1.0}`).
- **Tradeoff Plot:** `backend/evals/results/policy_tradeoff.png`
- **Intervals:** Mean +/- 95% Student-t CI across 20 seeds (`df=19`).

## 1. Default Policy Snapshot (`1.0x` Baseline vs Forecast + ABC Safety Stock)

| Profile | Policy | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |
| --- | --- | --- | --- | --- | --- |
| healthy | Baseline (`1.0x reorder_level`) | 3.03% +/- 0.13% | 96.44% +/- 0.19% | Rs 20,393 +/- 70 | Rs 26,766 +/- 1,613 |
| healthy | Forecast + ABC Safety | 0.49% +/- 0.05% | 99.62% +/- 0.04% | Rs 34,122 +/- 278 | Rs 3,568 +/- 361 |
| average | Baseline (`1.0x reorder_level`) | 1.74% +/- 0.09% | 97.65% +/- 0.16% | Rs 22,045 +/- 108 | Rs 14,594 +/- 1,041 |
| average | Forecast + ABC Safety | 0.55% +/- 0.06% | 99.51% +/- 0.06% | Rs 30,831 +/- 430 | Rs 3,756 +/- 563 |
| stressed | Baseline (`1.0x reorder_level`) | 0.41% +/- 0.07% | 99.25% +/- 0.17% | Rs 25,386 +/- 135 | Rs 3,260 +/- 731 |
| stressed | Forecast + ABC Safety | 0.59% +/- 0.06% | 99.21% +/- 0.12% | Rs 23,999 +/- 403 | Rs 3,982 +/- 636 |

## 2. Matched-Inventory Frontier Comparison (Interpolated Baseline vs Forecast at Equal Avg Inventory Held)

### `healthy` profile
- **Empirical Finding:** Mixed crossover across matched inventory: Forecast beats baseline at 3/6 points (Rs 32,716..37,580), while scaled baseline beats forecast at 3/6 points (Rs 27,615..30,834).

| Forecast `z` | Matched Avg Inv (Rs) | Forecast Lost Sales (Rs) | Interp. Baseline Lost Sales (Rs) | Delta (Forecast - Baseline) | Forecast Stockout % | Interp. Baseline Stockout % |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.50` | Rs 27,615 | Rs 14,270 | Rs 8,930 | +5,340 | 1.61% | 1.06% |
| `0.85` | Rs 29,821 | Rs 8,472 | Rs 7,060 | +1,412 | 1.02% | 0.84% |
| `1.00` | Rs 30,834 | Rs 6,982 | Rs 6,211 | +771 | 0.81% | 0.75% |
| `1.28` | Rs 32,716 | Rs 4,581 | Rs 4,633 | -51 | 0.55% | 0.56% |
| `1.65` | Rs 35,186 | Rs 2,643 | Rs 2,718 | -75 | 0.31% | 0.34% |
| `2.00` | Rs 37,580 | Rs 1,678 | Rs 2,148 | -470 | 0.20% | 0.27% |

### `average` profile
- **Empirical Finding:** Mixed crossover across matched inventory: Forecast beats baseline at 2/6 points (Rs 31,813..34,033), while scaled baseline beats forecast at 4/6 points (Rs 24,626..29,429).

| Forecast `z` | Matched Avg Inv (Rs) | Forecast Lost Sales (Rs) | Interp. Baseline Lost Sales (Rs) | Delta (Forecast - Baseline) | Forecast Stockout % | Interp. Baseline Stockout % |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.50` | Rs 24,626 | Rs 13,991 | Rs 11,092 | +2,899 | 1.64% | 1.33% |
| `0.85` | Rs 26,759 | Rs 8,526 | Rs 8,196 | +329 | 1.02% | 0.99% |
| `1.00` | Rs 27,688 | Rs 7,179 | Rs 6,936 | +243 | 0.88% | 0.85% |
| `1.28` | Rs 29,429 | Rs 4,784 | Rs 4,688 | +96 | 0.59% | 0.59% |
| `1.65` | Rs 31,813 | Rs 2,802 | Rs 3,634 | -832 | 0.35% | 0.46% |
| `2.00` | Rs 34,033 | Rs 1,520 | Rs 2,652 | -1,132 | 0.20% | 0.34% |

### `stressed` profile
- **Empirical Finding:** Mixed crossover across matched inventory: Forecast beats baseline at 4/6 points (Rs 21,418..26,612), while scaled baseline beats forecast at 2/6 points (Rs 18,943..20,646).

| Forecast `z` | Matched Avg Inv (Rs) | Forecast Lost Sales (Rs) | Interp. Baseline Lost Sales (Rs) | Delta (Forecast - Baseline) | Forecast Stockout % | Interp. Baseline Stockout % |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.50` | Rs 18,943 | Rs 13,653 | Rs 9,750 | +3,903 | 1.71% | 1.23% |
| `0.85` | Rs 20,646 | Rs 9,105 | Rs 8,035 | +1,070 | 1.14% | 1.01% |
| `1.00` | Rs 21,418 | Rs 7,176 | Rs 7,257 | -82 | 0.93% | 0.92% |
| `1.28` | Rs 22,827 | Rs 5,410 | Rs 5,838 | -428 | 0.66% | 0.74% |
| `1.65` | Rs 24,732 | Rs 3,250 | Rs 3,918 | -668 | 0.42% | 0.50% |
| `2.00` | Rs 26,612 | Rs 2,290 | Rs 2,854 | -564 | 0.27% | 0.36% |

## 3. Full Policy Curves Across Profiles (Mean +/- 95% CI, n=20 seeds)

| Profile | Policy / Setting | Avg Inventory Value (Rs) | Total Lost Sales (Rs) | Stockout Rate (% SKU-days) | Service Level (% units) |
| --- | --- | --- | --- | --- | --- |
| healthy | Baseline `0.60x` | Rs 9,959 +/- 60 | Rs 126,945 +/- 3,548 | 13.03% +/- 0.21% | 84.49% +/- 0.27% |
| healthy | Baseline `0.80x` | Rs 14,307 +/- 53 | Rs 63,319 +/- 2,527 | 6.73% +/- 0.20% | 91.92% +/- 0.24% |
| healthy | Baseline `1.00x` | Rs 20,393 +/- 70 | Rs 26,766 +/- 1,613 | 3.03% +/- 0.13% | 96.44% +/- 0.19% |
| healthy | Baseline `1.25x` | Rs 27,628 +/- 109 | Rs 8,899 +/- 837 | 1.06% +/- 0.08% | 98.75% +/- 0.12% |
| healthy | Baseline `1.50x` | Rs 34,926 +/- 97 | Rs 2,780 +/- 390 | 0.35% +/- 0.04% | 99.58% +/- 0.06% |
| healthy | Baseline `1.75x` | Rs 41,986 +/- 119 | Rs 1,100 +/- 299 | 0.13% +/- 0.02% | 99.85% +/- 0.04% |
| healthy | Baseline `2.00x` | Rs 49,555 +/- 117 | Rs 288 +/- 137 | 0.04% +/- 0.02% | 99.96% +/- 0.02% |
| healthy | Baseline `2.25x` | Rs 57,061 +/- 110 | Rs 76 +/- 53 | 0.01% +/- 0.01% | 99.99% +/- 0.01% |
| healthy | Baseline `2.50x` | Rs 64,099 +/- 127 | Rs 28 +/- 27 | 0.00% +/- 0.00% | 100.00% +/- 0.00% |
| healthy | Forecast `z=0.50` | Rs 27,615 +/- 227 | Rs 14,270 +/- 665 | 1.61% +/- 0.06% | 98.62% +/- 0.06% |
| healthy | Forecast `z=0.85` | Rs 29,821 +/- 246 | Rs 8,472 +/- 595 | 1.02% +/- 0.06% | 99.18% +/- 0.06% |
| healthy | Forecast `z=1.00` | Rs 30,834 +/- 244 | Rs 6,982 +/- 397 | 0.81% +/- 0.04% | 99.35% +/- 0.05% |
| healthy | Forecast `z=1.28` | Rs 32,716 +/- 263 | Rs 4,581 +/- 409 | 0.55% +/- 0.05% | 99.56% +/- 0.04% |
| healthy | Forecast `z=1.65` | Rs 35,186 +/- 276 | Rs 2,643 +/- 407 | 0.31% +/- 0.03% | 99.75% +/- 0.03% |
| healthy | Forecast `z=2.00` | Rs 37,580 +/- 302 | Rs 1,678 +/- 282 | 0.20% +/- 0.02% | 99.84% +/- 0.02% |
| average | Baseline `0.60x` | Rs 11,208 +/- 88 | Rs 82,524 +/- 2,592 | 9.04% +/- 0.17% | 88.16% +/- 0.29% |
| average | Baseline `0.80x` | Rs 15,775 +/- 102 | Rs 37,455 +/- 1,874 | 4.27% +/- 0.15% | 94.33% +/- 0.27% |
| average | Baseline `1.00x` | Rs 22,045 +/- 108 | Rs 14,594 +/- 1,041 | 1.74% +/- 0.09% | 97.65% +/- 0.16% |
| average | Baseline `1.25x` | Rs 29,303 +/- 112 | Rs 4,744 +/- 605 | 0.59% +/- 0.05% | 99.21% +/- 0.09% |
| average | Baseline `1.50x` | Rs 36,741 +/- 115 | Rs 1,454 +/- 293 | 0.20% +/- 0.04% | 99.76% +/- 0.06% |
| average | Baseline `1.75x` | Rs 43,818 +/- 95 | Rs 642 +/- 201 | 0.08% +/- 0.02% | 99.90% +/- 0.03% |
| average | Baseline `2.00x` | Rs 51,412 +/- 126 | Rs 120 +/- 58 | 0.02% +/- 0.01% | 99.98% +/- 0.01% |
| average | Baseline `2.25x` | Rs 58,902 +/- 127 | Rs 31 +/- 37 | 0.00% +/- 0.00% | 100.00% +/- 0.01% |
| average | Baseline `2.50x` | Rs 65,846 +/- 133 | Rs 26 +/- 34 | 0.00% +/- 0.00% | 100.00% +/- 0.01% |
| average | Forecast `z=0.50` | Rs 24,625 +/- 370 | Rs 13,991 +/- 1,089 | 1.64% +/- 0.09% | 98.41% +/- 0.11% |
| average | Forecast `z=0.85` | Rs 26,759 +/- 401 | Rs 8,526 +/- 788 | 1.02% +/- 0.08% | 99.02% +/- 0.09% |
| average | Forecast `z=1.00` | Rs 27,688 +/- 385 | Rs 7,179 +/- 768 | 0.88% +/- 0.07% | 99.18% +/- 0.08% |
| average | Forecast `z=1.28` | Rs 29,429 +/- 392 | Rs 4,784 +/- 558 | 0.60% +/- 0.05% | 99.46% +/- 0.06% |
| average | Forecast `z=1.65` | Rs 31,813 +/- 444 | Rs 2,802 +/- 472 | 0.35% +/- 0.04% | 99.68% +/- 0.05% |
| average | Forecast `z=2.00` | Rs 34,033 +/- 423 | Rs 1,520 +/- 354 | 0.20% +/- 0.03% | 99.82% +/- 0.04% |
| stressed | Baseline `0.60x` | Rs 14,085 +/- 113 | Rs 25,228 +/- 2,517 | 3.14% +/- 0.21% | 94.57% +/- 0.44% |
| stressed | Baseline `0.80x` | Rs 18,942 +/- 115 | Rs 9,750 +/- 1,509 | 1.23% +/- 0.13% | 97.85% +/- 0.28% |
| stressed | Baseline `1.00x` | Rs 25,386 +/- 135 | Rs 3,260 +/- 731 | 0.41% +/- 0.07% | 99.25% +/- 0.17% |
| stressed | Baseline `1.25x` | Rs 32,688 +/- 123 | Rs 845 +/- 293 | 0.10% +/- 0.03% | 99.79% +/- 0.08% |
| stressed | Baseline `1.50x` | Rs 40,120 +/- 115 | Rs 212 +/- 136 | 0.03% +/- 0.01% | 99.95% +/- 0.03% |
| stressed | Baseline `1.75x` | Rs 47,218 +/- 133 | Rs 89 +/- 63 | 0.01% +/- 0.01% | 99.98% +/- 0.02% |
| stressed | Baseline `2.00x` | Rs 54,973 +/- 148 | Rs 17 +/- 21 | 0.00% +/- 0.00% | 100.00% +/- 0.01% |
| stressed | Baseline `2.25x` | Rs 62,417 +/- 143 | Rs 0 +/- 0 | 0.00% +/- 0.00% | 100.00% +/- 0.00% |
| stressed | Baseline `2.50x` | Rs 69,538 +/- 185 | Rs 0 +/- 0 | 0.00% +/- 0.00% | 100.00% +/- 0.00% |
| stressed | Forecast `z=0.50` | Rs 18,943 +/- 320 | Rs 13,653 +/- 1,243 | 1.71% +/- 0.10% | 97.55% +/- 0.22% |
| stressed | Forecast `z=0.85` | Rs 20,646 +/- 350 | Rs 9,105 +/- 938 | 1.14% +/- 0.08% | 98.36% +/- 0.18% |
| stressed | Forecast `z=1.00` | Rs 21,418 +/- 343 | Rs 7,176 +/- 839 | 0.92% +/- 0.07% | 98.66% +/- 0.16% |
| stressed | Forecast `z=1.28` | Rs 22,827 +/- 380 | Rs 5,410 +/- 747 | 0.66% +/- 0.06% | 99.04% +/- 0.14% |
| stressed | Forecast `z=1.65` | Rs 24,733 +/- 419 | Rs 3,250 +/- 603 | 0.42% +/- 0.06% | 99.42% +/- 0.11% |
| stressed | Forecast `z=2.00` | Rs 26,612 +/- 437 | Rs 2,290 +/- 438 | 0.27% +/- 0.04% | 99.61% +/- 0.08% |
