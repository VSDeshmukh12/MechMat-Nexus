"""Build the list of *alternatives* (unique materials) from the cleaned dataset.

Rule: records whose recommendation-relevant property vector (Su, Sy, A5, Bhn, HV, E, Ro; missing = missing) is identical are the
same alternative. Their different names/standards are kept as `also_listed_as`, so one material under several standards is NOT
presented as several independent alternatives. Records that differ in any property remain separate (near-equivalents are not guessed).
A Sy that is only a specification limit ("280 max") is treated as NOT AVAILABLE (it is not a value)."""
import hashlib, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_CLEAN_CSV = ROOT/"data/processed/materials_clean.csv"
BASE_PROPS = ["Su","Sy","A5","Bhn","HV","E","Ro"]
STD_PRIORITY = {s:i for i,s in enumerate(["ANSI","ISO","DIN","BS","NF","JIS","CSN","GOST"])}

def build_alternatives(df: pd.DataFrame) -> pd.DataFrame:
    """df must be the cleaned table (materials_clean.csv schema). Input is not modified."""
    need = {"Record_ID","Std","Material_full","Family","HT_class","Sy_is_spec_limit","Sy_gt_Su_flag",*BASE_PROPS}
    missing = need - set(df.columns)
    if missing: raise ValueError(f"cleaned dataset lacks columns: {sorted(missing)}")
    d = df.copy()
    d["Sy"] = d["Sy"].where(~d["Sy_is_spec_limit"].astype(bool))          # spec limit -> not available
    d["_std_rank"] = d["Std"].map(STD_PRIORITY).fillna(99)
    rows = []
    for _, g in d.groupby(BASE_PROPS, dropna=False, sort=False):
        g = g.sort_values(["_std_rank","Material_full"], kind="stable")
        names = list(dict.fromkeys(g["Material_full"]))
        first = g.iloc[0]
        key = "|".join("NA" if pd.isna(first[p]) else f"{first[p]:.6g}" for p in BASE_PROPS)
        rec = dict(alt_id=hashlib.sha1(key.encode()).hexdigest()[:10], name=names[0], also_listed_as=names[1:],
                   standards=sorted(set(g["Std"]), key=lambda s: STD_PRIORITY.get(s,99)),
                   family=" / ".join(sorted(set(g["Family"]))), ht_classes=sorted(set(g["HT_class"])),
                   n_records=int(len(g)), record_ids=list(g["Record_ID"]),
                   sy_was_spec_limit=bool(df.loc[g.index,"Sy_is_spec_limit"].astype(bool).any()),
                   sy_gt_su=bool(df.loc[g.index,"Sy_gt_Su_flag"].astype(bool).any()))
        for p in BASE_PROPS: rec[p] = first[p]
        rows.append(rec)
    A = pd.DataFrame(rows)
    A["Su_per_Ro"] = A["Su"]/A["Ro"]*1000.0      # MPa / (kg/m3) * 1000 = kN*m/kg   (derived by arithmetic from dataset values)
    A["Sy_per_Ro"] = A["Sy"]/A["Ro"]*1000.0
    # unique, readable display names
    dup = A["name"].duplicated(keep=False)
    def tag(r):
        bits = [f"{p}={r[p]:g}" for p in ("Su","Sy") if pd.notna(r[p])]
        return f"{r['name']} [{', '.join(bits)}]" if bits else r["name"]
    A.loc[dup,"name"] = A[dup].apply(tag, axis=1)
    dup = A["name"].duplicated(keep=False)
    A.loc[dup,"name"] = A.loc[dup,"name"] + " #" + A.loc[dup,"alt_id"]
    assert A["name"].is_unique and A["alt_id"].is_unique
    assert A["n_records"].sum() == len(df)
    return A.sort_values("name", kind="stable").reset_index(drop=True)

def load_alternatives(path=None) -> pd.DataFrame:
    return build_alternatives(pd.read_csv(path or DEFAULT_CLEAN_CSV))
