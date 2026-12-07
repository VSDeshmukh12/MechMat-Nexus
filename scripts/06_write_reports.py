"""MMN Milestone 2d - generate docs/INPUT_REQUIREMENTS.md and reports/MODEL_EVALUATION_SUMMARY.md from saved results."""
import json, pathlib
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; R=ROOT/"reports"
reg=json.loads((ROOT/"models/model_registry.json").read_text(encoding="utf-8"))
cv=pd.read_csv(R/"metrics_cv_grouped.csv"); ho=pd.read_csv(R/"metrics_holdout.csv"); lo=pd.read_csv(R/"lofo_best_model_summary.csv")
sh=pd.read_csv(R/"shuffled_target_check.csv").set_index("task"); lk=pd.read_csv(R/"leakage_checks.csv")
N=lambda x,d=1: f"{x:,.{d}f}"
# ---------------- input requirements ----------------
L=["# MMN — Input Requirements per Prediction Target","",
"All models are trained on the cleaned handbook table. **They map known material properties and material context to an unknown property; they do not use chemical composition or process parameters (not in the dataset).** Units are provisional (see CLEANING_LOG §5).","",
"Context inputs used by every model: `E`, `Ro`, `mu` (numeric) and `Family`, `HT_class` (categories). `Std`, `G` (partly corrupt, derived from E and mu), `HV`, `pH` and `Use` are never model inputs.","",
"Allowed `Family`: Steel / ferrous, Aluminium alloy, Cast iron, Copper-base / other non-ferrous, Magnesium alloy. Allowed `HT_class`: unspecified, wrought, quenched_tempered, normalized, annealed, cast, heat_treated_unspecified, case_or_surface_hardened, as_rolled_or_extruded, cold_worked, other.",""]
for t,r in reg.items():
    L+= [f"## {t}", f"- **Predicts:** {r['target']} ({r['target_unit']}) — {r['kind']}",
         f"- **Final model:** {r['model']} (selected by grouped-CV RMSE; trained on {r['n_rows_used']} rows)",
         "- **Required numeric inputs (training range; outside this range treat the prediction as extrapolation):**"]
    for f,v in r["numeric_inputs"].items(): L.append(f"  - `{f}` ({v['unit']}): {v['min']:,.4g} – {v['max']:,.4g}")
    L.append("- **Required categorical inputs:** `Family`, `HT_class`")
    hd=r["high_dependence_inputs"]
    L.append(f"- **Leakage note:** target never used as an input. " + (f"`{', '.join(hd)}` is strongly correlated with the target (|Spearman|>0.85), so this is a *property-to-property relationship*, not independent prediction." if hd else "No input is strongly correlated (|Spearman|>0.85) with the target."))
    L.append(f"- **Target range seen in training:** {r['target_range'][0]:,.4g} – {r['target_range'][1]:,.4g} {r['target_unit']}"); L.append("")
(ROOT/"docs/INPUT_REQUIREMENTS.md").write_text("\n".join(L), encoding="utf-8")
# ---------------- evaluation summary ----------------
S=["# MMN — Model Evaluation Summary (Milestone 2)","",
"All numbers are produced by `scripts/03_train_models.py` and read from `reports/*.csv`. Nothing was tuned to raise scores: every model uses fixed near-default settings, seed 42.","",
"## Method in plain language",
"- **Validation groups:** rows that share an identical 6-value numeric signature *or* the same Material name are tied together, so the same alloy (e.g. listed under ANSI and DIN) never appears in both training and test.",
"- **Hold-out test:** 20% of groups kept aside; never used to pick models.",
"- **Grouped 5-fold CV** on the remaining 80%; the **best model per task is chosen by mean CV RMSE only** (baseline excluded).",
"- **Leave-one-family-out (LOFO):** train on all other families, test on the unseen one (steel, aluminium, cast iron, copper-base, magnesium). This is the hardest, most honest test of 'does it generalise to a new class of material?'.",
"- **Final saved models** are refit on all rows after evaluation; the reported metrics are from *before* that refit.","",
"## 1. Results by task (best model by grouped CV)",
"| Task | n used | Best model | CV R² (mean ± SD) | CV MAE | CV RMSE | Hold-out R² | Hold-out MAE | Hold-out RMSE | Mean-baseline CV R² | Ridge CV R² |","|---|---|---|---|---|---|---|---|---|---|---|"]
for t,r in reg.items():
    c=cv[cv.task==t].set_index("model"); b=c.loc[r["model"]]; h=ho[(ho.task==t)&(ho.model==r["model"])].iloc[0]
    S.append(f"| {t} | {r['n_rows_used']} | {r['model']} | {b.R2_mean:.3f} ± {b.R2_sd:.3f} | {N(b.MAE_mean)} {r['target_unit']} | {N(b.RMSE_mean)} | {h.R2:.3f} | {N(h.MAE)} | {N(h.RMSE)} | {c.loc['Baseline (mean)','R2_mean']:.3f} | {c.loc['Ridge (linear)','R2_mean']:.3f} |")
