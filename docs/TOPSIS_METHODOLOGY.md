# MMN — TOPSIS Recommendation Methodology (Milestone 3)

Code: `src/mmn/` (`data.py`, `topsis.py`, `recommend.py`, `sensitivity.py`, `labels.py`). Tests: `tests/test_recommend.py`.
The engine uses **only dataset values**. No machine-learning prediction is mixed into scoring (see §8).

## 1. What is an "alternative"?
The cleaned table has 1,552 records, but one material often appears under several standards (ANSI/DIN/GOST...) or tempers with the same numbers.
**Rule:** records whose property vector *(Su, Sy, A5, Bhn, HV, E, Ro; missing counts as missing)* is identical form **one alternative** (1,299 alternatives from 1,552 records).
The first name (priority ANSI, ISO, DIN, BS, NF, JIS, CSN, GOST) is shown; the others are listed as `also_listed_as`. Consequences:
- The same data point is never ranked several times, and duplicates cannot distort normalisation.
- Merged listings can be genuinely different tempers or standards whose dataset values happen to coincide (e.g. 7178-T6 and 7178-T651). The engine can only say "identical in this dataset", not "the same material".
- Records that differ in even one property stay separate, even if they are probably equivalent alloys. Near-equivalents are not guessed.
- Rows with the same name but different values (e.g. several "Grey cast iron" grades) stay separate and get a distinguishing tag such as `[Su=150, Sy=150]`.

## 2. Criteria, direction and units
| Code | Meaning | Unit | Type |
|---|---|---|---|
| Su | Ultimate tensile strength | MPa | **Benefit** (higher better) |
| Sy | Yield strength | MPa | **Benefit** |
| Ro | Density | kg/m³ | **Cost** (lower better) |
| E | Young's modulus | MPa | **Benefit** |
| A5 | Elongation | % | **Benefit** |
| Bhn | Brinell hardness | HB | **Benefit** |
| HV | Vickers hardness | HV | **Benefit** (never converted to/from HB) |
| Su_per_Ro, Sy_per_Ro | Specific strength = strength / density (derived by arithmetic) | kN·m/kg | **Benefit** |

The user may override a direction per criterion (e.g. treat E as *cost* for a flexible part); the result then flags `direction_overridden`.
Not offered because the data do not exist: cost, availability, sustainability, fatigue, thermal and corrosion properties. `pH` is excluded (undocumented meaning).

## 2a. Data caveat that applies to every result
The dataset does **not** establish whether Su and Sy are *minimum-specified* or *typical* values. Every result carries this disclosure. Confirm the governing standard or supplier certificate before design use. Units are provisional (MPa, kg/m³, %, HB, HV).

## 3. Mandatory constraints vs ranking preferences
- **Mandatory constraints** (`min` and/or `max` per property; limits are inclusive) are a **hard filter applied before any ranking**. A failing alternative never reaches TOPSIS and has no influence on the scores of the others.
- **Ranking criteria** (any set, each with a relative weight) are what TOPSIS scores. A property can be a constraint, a criterion, or both.
- Optional family filter (Steel / ferrous, Aluminium alloy, Cast iron, Copper-base / other non-ferrous, Magnesium alloy — the family is a project-derived label).
- Output funnel: records → unique alternatives → family filter → fail constraints → excluded only because a property is missing → passed → not ranked for missing criterion → ranked.

## 4. Missing data (never imputed)
1. **Constraint on a property the alternative lacks:** the requirement cannot be verified, so the alternative is **excluded**, with the reason "not available in the dataset" (counted separately from real failures).
2. **Ranking criterion the alternative lacks:** the alternative is **not ranked** (complete-case TOPSIS) and listed under `not_rankable` with the missing criteria. Nothing is replaced by 0, a mean, or a model estimate.
3. **Sy given only as a specification limit ("280 max")** is treated as *not available*; it is a limit, not a value.
4. Selecting a sparse criterion shrinks the ranked set: hardness (Bhn) exists for only 463 of 1,552 records and HV for 165; the funnel shows this explicitly.

## 5. TOPSIS steps (implemented in `topsis.py`)
For the *n* candidates that passed the constraints and have all *m* selected criteria:
1. **Vector normalisation:** r_ij = x_ij / sqrt(Σ_i x_ij²). (Computed over the candidate set, so scores are relative to this set and change if constraints change.)
2. **Weights:** user weights are relative (any positive scale) and normalised to Σw = 1; negative, NaN, or all-zero weights are rejected. A zero weight has no effect.
3. **Weighted matrix:** v_ij = w_j · r_ij.
4. **Ideal best / worst** per criterion: best = max for benefit, min for cost; worst is the opposite.
5. **Distances:** S⁺_i = √Σ_j (v_ij − v⁺_j)², S⁻_i = √Σ_j (v_ij − v⁻_j)².
6. **Closeness:** C_i = S⁻_i / (S⁺_i + S⁻_i), in [0,1]; 1 = coincides with the ideal, 0 = coincides with the worst *among these candidates*.
7. **Ranking:** descending C. Equal scores (tolerance 1e-9) share a rank (1,1,3…); the display order is then deterministic (by name).
- **Undefined scores:** with a single candidate, or when all candidates are identical on the weighted criteria, C is undefined. The engine returns **n/a (never 0)**, rank 1 for all, plus a message.
- TOPSIS scores are **relative, not absolute quality**: 0.9 means "close to the best of this shortlist", not "90% suitable".

## 6. Explanations
Each recommendation includes: rank and score; every satisfied constraint with actual value, requirement and margin; for every ranking criterion the value, weight, the best/worst value in the candidate set and a position (0 = worst candidate, 1 = best candidate); a plain-language sentence naming strengths (position ≥ 0.75) and trade-offs (position ≤ 0.25); and data notes (merged listings, Sy specification limit, Sy > Su as published).

## 7. Sensitivity analysis (weights only)
- **One-at-a-time sweep:** each weighted criterion's weight is moved 0 → 1 in 0.1 steps while the others keep their relative proportions; the ranks of the top-5 alternatives and the leader at each step are reported (`one_at_a_time`).
- **Random perturbation:** 1,000 weight vectors from a Dirichlet distribution centred on the user's weights (concentration 20, seed 42, reproducible); reports for the top-5 the share of runs at rank 1 / top 3 and the 5th–95th percentile rank.
- Labelled **experimental weight sensitivity — not a confidence interval**. It does not capture uncertainty in the property values, the minimum-vs-typical ambiguity, or equivalent materials that were not merged.
- Not available (stated in the output) with one candidate or one weighted criterion.

## 8. Predictions are kept out of the ranking
Property-prediction models (Milestone 2) are **not** used by the recommender. Estimates would mix model output with handbook data and the leave-one-family-out validation shows weak transfer for A5, Bhn and context-only models. Any context-only estimate shown elsewhere in the application must carry the label **"Typical Property Estimate"** (constant `TYPICAL_ESTIMATE_LABEL` in `labels.py`).

## 9. Known limitations
- Dataset-only screening; no cost, availability, manufacturability, fatigue, corrosion or temperature data.
- Su/Sy type (minimum vs typical) unknown; units provisional; family and heat-treatment class are derived labels.
- Vector normalisation is sensitive to extreme values in the candidate set (e.g. a very hard outlier); the sensitivity output and the position values help to see this.
- Weights are the user's judgement; TOPSIS does not validate them (AHP or pairwise weighting could be added later).
- Several handbook entries for one real-world material under different standards may still appear as separate alternatives if their values differ slightly.
