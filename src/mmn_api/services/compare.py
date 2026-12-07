from mmn.labels import CRITERIA, DATA_DISCLOSURES, PROPERTY_ORDER
from .common import ApiError, num, props_of, get_alt
from .materials import flags

def compare(state, ids, properties=None):
    if len(set(ids)) != len(ids): raise ApiError(422, "ids must be unique")
    if not state.data_ok: raise ApiError(503, "Dataset is not loaded; see /api/health")
    unknown = [i for i in ids if i not in state.alts.index]
    if unknown: raise ApiError(404, f"Material id(s) not found: {unknown}", unknown_ids=unknown)
    rows = [get_alt(state, i) for i in ids]
    props = [p for p in PROPERTY_ORDER if (properties is None or p in properties)]
    mats = [dict(id=r["alt_id"], name=r["name"], family=r["family"], standards=list(r["standards"]), n_dataset_records=int(r["n_records"]), data_flags=flags(r)) for r in rows]
    table, notes = [], []
    for p in props:
        meta = CRITERIA[p]; vals = [num(r[p]) for r in rows]; present = [v for v in vals if v is not None]; comparable = len(present) >= 2
        best_ids, spread, share = [], None, [None] * len(vals)
        if comparable:
            best_v = max(present) if meta["direction"] == "benefit" else min(present)
            best_ids = [rows[i]["alt_id"] for i, v in enumerate(vals) if v is not None and v == best_v]
            spread = max(present) - min(present)
            mx = max(present); share = [(v / mx if v is not None and mx > 0 else None) for v in vals]
        table.append(dict(property=p, label=meta["label"], unit=meta["unit"], direction=meta["direction"], derived=meta["derived"],
                          values={r["alt_id"]: v for r, v in zip(rows, vals)}, share_of_max={r["alt_id"]: s for r, s in zip(rows, share)},
                          n_with_value=len(present), comparable=comparable, best_ids=best_ids, spread=spread))
        missing = [r["name"] for r, v in zip(rows, vals) if v is None]
        if missing and present: notes.append(f"{p}: no dataset value for {', '.join(missing)}; shown as null and excluded from best/spread (never estimated).")
        elif missing and not present: notes.append(f"{p}: no dataset value for any selected material.")
    if any(num(r["Bhn"]) is not None for r in rows) and any(num(r["HV"]) is not None for r in rows):
        notes.append("Brinell (HB) and Vickers (HV) are different scales and are never converted; compare each only within its own scale.")
    notes.append("share_of_max = value divided by the largest value among the selected materials (for charts); 'best' means highest for benefit properties and lowest for cost properties (density).")
    return dict(materials=mats, table=table, notes=notes, disclosures=list(DATA_DISCLOSURES))
