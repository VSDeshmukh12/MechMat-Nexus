"""MMN Milestone 2b - model training and validation.
Reads data/processed/materials_clean.csv. Writes models/, reports/*.csv, reports/predictions/*.csv.
Run:  python scripts/03_train_models.py        (about 1-3 minutes)
No hyper-parameter tuning is done: every model uses the same fixed, near-default settings, so the comparison is fair."""
import json, pathlib, warnings, time
import numpy as np, pandas as pd, joblib, sklearn
from scipy.stats import spearmanr
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor, GradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score, mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor
warnings.filterwarnings("ignore")
SEED = 42
ROOT = pathlib.Path(__file__).resolve().parents[1]
df = pd.read_csv(ROOT/"data/processed/materials_clean.csv")
CTX_NUM, CTX_CAT = ["E","Ro","mu"], ["Family","HT_class"]
UNITS = {"Su":"MPa","Sy":"MPa","A5":"%","Bhn":"HB","E":"MPa","Ro":"kg/m3","mu":"-"}
NOLIM = ~df.Sy_is_spec_limit
TASKS = {
 "Sy_from_Su":  dict(target="Sy",  num=["Su"]+CTX_NUM, mask=NOLIM, kind="property-to-property"),
 "Su_from_Sy":  dict(target="Su",  num=["Sy"]+CTX_NUM, mask=NOLIM, kind="property-to-property"),
 "A5_from_Su_Sy": dict(target="A5", num=["Su","Sy"]+CTX_NUM, mask=NOLIM & df.A5.notna(), kind="property-to-property"),
 "Bhn_from_Su": dict(target="Bhn", num=["Su"]+CTX_NUM, mask=df.Bhn.notna(), kind="property-to-property"),
 "Su_context_only": dict(target="Su", num=CTX_NUM, mask=NOLIM, kind="context-only (no strength input)"),
 "Sy_context_only": dict(target="Sy", num=CTX_NUM, mask=NOLIM, kind="context-only (no strength input)"),
}
def make_models():
    return {
     "Baseline (mean)": DummyRegressor(),
     "Ridge (linear)": Ridge(alpha=1.0),
     "Decision Tree": DecisionTreeRegressor(random_state=SEED),
     "Random Forest": RandomForestRegressor(n_estimators=300, random_state=SEED, n_jobs=-1),
     "Extra Trees": ExtraTreesRegressor(n_estimators=300, random_state=SEED, n_jobs=-1),
     "Gradient Boosting": GradientBoostingRegressor(random_state=SEED),
    }
def pipe(model, num):
    pre = ColumnTransformer([("num", StandardScaler(), num),
                             ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CTX_CAT)])
    return Pipeline([("pre", pre), ("model", model)])
def metrics(y, p):
    return dict(R2=r2_score(y,p), MAE=mean_absolute_error(y,p), RMSE=root_mean_squared_error(y,p))

