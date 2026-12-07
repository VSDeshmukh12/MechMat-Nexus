# MMN — Model Evaluation Summary (Milestone 2)

All numbers are produced by `scripts/03_train_models.py` and read from `reports/*.csv`. Nothing was tuned to raise scores: every model uses fixed near-default settings, seed 42.

## Method in plain language
- **Validation groups:** rows that share an identical 6-value numeric signature *or* the same Material name are tied together, so the same alloy (e.g. listed under ANSI and DIN) never appears in both training and test.
- **Hold-out test:** 20% of groups kept aside; never used to pick models.
- **Grouped 5-fold CV** on the remaining 80%; the **best model per task is chosen by mean CV RMSE only** (baseline excluded).
- **Leave-one-family-out (LOFO):** train on all other families, test on the unseen one (steel, aluminium, cast iron, copper-base, magnesium). This is the hardest, most honest test of 'does it generalise to a new class of material?'.
- **Final saved models** are refit on all rows after evaluation; the reported metrics are from *before* that refit.

## 1. Results by task (best model by grouped CV)
| Task | n used | Best model | CV R² (mean ± SD) | CV MAE | CV RMSE | Hold-out R² | Hold-out MAE | Hold-out RMSE | Mean-baseline CV R² | Ridge CV R² |
|---|---|---|---|---|---|---|---|---|---|---|
| Sy_from_Su | 1544 | Gradient Boosting | 0.958 ± 0.008 | 44.8 MPa | 59.3 | 0.960 | 42.7 | 54.2 | -0.009 | 0.940 |
| Su_from_Sy | 1544 | Gradient Boosting | 0.958 ± 0.008 | 52.8 MPa | 67.0 | 0.954 | 52.5 | 67.2 | -0.017 | 0.950 |
| A5_from_Su_Sy | 1338 | Extra Trees | 0.854 ± 0.051 | 3.1 % | 4.7 | 0.826 | 3.0 | 4.8 | -0.008 | 0.570 |
| Bhn_from_Su | 463 | Extra Trees | 0.967 ± 0.022 | 11.2 HB | 19.8 | 0.988 | 7.6 | 12.6 | -0.011 | 0.939 |
| Su_context_only | 1544 | Gradient Boosting | 0.640 ± 0.054 | 148.7 MPa | 196.3 | 0.628 | 147.4 | 191.8 | -0.017 | 0.529 |
| Sy_context_only | 1544 | Gradient Boosting | 0.581 ± 0.046 | 137.6 MPa | 189.2 | 0.631 | 122.5 | 164.4 | -0.009 | 0.442 |

Full per-model tables: `reports/metrics_cv_grouped.csv`, `reports/metrics_holdout.csv`. Plots: `reports/figures/`.

## 2. Leave-one-family-out (best model per task; R² is computed inside the held-out family)
| Task | Held-out family | n | R² | MAE |
|---|---|---|---|---|
| Sy_from_Su | Aluminium alloy | 251 | 0.76 | 44.7 MPa |
| Sy_from_Su | Cast iron | 113 | 0.72 | 50.7 MPa |
| Sy_from_Su | Copper-base / other non-ferrous | 183 | 0.51 | 49.1 MPa |
| Sy_from_Su | Magnesium alloy | 37 | 0.39 | 29.9 MPa |
| Sy_from_Su | Steel / ferrous | 960 | 0.57 | 115.7 MPa |
| Su_from_Sy | Aluminium alloy | 251 | 0.72 | 55.2 MPa |
| Su_from_Sy | Cast iron | 113 | 0.79 | 76.1 MPa |
| Su_from_Sy | Copper-base / other non-ferrous | 183 | 0.57 | 71.8 MPa |
| Su_from_Sy | Magnesium alloy | 37 | -0.03 | 34.7 MPa |
| Su_from_Sy | Steel / ferrous | 960 | 0.44 | 138.0 MPa |
| A5_from_Su_Sy | Aluminium alloy | 232 | 0.02 | 5.5 % |
| A5_from_Su_Sy | Cast iron | 32 | -7.98 | 11.9 % |
| A5_from_Su_Sy | Copper-base / other non-ferrous | 166 | -2.40 | 25.2 % |
| A5_from_Su_Sy | Magnesium alloy | 37 | 0.14 | 3.2 % |
| A5_from_Su_Sy | Steel / ferrous | 871 | -1.46 | 13.5 % |
| Bhn_from_Su | Aluminium alloy | 159 | -14.73 | 110.0 HB |
| Bhn_from_Su | Cast iron | 26 | -0.30 | 49.6 HB |
| Bhn_from_Su | Steel / ferrous | 278 | 0.12 | 55.3 HB |
| Su_context_only | Aluminium alloy | 251 | -0.00 | 98.5 MPa |
| Su_context_only | Cast iron | 113 | 0.43 | 125.8 MPa |
| Su_context_only | Copper-base / other non-ferrous | 183 | -2.36 | 220.0 MPa |
| Su_context_only | Magnesium alloy | 37 | 0.15 | 32.6 MPa |
| Su_context_only | Steel / ferrous | 960 | -0.31 | 239.8 MPa |
| Sy_context_only | Aluminium alloy | 251 | -0.02 | 85.5 MPa |
| Sy_context_only | Cast iron | 113 | 0.00 | 94.3 MPa |
| Sy_context_only | Copper-base / other non-ferrous | 183 | -6.97 | 269.8 MPa |
| Sy_context_only | Magnesium alloy | 37 | 0.25 | 35.9 MPa |
| Sy_context_only | Steel / ferrous | 960 | -0.14 | 213.2 MPa |

