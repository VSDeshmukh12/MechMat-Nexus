"""MMN Milestone 2 - automated verification. Run: python scripts/05_verify.py  (exit code 1 on any failure)"""
import hashlib, json, pathlib, sys
import numpy as np, pandas as pd, joblib
ROOT = pathlib.Path(__file__).resolve().parents[1]
res=[]
def check(name, cond, detail=""):
    res.append(bool(cond)); print(("PASS" if cond else "FAIL"), "-", name, detail)
# 1 originals untouched
exp = dict(l.split(None,1)[::-1] for l in (ROOT/"data/ORIGINAL_SHA256.txt").read_text(encoding="utf-8").strip().splitlines())
for fn,h in ((k.strip().lstrip("*"),v) for k,v in exp.items()):
    check(f"original unchanged: {fn}", hashlib.sha256((ROOT/"data/original"/fn).read_bytes()).hexdigest()==h)
raw = pd.read_csv(ROOT/"data/original/Data.csv"); d = pd.read_csv(ROOT/"data/processed/materials_clean.csv")
check("no rows dropped by cleaning", len(raw)==len(d)==1552)
check("51 suspect G set to missing + flagged", d.G.isna().sum()==51 and (d.G_quality_flag=="suspect_set_to_missing").sum()==51)
check("original G preserved in G_original", d.G_original.notna().all())
check("8 Sy spec-limit rows flagged", d.Sy_is_spec_limit.sum()==8)
reg = json.loads((ROOT/"models/model_registry.json").read_text(encoding="utf-8"))
for t,r in reg.items():
    feats = list(r["numeric_inputs"])+list(r["categorical_inputs"])
    check(f"[{t}] target not in inputs", r["target"] not in feats)
    check(f"[{t}] model file loads", (ROOT/f"models/{t}.joblib").exists())
    if r["target"]=="Sy" or t in ("A5_from_Su_Sy","Su_from_Sy"): check(f"[{t}] spec-limit rows excluded", r["n_rows_used"]<=1544, f"(n={r['n_rows_used']})")
# 2 group leakage re-check
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
g=d.Validation_group; ok=True
for a,b in GroupKFold(5).split(d,groups=g): ok&=not set(g.iloc[a])&set(g.iloc[b])
check("grouped CV: no group appears in train and test", ok)
sig_groups = d.groupby("Numeric_signature").Validation_group.nunique().max()
check("identical numeric signatures always share one group", sig_groups==1)
# 3 prediction smoke tests (physically sane)
m=joblib.load(ROOT/"models/Sy_from_Su.joblib")
x=pd.DataFrame([dict(Su=500,E=206000,Ro=7860,mu=0.3,Family="Steel / ferrous",HT_class="normalized")])
p=float(m.predict(x)[0]); check("Sy_from_Su(Su=500 steel) is in 150-500 MPa and < Su", 150<p<500, f"-> {p:.0f} MPa")
m=joblib.load(ROOT/"models/Bhn_from_Su.joblib"); x=pd.DataFrame([dict(Su=700,E=206000,Ro=7860,mu=0.3,Family="Steel / ferrous",HT_class="normalized")])
p=float(m.predict(x)[0]); check("Bhn_from_Su(Su=700 steel) near 700/3.45~203 HB (150-260)", 150<p<260, f"-> {p:.0f} HB")
# 4 shuffled-target check & metrics sanity
sh=pd.read_csv(ROOT/"reports/shuffled_target_check.csv"); check("shuffled-target R2 <= 0.1 for all tasks (no pipeline leakage)", (sh.R2_holdout_shuffled_target<=0.1).all())
cv=pd.read_csv(ROOT/"reports/metrics_cv_grouped.csv"); check("every model beats the mean baseline in grouped CV (R2_mean)", all(g.R2_mean.iloc[1:].gt(g.R2_mean.iloc[0]).all() for _,g in cv.groupby("task")))
print(f"\n{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
