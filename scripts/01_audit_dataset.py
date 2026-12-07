"""MMN Milestone 1 - dataset audit (read-only). Writes reports/audit_summary.json only.
Run:  python scripts/01_audit_dataset.py
Never modifies data/original/."""
import json, hashlib, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT/"data/original/Data.csv"
raw = pd.read_csv(RAW, dtype=str, keep_default_na=False).replace(r"^\s*$", np.nan, regex=True)
NUM = ["Su","Sy","A5","Bhn","E","G","mu","Ro","pH","HV"]
n = raw.copy()
for c in NUM: n[c] = pd.to_numeric(raw[c].str.replace(" max","",regex=False), errors="coerce")
n["Sy_is_max_limit"] = raw.Sy.str.contains("max", na=False)

def family(r):
    t = f"{r.Material} {r.Desc}".lower()
    if r.Ro == 1750: return "Magnesium alloy"
    if "alumin" in t and r.Ro < 3000: return "Aluminium alloy"
    if any(k in t for k in ["cast iron","nodular","malleable","grey"]): return "Cast iron"
    if r.Ro >= 8400 and r.E <= 125000: return "Copper-base / other non-ferrous"
    if r.Ro >= 6800 and r.E >= 150000: return "Steel / ferrous"
    return "Unclassified"
n["Family_rough"] = n.apply(family, axis=1)

sig = ["Su","Sy","E","G","mu","Ro"]
G_calc = n.E/(2*(1+n.mu)); n["G_ratio"] = n.G/G_calc
out = {
 "sha256_Data_csv": hashlib.sha256(RAW.read_bytes()).hexdigest(),
 "rows": len(raw), "cols": raw.shape[1],
 "missing_pct": (raw.isna().mean()*100).round(1).to_dict(),
 "unique_Material_names": int(raw.Material.nunique()),
 "exact_duplicate_rows_excl_ID": int(raw.drop(columns="ID").duplicated().sum()),
 "duplicate_Std_Material_HT_keys": int(raw.duplicated(["Std","Material","Heat treatment"]).sum()),
 "rows_with_identical_6_numeric_signature_to_earlier_row": int(n.duplicated(sig).sum()),
 "distinct_6_numeric_signatures": int(n[sig].drop_duplicates().shape[0]),
 "distinct_E_G_mu_Ro_combos": int(n[["E","G","mu","Ro"]].drop_duplicates().shape[0]),
 "Sy_max_limit_rows": int(n.Sy_is_max_limit.sum()),
 "Sy_gt_Su_rows": int((n.Sy>n.Su).sum()),
 "G_inconsistent_gt15pct": int((abs(n.G_ratio-1)>.15).sum()),
 "G_inconsistent_values": n.loc[abs(n.G_ratio-1)>.15,"G"].value_counts().to_dict(),
 "G_within_5pct": int((abs(n.G_ratio-1)<=.05).sum()),
 "family_counts_rough": n.Family_rough.value_counts().to_dict(),
 "target_nonnull": {c:int(n[c].notna().sum()) for c in ["Su","Sy","A5","Bhn","HV","pH"]},
 "Bhn_or_HV_any": int((n.Bhn.notna()|n.HV.notna()).sum()),
 "Bhn_and_HV_both": int((n.Bhn.notna()&n.HV.notna()).sum()),
}
(ROOT/"reports").mkdir(exist_ok=True)
(ROOT/"reports/audit_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps(out, indent=2))
