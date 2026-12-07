"""MMN Milestone 2a - reproducible cleaning. Reads data/original/Data.csv (never modified).
Writes data/processed/materials_clean.csv and reports/CLEANING_LOG.md.
Run:  python scripts/02_clean_dataset.py"""
import pathlib, re
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
raw = pd.read_csv(ROOT/"data/original/Data.csv", dtype=str, keep_default_na=False)
raw = raw.replace(r"^\s*$", np.nan, regex=True)
log = []
def L(s=""): log.append(s)

df = pd.DataFrame({"Record_ID": raw.ID})
df["Std"] = raw.Std.str.strip()
df["Material"] = raw.Material.str.strip()
df["Heat_treatment_raw"] = raw["Heat treatment"].str.strip()
df["Description"] = raw.Desc.str.strip()
df["Material_full"] = (df.Std + " " + df.Material + " " + df.Heat_treatment_raw.fillna("")).str.strip()

# ---- numeric parsing -------------------------------------------------------
for c in ["Su","Sy","A5","Bhn","E","G","mu","Ro","pH","HV"]:
    df[c] = pd.to_numeric(raw[c].str.replace(" max","",regex=False), errors="coerce")
    assert df[c].notna().sum() == raw[c].notna().sum(), f"parse loss in {c}"
L("## 1. Parsing")
L(f"- Input rows: {len(raw)}; output rows: {len(df)} (no rows dropped; all exclusions are flags).")

# Sy specification limits
df["Sy_is_spec_limit"] = raw.Sy.str.contains("max", na=False)
L(f"- Sy 'max' text rows converted to number and flagged `Sy_is_spec_limit=True`: {int(df.Sy_is_spec_limit.sum())} (excluded from Sy model training; shown as 'specification limit' in the explorer).")

# G corruption
G_orig = df.G.copy()
ratio = df.G / (df.E/(2*(1+df.mu)))
bad_G = (ratio-1).abs() > 0.15
df["G_original"] = G_orig
df["G_quality_flag"] = np.where(bad_G, "suspect_set_to_missing", "ok")
df.loc[bad_G, "G"] = np.nan
L(f"- Shear modulus G: {int(bad_G.sum())} rows with |G / (E/(2(1+mu))) - 1| > 15% set to missing (original kept in `G_original`; values {sorted(G_orig[bad_G].unique().tolist())}). Not recomputed.")
L(f"- Remaining G within 5% of E/(2(1+mu)): {int(((ratio-1).abs()<=0.05).sum())} rows; 5-15% deviation (kept): {int((((ratio-1).abs()>0.05)&~bad_G).sum())} rows (mostly Al/Mg alloys with rounded handbook values).")

# Physical-consistency flags
df["Sy_gt_Su_flag"] = df.Sy > df.Su
L(f"- Rows with Sy > Su flagged `Sy_gt_Su_flag`: {int(df.Sy_gt_Su_flag.sum())} (kept; 2 are 'max' spec limits, 2 are copper alloys C51100/C70400 as listed in source).")

# ---- family ---------------------------------------------------------------
def family(r):
    t = f"{r.Material} {r.Description}".lower()
    if r.Ro == 1750: return "Magnesium alloy"
    if "alumin" in t and r.Ro < 3000: return "Aluminium alloy"
    if any(k in t for k in ["cast iron","nodular","malleable","grey"]): return "Cast iron"
    if r.Ro >= 8400 and r.E <= 125000: return "Copper-base / other non-ferrous"
    if r.Ro >= 6800 and r.E >= 150000: return "Steel / ferrous"
    return "Unclassified"
df["Family"] = df.apply(family, axis=1)
L("\n## 2. Material family (rule-based from name, description, density, modulus; not in the source)")
for k,v in df.Family.value_counts().items(): L(f"- {k}: {v}")
assert (df.Family != "Unclassified").all()

# ---- heat-treatment class --------------------------------------------------
def ht(s):
    if pd.isna(s): return "unspecified"
    t = s.lower()
    rules = [("case|nitrid|face hardened","case_or_surface_hardened"),
             ("quench|improved|temper","quenched_tempered"),
             ("anneal","annealed"),("normali","normalized"),
             ("as-rolled|as rolled|as extruded|hot rolled","as_rolled_or_extruded"),
             ("cold|hard|drawn","cold_worked"),
             ("cast|die|sand","cast"),("wrought","wrought"),
             ("heat treated","heat_treated_unspecified")]
    for pat,lab in rules:
        if re.search(pat,t): return lab
    return "other"
df["HT_class"] = df.Heat_treatment_raw.map(ht)
L("\n## 3. Heat-treatment class (rule-based grouping of 44 free-text values; blanks = 'unspecified', never inferred)")
for k,v in df.HT_class.value_counts().items(): L(f"- {k}: {v}")
L("- Raw text preserved in `Heat_treatment_raw`.")

