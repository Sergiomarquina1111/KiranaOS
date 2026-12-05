# Phase 4: Demand Forecasting Rolling-Origin Backtest

- **Dataset:** 120-day synthetic seasonal shop (`seed=42`, `profile=average`, 60 SKUs). Synthetic Poisson + weekday/payday/festival generation makes accuracy optimistic.
- **Horizon:** 7 days | **Tuned EWMA alpha (early windows only):** `0.15`
- **Early Tuning Cutoffs:** `[42, 49, 56, 63, 70]` | **Held-Out Last Cutoffs:** `[84, 91, 98, 105, 112]`
- **SKU Classes (pre-test classification):** `fast=14`, `medium=30`, `intermittent=16`

## Selected Best Model per Class (chosen strictly on Early Validation WAPE)

| SKU Class | n (SKUs) | Selected Winner | Held-Out Test WAPE | Held-Out Bias | Stockout Prec | Stockout Recall |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| fast | 14 | `croston_sba` | 0.4728 | -0.0859 | 0.833 | 0.673 |
| medium | 30 | `croston_sba` | 0.6165 | -0.0738 | 0.744 | 0.779 |
| intermittent | 16 | `croston_sba` | 1.1680 | -0.0075 | 0.833 | 0.606 |

## Asymmetric Stockout-Cost Selection (Under-Forecast 3x vs Over-Forecast 1x Penalty, Early Val)

| SKU Class | WAPE Winner | Asym-Cost Winner | Changed? | Test Asym Cost (WAPE vs Asym) | Test WAPE (WAPE vs Asym) | Test Bias (WAPE vs Asym) |
| --- | --- | --- | :---: | --- | --- | --- |
| fast | `croston_sba` | `ewma` | YES | 1.0315 vs 0.9438 | 0.4728 vs 0.4707 | -0.0859 vs -0.0024 |
| medium | `croston_sba` | `lightgbm` | YES | 1.3067 vs 1.2459 | 0.6165 vs 0.6050 | -0.0738 vs -0.0358 |
| intermittent | `croston_sba` | `croston_sba` | NO | 2.3435 vs 2.3435 | 1.1680 vs 1.1680 | -0.0075 vs -0.0075 |

## Held-Out Test Windows: All Models x SKU Class

| SKU Class | Model | n (windows) | WAPE | Asym Cost (3:1) | MAPE (y>0, n) | Bias | Stockout Prec | Stockout Recall | Selected? |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | :---: |
| fast | `naive_seasonal` | 70 | 0.6200 | 1.2835 | 0.6261 (n=452) | -0.0434 | 0.735 | 0.962 |  |
| fast | `ewma` | 70 | 0.4707 | 0.9438 | 0.4548 (n=452) | -0.0024 | 0.734 | 0.904 | ASYM |
| fast | `holt_winters` | 70 | 0.4849 | 0.9770 | 0.4759 (n=452) | -0.0072 | 0.755 | 0.769 |  |
| fast | `croston_sba` | 70 | 0.4728 | 1.0315 | 0.4276 (n=452) | -0.0859 | 0.833 | 0.673 | WAPE |
| fast | `lightgbm` | 70 | 0.4705 | 0.9844 | 0.4362 (n=452) | -0.0433 | 0.894 | 0.808 |  |
| medium | `naive_seasonal` | 150 | 0.7919 | 1.6095 | 0.6113 (n=780) | -0.0257 | 0.568 | 0.977 |  |
| medium | `ewma` | 150 | 0.6312 | 1.2338 | 0.3567 (n=780) | +0.0287 | 0.602 | 0.930 |  |
| medium | `holt_winters` | 150 | 0.6794 | 1.3445 | 0.4426 (n=780) | +0.0143 | 0.539 | 0.721 |  |
| medium | `croston_sba` | 150 | 0.6165 | 1.3067 | 0.3445 (n=780) | -0.0738 | 0.744 | 0.779 | WAPE |
| medium | `lightgbm` | 150 | 0.6050 | 1.2459 | 0.3223 (n=780) | -0.0358 | 0.714 | 0.814 | ASYM |
| intermittent | `naive_seasonal` | 80 | 1.2460 | 2.4759 | 0.6594 (n=160) | +0.0160 | 0.500 | 0.667 |  |
| intermittent | `ewma` | 80 | 1.1982 | 2.2485 | 0.5026 (n=160) | +0.1479 | 0.676 | 0.758 |  |
| intermittent | `holt_winters` | 80 | 1.2100 | 2.2945 | 0.5416 (n=160) | +0.1256 | 0.559 | 0.576 |  |
| intermittent | `croston_sba` | 80 | 1.1680 | 2.3435 | 0.5592 (n=160) | -0.0075 | 0.833 | 0.606 | WAPE,ASYM |
| intermittent | `lightgbm` | 80 | 1.3078 | 2.4592 | 0.5547 (n=160) | +0.1565 | 0.514 | 0.545 |  |
