r"""Command-line front end for the MMN recommendation engine (the API/React UI will call the same engine later).

Examples (PowerShell, from the project folder, venv active):
  python scripts\recommend_cli.py --request examples\requests\lightweight_structural.json
  python scripts\recommend_cli.py --min Su=400 --min Sy=250 --max Ro=3000 --criterion Su=3 --criterion Sy=2 --criterion Ro=2
  python scripts\recommend_cli.py --interactive
Weights are relative (any positive scale). Valid properties: Su Sy Ro E A5 Bhn HV Su_per_Ro Sy_per_Ro."""
import argparse, json, pathlib, sys
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"src"))
from mmn.data import load_alternatives
from mmn.recommend import recommend, RequestError
from mmn.labels import CRITERIA

def kv(items, what):
    out = []
    for s in items or []:
        try: k, v = s.split("="); out.append((k.strip(), float(v)))
        except ValueError: sys.exit(f"bad --{what} '{s}' (use NAME=NUMBER)")
    return out

def interactive():
    print("Valid properties:", ", ".join(f"{k} ({v['label']}, {v['unit']}, {v['direction']})" for k, v in CRITERIA.items()))
    cons = {}
    print("\nMANDATORY constraints (blank line to finish). Format: Su>=400  or  Ro<=8000")
    while (s := input("constraint> ").strip()):
        for op, key in ((">=", "min"), ("<=", "max")):
            if op in s: p, v = s.split(op); cons.setdefault(p.strip(), {"property": p.strip()})[key] = float(v); break
        else: print("  use >= or <=")
    crit = []
    print("\nRANKING criteria with relative weights (blank line to finish). Format: Su=3")
    while (s := input("criterion> ").strip()):
        p, v = s.split("="); crit.append({"property": p.strip(), "weight": float(v)})
    fam = input("\nFamily filter (comma separated, blank = all)> ").strip()
    return dict(constraints=list(cons.values()), criteria=crit, families=[f.strip() for f in fam.split(",")] if fam else None)

def show(res, as_json):
    if as_json: print(json.dumps(res, indent=2, ensure_ascii=False)); return
    f = res["funnel"]
    print(f"\n{f['records_in_dataset']} dataset records -> {f['unique_alternatives']} unique alternatives -> {f['passed_constraints']} pass mandatory constraints "
          f"({f['failed_constraints']} fail, {f['excluded_only_because_property_missing']} excluded because a required property is missing) -> {f['ranked']} ranked "
          f"({f['not_ranked_missing_criterion_values']} lack a selected ranking criterion)")
    print("Criteria:", "; ".join(f"{c['property']} [{c['direction']}] w={c['weight_normalized']:.2f}" for c in res["criteria"]))
    for m in res["messages"]: print("NOTE:", m)
    for x in res["ranking"]:
        sc = "n/a" if x["topsis_score"] is None else f"{x['topsis_score']:.3f}"
        props = ", ".join(f"{p}={v:g}" for p, v in x["properties"].items() if v is not None and p in ("Su","Sy","Ro","E","A5","Bhn","HV"))
        print(f"\n#{x['rank']:<3} {x['name']}   TOPSIS={sc}\n     {props}\n     {x['explanation']}")
        for n in x["notes"]: print("     note:", n)
    s = res.get("sensitivity", {})
    if s.get("available"): print("\nSensitivity:", s["summary"])
    print("\nDisclosure:", res["disclosures"][0])

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--request"); ap.add_argument("--min", action="append"); ap.add_argument("--max", action="append"); ap.add_argument("--criterion", action="append")
    ap.add_argument("--family", action="append"); ap.add_argument("--top", type=int, default=5); ap.add_argument("--no-sensitivity", action="store_true")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--interactive", action="store_true")
    a = ap.parse_args()
    if a.request: req = json.loads(pathlib.Path(a.request).read_text(encoding="utf-8"))
    elif a.interactive: req = interactive()
    else:
        cons = {}
        for k, v in kv(a.min, "min"): cons.setdefault(k, {"property": k})["min"] = v
        for k, v in kv(a.max, "max"): cons.setdefault(k, {"property": k})["max"] = v
        req = dict(constraints=list(cons.values()), criteria=[{"property": k, "weight": v} for k, v in kv(a.criterion, "criterion")], families=a.family)
    req.setdefault("top_n", a.top)
    if a.no_sensitivity: req["sensitivity"] = False
    try: show(recommend(load_alternatives(), req), a.json)
    except RequestError as e: sys.exit(f"Invalid request: {e}")
if __name__ == "__main__": main()
