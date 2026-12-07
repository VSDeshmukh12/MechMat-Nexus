# MMN — Dataset Audit Report (Milestone 1, audit stage)
Date: 2026-12-05 · Script: `scripts/01_audit_dataset.py` · Machine-readable numbers: `reports/audit_summary.json`
Original files preserved read-only in `data/original/` with SHA-256 in `data/ORIGINAL_SHA256.txt` (Data.csv = 9bc33daf…b50e).
**No cleaning, no model training done at this stage.**

## 1. What was supplied
| File | Role |
|---|---|
| `Data.csv` | Primary raw dataset, 1,552 rows × 15 columns, handbook-style material property table |
| `material.csv` | Derived from Data.csv (see dictionary) — adds a rule-based `Use` flag |
| `Decision Tree.py`, `decision_tree.png` | Script + picture of a tree trained to learn the `Use` rule |

## 2. Size and coverage
- 1,552 rows; 1,225 distinct `Material` names; 8 standards (ANSI 622, GOST 323, CSN 172, DIN 114, ISO 91, NF 91, BS 72, JIS 67).
- Rough material families (name + density rule, to be refined at cleaning): steel/ferrous 968, aluminium 251, copper-base/other non-ferrous 183, cast iron 113, magnesium 37.
- Complete columns (no missing): Su, Sy, E, G, mu, Ro. Missing: A5 13.3%, Heat treatment 48.3%, Desc 36.8%, Bhn 70.2%, pH 87.6%, HV 89.4%.

## 3. Candidate targets
| Property | Rows with a value | Verdict |
|---|---|---|
| Su (tensile) | 1,552 | **Primary target** |
| Sy (yield) | 1,552 (8 are "max" limits) | **Primary target** (1,544 usable) |
| A5 (elongation) | 1,346 | **Good secondary target** |
| Bhn (Brinell) | 463 (steel 278, Al 159, cast iron 26) | **Secondary target**, restricted scope, label as limited |
| HV (Vickers) | 165 | Too small / never overlaps Bhn → not a model target (display only) |
| E, G, mu, Ro | 1,552 | **Not meaningful targets** — only 100 distinct (E,G,mu,Ro) combos; they are near-constants per material family. G is derivable from E and mu. Use as *features/context* and for recommendation constraints (density). |
| pH | 193 | Undocumented meaning → exclude |
| Use | 1,552 | A deterministic rule on the inputs (verified) → not a target |

**Important framing:** the dataset has **no chemical composition and no process parameters** (only a free-text heat-treatment label). So the models can only do *property-to-property and context-based prediction* (e.g. "given Su, family and condition, estimate Sy / hardness / elongation"). I will not present this as predicting properties from composition.

## 4. Data-quality problems (all verified by code)
1. **Corrupt shear modulus G — 51 rows** (all ANSI stainless SAE 30xxx): G = 743,000 (29 rows) or 769,000 (22 rows). E/(2(1+mu)) gives ≈ 74,000–77,000, so a digit error is likely. Not fixed silently; proposal: set to missing + flag. Low impact (G is not a target).
2. **Sy stored as text with " max" — 8 rows** (e.g. "280 max"). These are spec upper limits, not values → excluded from training, kept flagged. In 4 rows Sy > Su (Copper C51100, C70400, EN FeP01, DIN St1203).
3. **Duplicates:** 4 exact duplicate pairs (excl. ID, all NF); 92 repeated (Std, Material, Heat treatment) keys, of which 46 of 50 key groups hold *conflicting* Su/Sy (e.g. cast-iron sub-grades share one name) → `Material` is not a unique grade ID. 394 rows share an identical 6-property numeric signature with an earlier row (1,158 distinct signatures).
4. **Same alloy under several standards** (ANSI/GOST/DIN/EN equivalents) → near-twin rows. A random row split would leak.
5. **Heat treatment is free text** (44 values, 48.3% missing, mixed with process terms like "Wrought", "sand casting").
6. **Mixed standards and unknown provenance:** no source column, and the file does not say whether Su/Sy are minimum-specified or typical values. Must be stated as a limitation.
7. **Imbalance:** steel ≈ 62% of rows; magnesium 37 rows; cast iron hardness only 26 rows.
8. `material.csv`: 750 names with trailing spaces; `Use` is rule-derived (matches the script's windows on 100% of rows, 135 True / 1,417 False), so the decision tree in the PNG just re-learns a rule and is not evidence of "AI".
9. Sanity checks that passed: Su 69–2,220 MPa and Sy 28–2,048 MPa are plausible (highest = SAE 5160 tempered at 400 °F); A5 within 0–100; Su/Bhn median 3.49 (matches the well-known ≈3.45 rule); G within 5% of E/(2(1+mu)) for 1,213 rows; no negative or zero values.

## 5. Is there enough data for ANN / deep learning?
**No — not justified.** Effective sample size is ~1,158 distinct records (hardness 463/165), with only about 6–10 usable inputs, no composition, strong near-linear relationships (Su–Sy Spearman 0.92, Su–Bhn 0.90) and heavy duplication. Tree ensembles will match or beat a neural net here and are easier to explain. A small sklearn MLP can be added later as a clearly-labelled optional comparison, but it will not be the headline model.

## 6. Recommended ML approach (to be confirmed after cleaning)
- Features: family, normalized heat-treatment class, standard, E, Ro, mu, and (task-dependent) the other strength/hardness values. **Never include the target or a deterministic transform of it.**
- Tasks: (T1) Sy ← Su + context; (T2) Su ← Sy + context; (T3) Bhn ← Su + family; (T4) A5 ← Su, Sy, family; (T5) "cold start": Su ← context only (no strength input) to show honest limits.
- Models: Linear/Ridge, Decision Tree, Random Forest, Extra Trees, Gradient Boosting (XGBoost only if already installed).
- Validation: `GroupKFold` with groups built from material name + identical numeric signature (connected components), plus a leave-one-family-out stress test; report R², MAE, RMSE with fold spread. Report actual results, including weak ones.
