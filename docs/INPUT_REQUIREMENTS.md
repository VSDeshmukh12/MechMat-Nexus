# MMN — Input Requirements per Prediction Target

All models are trained on the cleaned handbook table. **They map known material properties and material context to an unknown property; they do not use chemical composition or process parameters (not in the dataset).** Units are provisional (see CLEANING_LOG §5).

Context inputs used by every model: `E`, `Ro`, `mu` (numeric) and `Family`, `HT_class` (categories). `Std`, `G` (partly corrupt, derived from E and mu), `HV`, `pH` and `Use` are never model inputs.

Allowed `Family`: Steel / ferrous, Aluminium alloy, Cast iron, Copper-base / other non-ferrous, Magnesium alloy. Allowed `HT_class`: unspecified, wrought, quenched_tempered, normalized, annealed, cast, heat_treated_unspecified, case_or_surface_hardened, as_rolled_or_extruded, cold_worked, other.

## Sy_from_Su
- **Predicts:** Sy (MPa) — property-to-property
- **Final model:** Gradient Boosting (selected by grouped-CV RMSE; trained on 1544 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `Su` (MPa): 69 – 2,220
  - `E` (MPa): 7.3e+04 – 2.19e+05
  - `Ro` (kg/m3): 1,750 – 8,930
  - `mu` (-): 0.2 – 0.35
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. `Su` is strongly correlated with the target (|Spearman|>0.85), so this is a *property-to-property relationship*, not independent prediction.
- **Target range seen in training:** 28 – 2,048 MPa

## Su_from_Sy
- **Predicts:** Su (MPa) — property-to-property
- **Final model:** Gradient Boosting (selected by grouped-CV RMSE; trained on 1544 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `Sy` (MPa): 28 – 2,048
  - `E` (MPa): 7.3e+04 – 2.19e+05
  - `Ro` (kg/m3): 1,750 – 8,930
  - `mu` (-): 0.2 – 0.35
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. `Sy` is strongly correlated with the target (|Spearman|>0.85), so this is a *property-to-property relationship*, not independent prediction.
- **Target range seen in training:** 69 – 2,220 MPa

## A5_from_Su_Sy
- **Predicts:** A5 (%) — property-to-property
- **Final model:** Extra Trees (selected by grouped-CV RMSE; trained on 1338 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `Su` (MPa): 69 – 2,220
  - `Sy` (MPa): 28 – 2,048
  - `E` (MPa): 7.3e+04 – 2.19e+05
  - `Ro` (kg/m3): 1,750 – 8,930
  - `mu` (-): 0.2 – 0.35
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. No input is strongly correlated (|Spearman|>0.85) with the target.
- **Target range seen in training:** 0.5 – 70 %

## Bhn_from_Su
- **Predicts:** Bhn (HB) — property-to-property
- **Final model:** Extra Trees (selected by grouped-CV RMSE; trained on 463 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `Su` (MPa): 69 – 2,220
  - `E` (MPa): 7.3e+04 – 2.16e+05
  - `Ro` (kg/m3): 2,700 – 8,030
  - `mu` (-): 0.2 – 0.33
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. `Su` is strongly correlated with the target (|Spearman|>0.85), so this is a *property-to-property relationship*, not independent prediction.
- **Target range seen in training:** 19 – 627 HB

## Su_context_only
- **Predicts:** Su (MPa) — context-only (no strength input)
- **Final model:** Gradient Boosting (selected by grouped-CV RMSE; trained on 1544 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `E` (MPa): 7.3e+04 – 2.19e+05
  - `Ro` (kg/m3): 1,750 – 8,930
  - `mu` (-): 0.2 – 0.35
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. No input is strongly correlated (|Spearman|>0.85) with the target.
- **Target range seen in training:** 69 – 2,220 MPa

## Sy_context_only
- **Predicts:** Sy (MPa) — context-only (no strength input)
- **Final model:** Gradient Boosting (selected by grouped-CV RMSE; trained on 1544 rows)
- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**
  - `E` (MPa): 7.3e+04 – 2.19e+05
  - `Ro` (kg/m3): 1,750 – 8,930
  - `mu` (-): 0.2 – 0.35
- **Required categorical inputs:** `Family`, `HT_class`
- **Leakage note:** target never used as an input. No input is strongly correlated (|Spearman|>0.85) with the target.
- **Target range seen in training:** 28 – 2,048 MPa
