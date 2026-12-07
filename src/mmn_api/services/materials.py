import math
import pandas as pd
from mmn.labels import CRITERIA, DATA_DISCLOSURES, PROPERTY_ORDER
from .common import ApiError, num, props_of, get_alt

SORTABLE = ["name"] + PROPERTY_ORDER

def flags(row):
    f = []
    if row["sy_was_spec_limit"]: f.append("sy_is_specification_limit_treated_as_not_available")
    if row["sy_gt_su"]: f.append("sy_greater_than_su_in_source")
    if row["n_records"] > 1: f.append("identical_values_under_multiple_listings")
    return f

def summary(row):
    p = props_of(row)
    return dict(id=row["alt_id"], name=row["name"], family=row["family"], standards=list(row["standards"]), n_dataset_records=int(row["n_records"]),
                properties=p, available_properties=[k for k, v in p.items() if v is not None], data_flags=flags(row))

def list_materials(state, q, family, standard, has, page, page_size, sort_by, order):
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    A = state.alts; mask = pd.Series(True, index=A.index); applied = {}
    if q and q.strip():
        for tok in q.lower().split(): mask &= state.search_text.str.contains(tok, regex=False)
        applied["q"] = q.strip()
    if family:
        known = sorted(set(A["family"]))
        if family not in known: raise ApiError(422, f"Unknown family '{family}'. Available: {known}")
        mask &= A["family"] == family; applied["family"] = family
    if standard:
        stds = sorted({s for L in A["standards"] for s in L})
        if standard not in stds: raise ApiError(422, f"Unknown standard '{standard}'. Available: {stds}")
        mask &= A["standards"].apply(lambda L: standard in L); applied["standard"] = standard
    if has:
        bad = [h for h in has if h not in CRITERIA]
        if bad: raise ApiError(422, f"Unknown property {bad}. Valid: {PROPERTY_ORDER}")
        for h in has: mask &= A[h].notna()
        applied["has_properties"] = list(has)
    if sort_by not in SORTABLE: raise ApiError(422, f"sort_by must be one of {SORTABLE}")
    S = A[mask]
    S = S.sort_values(sort_by, ascending=(order == "asc"), na_position="last", kind="stable") if sort_by != "name" else S.sort_values("name", ascending=(order == "asc"), kind="stable")
    total = len(S); pages = max(1, math.ceil(total / page_size)); start = (page - 1) * page_size
    items = [summary(r) for _, r in S.iloc[start:start + page_size].iterrows()]
    return dict(items=items, page=page, page_size=page_size, total=total, total_pages=pages, filters_applied=applied,
                property_units={k: v["unit"] for k, v in CRITERIA.items()})

def material_detail(state, material_id):
    row = get_alt(state, material_id); props = props_of(row)
    recs = []
    for rid in row["record_ids"]:
        r = state.records.loc[rid]
        recs.append(dict(record_id=rid, standard=r["Std"], listing_name=r["Material_full"], heat_treatment_text=None if pd.isna(r["Heat_treatment_raw"]) else r["Heat_treatment_raw"],
                         heat_treatment_class=r["HT_class"], description=None if pd.isna(r["Description"]) else r["Description"],
                         sy_is_specification_limit=bool(r["Sy_is_spec_limit"]), sy_greater_than_su_in_source=bool(r["Sy_gt_Su_flag"]),
                         shear_modulus_mpa=num(r["G"]), shear_modulus_quality=r["G_quality_flag"]))
    missing = [k for k, v in props.items() if v is None]
    notes = ["Su and Sy: the dataset does not establish whether these are minimum-specified or typical values; confirm against the governing standard.",
             "Units are provisional (MPa, kg/m³, %, HB, HV) and not stated in the source."]
    if row["sy_was_spec_limit"]: notes.append("Yield strength is listed only as a maximum specification limit in the source and is treated as not available.")
    if row["sy_gt_su"]: notes.append("The source lists Sy greater than Su for this entry; shown as published.")
    if row["n_records"] > 1: notes.append(f"{row['n_records']} dataset listings share identical property values and are presented as one material; the other listings are in also_listed_as.")
    if any(r["shear_modulus_quality"] != "ok" for r in recs): notes.append("The source shear modulus G is inconsistent with E and Poisson's ratio and was set to missing (not recomputed).")
    if props["Bhn"] is None and props["HV"] is None: notes.append("No hardness value exists in the dataset for this material; none is estimated here.")
    if props["Bhn"] is not None and props["HV"] is not None: notes.append("Both HB and HV exist; the two scales are not converted.")
    notes.append("Specific strengths (Su_per_Ro, Sy_per_Ro) are derived by dividing dataset values; they are not separate measurements.")
    info = {k: dict(label=v["label"], unit=v["unit"], derived=v["derived"], available=props[k] is not None) for k, v in CRITERIA.items()}
    return dict(id=row["alt_id"], name=row["name"], also_listed_as=list(row["also_listed_as"]), standards=list(row["standards"]), family=row["family"],
                heat_treatment_classes=list(row["ht_classes"]), n_dataset_records=int(row["n_records"]), properties=props, property_info=info,
                missing_properties=missing, source_records=recs, data_quality_notes=notes, disclosures=list(DATA_DISCLOSURES))