## 3. Leakage and sanity checks
- Target never appears among the inputs (asserted in code and in `05_verify.py`).
- Highly correlated inputs (|Spearman| > 0.85): `Su` → Sy in Sy_from_Su (ρ=0.919); `Sy` → Su in Su_from_Sy (ρ=0.919); `Su` → Bhn in Bhn_from_Su (ρ=0.905). These are legitimate engineering relationships (e.g. Su ≈ 3.45 × HB) but mean those tasks are **conversions between related properties**, not discovery of new information. The `*_context_only` tasks are the version with no strength input.
- Shuffled-target test (train on randomly permuted targets; test R² should be ≈ 0 or negative): Sy_from_Su -0.17, Su_from_Sy -0.12, A5_from_Su_Sy -0.33, Bhn_from_Su -0.17, Su_context_only 0.01, Sy_context_only -0.04. No sign of pipeline leakage.
- Group-disjoint splits verified for hold-out and every CV fold.

## 4. What the results actually say (honest reading)
1. **Sy ↔ Su and Bhn ← Su are strong (R² ≈ 0.94–0.99 inside the dataset)**, but a plain linear model already scores 0.94, so most of this is the well-known near-linear relation between strength and hardness, not machine-learning magic. Tree ensembles add a few R² points through family/condition effects.
2. **A5 (elongation) is moderate** (CV R² ≈ 0.85 best, wider fold-to-fold spread; hold-out lower than CV). Expect typical errors of about 3–5 percentage points.
3. **Context-only models are weak** (R² ≈ 0.6 for Su, ≈ 0.6 for Sy; typical error ≈ 150 MPa). Without a strength input the model can only say 'a typical value for this family and condition'. Predicted values form horizontal bands in the plots for this reason.
4. **Generalisation to an unseen family is much worse than the in-family scores.** Sy/Su conversions transfer moderately (R² ≈ 0.4–0.8) to unseen aluminium, cast iron, copper-base and steel, but are unreliable for magnesium (Sy 0.39, Su −0.03; only 37 rows). **A5 and Bhn do not transfer** (Bhn from Su for unseen aluminium has an MAE above 100 HB; A5 R² is ≤ 0.14 for every unseen family and strongly negative for cast iron, copper-base and steel), and context-only models are roughly no better than guessing the mean for most unseen families. In-family scores should therefore not be read as 'works for any material'.
5. In-family CV/hold-out scores are probably still **somewhat optimistic**: equivalent alloys listed in different standards with slightly different names or values are not always caught by the grouping rule. LOFO is the pessimistic bound; the truth for a new grade of a known family lies in between.
6. Hold-out and CV disagree by a few R² points on small tasks (e.g. Bhn, n_test = 82), which is ordinary sampling noise, not a better model.

## 5. Limitations
- Handbook values from mixed standards; source type (minimum vs typical) is unknown. Units are consistent with, but not proven to be, MPa / HB / % / kg/m³.
- No composition or processing parameters. Heat treatment is a coarse rule-based class and 48% of rows are 'unspecified'.
- `Family` and `HT_class` are my rule-based derivations, not source columns.
- Steel is ~62% of the data; magnesium has 37 rows; hardness exists only for steel, aluminium and 26 cast-iron rows.
- No hyper-parameter tuning, no uncertainty intervals yet (not claimed). XGBoost/SHAP not installed here and not used; permutation importance is provided instead.
- Neural networks were **not** trained (not justified by ~1,150 distinct records; see audit).

## 6. Recommended use in the app (for the next milestones)
- Prediction Studio should show the task kind, the training range, an extrapolation warning, and for any prediction of a family-specific property outside the families seen in training, a 'low reliability' label based on the LOFO results above.
- Do not offer HV or `Use` prediction. Offer the context-only models only with an explicit 'typical value for this class' label.