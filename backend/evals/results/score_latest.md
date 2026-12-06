# Phase 4: Dukaan Score & Counterfactual Optimizer Evaluation

Weights are hand-set (`turnover=0.25, udhaar=0.25, stability=0.15, digital=0.20, dead_stock=0.15`) mapping linearly from factor health ratios to integer points in `[300, 900]`.

## Profile Discrimination & Exact Point Reconciliation (seed=42, days=30)

| Profile | Score (300-900) | Band | Factor Sum Reconciled? | +40 Counterfactual Feasible? | Achieved Gain | Est. Cost (Rs) |
| --- | ---: | --- | :---: | :---: | ---: | ---: |
| healthy | 846 | Prime | True | False | +18 | Rs 1087 |
| average | 753 | Prime | True | True | +46 | Rs 2361 |
| stressed | 581 | Fair | True | True | +43 | Rs 543 |

## +/-20% Weight Sensitivity Analysis (10 Perturbations across 3 Profiles)

- **Baseline Ordering (`healthy > average > stressed`):** `846 > 753 > 581` (`True`)
- **Rank Stability across 10 +/-20% Weight Perturbations:** **100.0%**

| Factor Perturbed | Shift | Healthy | Average | Stressed | Rank Preserved? |
| --- | ---: | ---: | ---: | ---: | :---: |
| `turnover_velocity` | -20% | 845 | 746 | 571 | True |
| `turnover_velocity` | +20% | 848 | 758 | 591 | True |
| `udhaar_recovery` | -20% | 845 | 749 | 584 | True |
| `udhaar_recovery` | +20% | 848 | 755 | 579 | True |
| `revenue_stability` | -20% | 847 | 753 | 582 | True |
| `revenue_stability` | +20% | 846 | 751 | 581 | True |
| `digital_logging` | -20% | 848 | 753 | 581 | True |
| `digital_logging` | +20% | 845 | 752 | 582 | True |
| `dead_stock_ratio` | -20% | 848 | 761 | 590 | True |
| `dead_stock_ratio` | +20% | 845 | 744 | 573 | True |