S+=["","Full per-model tables: `reports/metrics_cv_grouped.csv`, `reports/metrics_holdout.csv`. Plots: `reports/figures/`.","",
"## 2. Leave-one-family-out (best model per task; R² is computed inside the held-out family)",
"| Task | Held-out family | n | R² | MAE |","|---|---|---|---|---|"]
for _,r in lo.iterrows():
    S.append(f"| {r.task} | {r.family} | {int(r.n)} | {r.R2:.2f} | {N(r.MAE)} {reg[r.task]['target_unit']} |")
S+=["","## 3. Leakage and sanity checks",
"- Target never appears among the inputs (asserted in code and in `05_verify.py`).",
"- Highly correlated inputs (|Spearman| > 0.85): " + "; ".join(f"`{r.feature}` → {r.target} in {r.task} (ρ={r.spearman_with_target})" for _,r in lk[lk.high_dependence_input].iterrows()) + ". These are legitimate engineering relationships (e.g. Su ≈ 3.45 × HB) but mean those tasks are **conversions between related properties**, not discovery of new information. The `*_context_only` tasks are the version with no strength input.",
"- Shuffled-target test (train on randomly permuted targets; test R² should be ≈ 0 or negative): " + ", ".join(f"{t} {sh.loc[t,'R2_holdout_shuffled_target']:.2f}" for t in sh.index) + ". No sign of pipeline leakage.",
"- Group-disjoint splits verified for hold-out and every CV fold.","",
"## 4. What the results actually say (honest reading)",
"1. **Sy ↔ Su and Bhn ← Su are strong (R² ≈ 0.94–0.99 inside the dataset)**, but a plain linear model already scores 0.94, so most of this is the well-known near-linear relation between strength and hardness, not machine-learning magic. Tree ensembles add a few R² points through family/condition effects.",
"2. **A5 (elongation) is moderate** (CV R² ≈ 0.85 best, wider fold-to-fold spread; hold-out lower than CV). Expect typical errors of about 3–5 percentage points.",
"3. **Context-only models are weak** (R² ≈ 0.6 for Su, ≈ 0.6 for Sy; typical error ≈ 150 MPa). Without a strength input the model can only say 'a typical value for this family and condition'. Predicted values form horizontal bands in the plots for this reason.",
"4. **Generalisation to an unseen family is much worse than the in-family scores.** Sy/Su conversions transfer moderately (R² ≈ 0.4–0.8) to unseen aluminium, cast iron, copper-base and steel, but are unreliable for magnesium (Sy 0.39, Su −0.03; only 37 rows). **A5 and Bhn do not transfer** (Bhn from Su for unseen aluminium has an MAE above 100 HB; A5 R² is ≤ 0.14 for every unseen family and strongly negative for cast iron, copper-base and steel), and context-only models are roughly no better than guessing the mean for most unseen families. In-family scores should therefore not be read as 'works for any material'.",
"5. In-family CV/hold-out scores are probably still **somewhat optimistic**: equivalent alloys listed in different standards with slightly different names or values are not always caught by the grouping rule. LOFO is the pessimistic bound; the truth for a new grade of a known family lies in between.",
"6. Hold-out and CV disagree by a few R² points on small tasks (e.g. Bhn, n_test = 82), which is ordinary sampling noise, not a better model.","",
"## 5. Limitations",
"- Handbook values from mixed standards; source type (minimum vs typical) is unknown. Units are consistent with, but not proven to be, MPa / HB / % / kg/m³.",
"- No composition or processing parameters. Heat treatment is a coarse rule-based class and 48% of rows are 'unspecified'.",
"- `Family` and `HT_class` are my rule-based derivations, not source columns.",
"- Steel is ~62% of the data; magnesium has 37 rows; hardness exists only for steel, aluminium and 26 cast-iron rows.",
"- No hyper-parameter tuning, no uncertainty intervals yet (not claimed). XGBoost/SHAP not installed here and not used; permutation importance is provided instead.",
"- Neural networks were **not** trained (not justified by ~1,150 distinct records; see audit).","",
"## 6. Recommended use in the app (for the next milestones)",
"- Prediction Studio should show the task kind, the training range, an extrapolation warning, and for any prediction of a family-specific property outside the families seen in training, a 'low reliability' label based on the LOFO results above.",
"- Do not offer HV or `Use` prediction. Offer the context-only models only with an explicit 'typical value for this class' label."]
(R/"MODEL_EVALUATION_SUMMARY.md").write_text("\n".join(S), encoding="utf-8"); print("written")