# ---- duplicates & validation groups ---------------------------------------
L("\n## 4. Duplicates and validation groups")
df["Exact_duplicate_flag"] = raw.drop(columns="ID").duplicated(keep="first").values
L(f"- Exact duplicate rows (all source columns except ID) beyond the first: {int(df.Exact_duplicate_flag.sum())} (kept in explorer).")
sig = ["Su","Sy","E","G_original","mu","Ro"]
df["Numeric_signature"] = df[sig].astype(str).agg("|".join, axis=1)
# union-find: link rows sharing a numeric signature OR the same Material text
parent = list(range(len(df)))
def find(x):
    while parent[x]!=x: parent[x]=parent[parent[x]]; x=parent[x]
    return x
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[rb]=ra
for key in ["Numeric_signature","Material"]:
    first={}
    for i,v in enumerate(df[key]):
        if v in first: union(first[v],i)
        else: first[v]=i
roots=[find(i) for i in range(len(df))]
df["Validation_group"]=pd.factorize(pd.Series(roots))[0]
sizes=df.Validation_group.value_counts()
L(f"- Validation groups = connected rows sharing an identical 6-value numeric signature or the same Material name: {sizes.size} groups (largest {int(sizes.max())} rows, {int((sizes==1).sum())} singletons).")
L("- Rows in one group are never split between training and test folds.")

# ---- unit plausibility checks ---------------------------------------------
L("\n## 5. Unit verification (consistency checks - NOT proof; no unit row exists in the source)")
steel = df[df.Family=="Steel / ferrous"]
chk=[]
chk.append(f"- E (steel median) = {steel.E.median():,.0f} -> equals ~206 GPa only if unit is MPa. **Consistent with MPa**.")
chk.append(f"- Ro: steel median {steel.Ro.median():,.0f}; Al median {df[df.Family=='Aluminium alloy'].Ro.median():,.0f}; Mg median {df[df.Family=='Magnesium alloy'].Ro.median():,.0f} -> match known 7,850 / 2,700 / 1,750 kg/m3. **Consistent with kg/m3**.")
r=(df.Su/df.Bhn).dropna()
chk.append(f"- Su/Bhn: median {r.median():.2f}, IQR {r.quantile(.25):.2f}-{r.quantile(.75):.2f} (n={len(r)}). Known rule for steel is Su(MPa) ~ 3.45 x HB -> **Su in MPa and Bhn in HB are mutually consistent**.")
hv=df[df.HV.notna()&(df.Family=="Steel / ferrous")]
hv_core=hv[hv.HT_class!="case_or_surface_hardened"]
r2=(hv_core.Su/hv_core.HV)
r2all=(df.Su/df.HV).dropna()
chk.append(f"- Su/HV, steel excluding case/surface-hardened rows: median {r2.median():.2f} (n={len(r2)}); typical conversion ~3.2-3.3 MPa per HV -> **broadly consistent with HV**. Over all {len(r2all)} HV rows the median is {r2all.median():.2f}: case-hardened steels (surface HV vs core Su) and cast irons do not follow the rule, so HV is NOT used as a model target and Su-HV conversion is not trusted.")
chk.append(f"- G vs E/(2(1+mu)): within 5% for {int(((ratio-1).abs()<=0.05).sum())} rows -> E and G share one unit.")
chk.append(f"- A5 range {df.A5.min()}-{df.A5.max()} -> plausible as percent elongation; not independently verifiable.")
chk.append("- Sy/Su magnitudes (steel Su 270-2220) are plausible as MPa. Still **unverified assumptions**: whether values are minimum-specified or typical, and the meaning of `pH` (excluded).")
for c in chk: L(c)

# ---- missing summary -------------------------------------------------------
L("\n## 6. Missing values after cleaning")
for c in ["Su","Sy","A5","Bhn","HV","E","G","mu","Ro","pH"]:
    L(f"- {c}: {int(df[c].isna().sum())} missing")
L("- `pH` kept as a column in the file but excluded from all models and the app (undocumented meaning).")

out = df[["Record_ID","Std","Material","Heat_treatment_raw","Material_full","Family","HT_class","Description",
          "Su","Sy","Sy_is_spec_limit","Sy_gt_Su_flag","A5","Bhn","HV","E","G","G_original","G_quality_flag","mu","Ro","pH",
          "Exact_duplicate_flag","Numeric_signature","Validation_group"]]
(ROOT/"data/processed").mkdir(exist_ok=True)
out.to_csv(ROOT/"data/processed/materials_clean.csv", index=False)
L(f"\n## 7. Output\n- `data/processed/materials_clean.csv`: {out.shape[0]} rows x {out.shape[1]} columns.")
(ROOT/"reports/CLEANING_LOG.md").write_text("# MMN Cleaning Log (auto-generated by scripts/02_clean_dataset.py)\n\n"+"\n".join(log)+"\n", encoding="utf-8")
print("\n".join(log))
