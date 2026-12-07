"""Generate sample recommendations from the real dataset -> reports/sample_recommendations/ (JSON per scenario + SAMPLE_RECOMMENDATIONS.md)."""
import json, pathlib, sys
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"src"))
from mmn.data import load_alternatives
from mmn.recommend import recommend
A = load_alternatives(); out = ROOT/"reports/sample_recommendations"; out.mkdir(parents=True, exist_ok=True)
md = ["# Sample recommendations (generated from the real dataset by scripts/07_sample_recommendations.py)", "",
      "These are engine outputs for illustrative requests, not engineering advice. Su/Sy are handbook values of unknown type (minimum vs typical).", ""]
for f in sorted((ROOT/"examples/requests").glob("*.json")):
    req = json.loads(f.read_text(encoding="utf-8")); desc = req.pop("description", f.stem); res = recommend(A, req)
    (out/f"{f.stem}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    fn = res["funnel"]
    md += [f"## {f.stem}", f"*{desc}*", "",
           f"Funnel: {fn['records_in_dataset']} records -> {fn['unique_alternatives']} unique alternatives -> {fn['passed_constraints']} pass constraints ({fn['failed_constraints']} fail; {fn['excluded_only_because_property_missing']} excluded because a required property is missing) -> {fn['ranked']} ranked ({fn['not_ranked_missing_criterion_values']} lack a ranking criterion).", "",
           "Criteria: " + "; ".join(f"**{c['property']}** ({c['type']}, weight {c['weight_normalized']:.2f}, {c['candidates_with_value']} candidates with data)" for c in res["criteria"]), "",
           "| Rank | Material (dataset name) | TOPSIS | Su MPa | Sy MPa | Density kg/m³ | A5 % | HB | Also listed as |", "|---|---|---|---|---|---|---|---|---|"]
    g = lambda v: "–" if v is None else f"{v:g}"
    for x in res["ranking"]:
        p = x["properties"]; al = ("; ".join(x["also_listed_as"][:3]) + (f" (+{len(x['also_listed_as'])-3} more)" if len(x["also_listed_as"]) > 3 else "")) or "–"
        md.append(f"| {x['rank']} | {x['name']} | {'n/a' if x['topsis_score'] is None else format(x['topsis_score'], '.3f')} | {g(p['Su'])} | {g(p['Sy'])} | {g(p['Ro'])} | {g(p['A5'])} | {g(p['Bhn'])} | {al} |")
    md += ["", "**Why #1:** " + res["ranking"][0]["explanation"], ""]
    s = res["sensitivity"]
    if s.get("available"):
        md += ["**Sensitivity:** " + s["summary"], "", "| Alternative | Base rank | Rank-1 share | Top-3 share | Rank range (5th–95th pct) |", "|---|---|---|---|---|"]
        md += [f"| {x['name']} | {x['base_rank']} | {x['share_rank1']*100:.0f}% | {x['share_top3']*100:.0f}% | {x['rank_p05']:.0f}–{x['rank_p95']:.0f} |" for x in s["monte_carlo"]["stability"]] + [""]
    if res["not_rankable"]: md += [f"Not ranked for missing data (examples): " + "; ".join(f"{n['name']} (missing {', '.join(n['missing_criteria'])})" for n in res["not_rankable"][:3]), ""]
(out/"SAMPLE_RECOMMENDATIONS.md").write_text("\n".join(md), encoding="utf-8"); print("\n".join(md))