cv_rows, ho_rows, lofo_rows, leak_rows, shuf_rows, imp_rows, registry = [],[],[],[],[],[],{}
t0=time.time()
for tname, T in TASKS.items():
    d = df[T["mask"]].reset_index(drop=True)
    tgt, num = T["target"], T["num"]
    feats = num+CTX_CAT
    # ---------------- leakage checks ----------------
    assert tgt not in feats, "target used as feature"
    for f in num:
        rho = spearmanr(d[f], d[tgt]).statistic
        same = bool((d[f]==d[tgt]).all())
        leak_rows.append(dict(task=tname, target=tgt, feature=f, spearman_with_target=round(rho,3),
                              identical_to_target=same, high_dependence_input=abs(rho)>0.85))
        assert not same
    X, y, g = d[feats], d[tgt], d.Validation_group
    # ---------------- hold-out split (group-aware) ----------------
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(X,y,g))
    assert not set(g.iloc[tr]) & set(g.iloc[te]), "group leakage in hold-out"
    Xtr,ytr,gtr,Xte,yte = X.iloc[tr],y.iloc[tr],g.iloc[tr],X.iloc[te],y.iloc[te]
    folds = list(GroupKFold(n_splits=5).split(Xtr,ytr,gtr))
    for a,b in folds: assert not set(gtr.iloc[a]) & set(gtr.iloc[b])
    cv_summary = {}
    for mname in make_models():
        fold_m=[]; oof=np.zeros(len(Xtr))
        for a,b in folds:
            m = pipe(make_models()[mname], num).fit(Xtr.iloc[a], ytr.iloc[a])
            p = m.predict(Xtr.iloc[b]); oof[b]=p; fold_m.append(metrics(ytr.iloc[b],p))
        fm = pd.DataFrame(fold_m)
        cv_rows.append(dict(task=tname, model=mname, n_train=len(tr), **{f"{k}_mean":fm[k].mean() for k in fm}, **{f"{k}_sd":fm[k].std() for k in fm}))
        cv_summary[mname]=fm.RMSE.mean()
        m = pipe(make_models()[mname], num).fit(Xtr,ytr); p=m.predict(Xte)
        ho_rows.append(dict(task=tname, model=mname, n_test=len(te), **metrics(yte,p)))
    best = min((k for k in cv_summary if k!="Baseline (mean)"), key=cv_summary.get)   # chosen by grouped-CV only
    # best-model predictions for plots
    mb = pipe(make_models()[best], num).fit(Xtr,ytr); pte = mb.predict(Xte)
    out = d.loc[te,["Material_full","Family","Validation_group"]].copy(); out["actual"]=yte.values; out["predicted"]=pte; out["residual"]=out.actual-out.predicted
    out.to_csv(ROOT/f"reports/predictions/{tname}_holdout_{best.replace(' ','_')}.csv", index=False)
    # permutation importance on the hold-out test set (original input columns)
    pi = permutation_importance(mb, Xte, yte, n_repeats=20, random_state=SEED, scoring="neg_root_mean_squared_error")
    for f,mn,sd in zip(feats,pi.importances_mean,pi.importances_std):
        imp_rows.append(dict(task=tname, model=best, feature=f, rmse_increase_mean=mn, rmse_increase_sd=sd))
    # shuffled-target sanity check (should give R2 <= ~0 if the pipeline does not leak)
    rng=np.random.default_rng(SEED); ys=ytr.sample(frac=1,random_state=SEED).values
    ms=pipe(make_models()[best], num).fit(Xtr,ys)
    shuf_rows.append(dict(task=tname, model=best, R2_holdout_shuffled_target=r2_score(yte,ms.predict(Xte))))
    # ---------------- leave-one-family-out (all rows) ----------------
    for fam in sorted(d.Family.unique()):
        te_f = d.Family==fam
        if te_f.sum()<10 or (~te_f).sum()<50: continue
        for mname in make_models():
            m = pipe(make_models()[mname], num).fit(X[~te_f], y[~te_f]); p=m.predict(X[te_f])
            lofo_rows.append(dict(task=tname, held_out_family=fam, model=mname, n_test=int(te_f.sum()), **metrics(y[te_f],p)))
    # ---------------- final model: refit on ALL rows, save ----------------
    final = pipe(make_models()[best], num).fit(X,y)
    joblib.dump(final, ROOT/f"models/{tname}.joblib")
    registry[tname] = dict(target=tgt, target_unit=UNITS[tgt], kind=T["kind"], model=best, n_rows_used=int(len(d)),
        numeric_inputs={f:dict(unit=UNITS[f], min=float(d[f].min()), max=float(d[f].max())) for f in num},
        categorical_inputs={c:sorted(d[c].unique().tolist()) for c in CTX_CAT},
        target_range=[float(y.min()), float(y.max())], sklearn_version=sklearn.__version__, seed=SEED,
        high_dependence_inputs=[r["feature"] for r in leak_rows if r["task"]==tname and r["high_dependence_input"]],
        note="Metrics were measured BEFORE the final refit on all rows; see reports/metrics_*.csv.")
    print(f"{tname}: n={len(d)} best(by grouped CV RMSE)={best}  [{time.time()-t0:.0f}s]", flush=True)

R = ROOT/"reports"
pd.DataFrame(cv_rows).to_csv(R/"metrics_cv_grouped.csv", index=False)
pd.DataFrame(ho_rows).to_csv(R/"metrics_holdout.csv", index=False)
pd.DataFrame(lofo_rows).to_csv(R/"metrics_leave_one_family_out.csv", index=False)
pd.DataFrame(leak_rows).to_csv(R/"leakage_checks.csv", index=False)
pd.DataFrame(shuf_rows).to_csv(R/"shuffled_target_check.csv", index=False)
pd.DataFrame(imp_rows).to_csv(R/"permutation_importance.csv", index=False)
for k,v in registry.items():
    v["holdout_best"]=next(r for r in ho_rows if r["task"]==k and r["model"]==v["model"])
(ROOT/"models/model_registry.json").write_text(json.dumps(registry, indent=2, default=float), encoding="utf-8")
print("done")
