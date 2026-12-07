"""Build throw-away COPIES of the backend in a scratch folder to reproduce real failure modes (the project itself is never modified):
  normal   - healthy copy (used to test 'API dies while the page is open')
  degraded - model registry says models were trained with another scikit-learn version -> status "degraded"
  nomodel  - one model file missing -> status "degraded" and that task unavailable
  nodata   - cleaned dataset missing -> status "unavailable" (HTTP 503)
Usage: python tests_integration/make_variants.py <output_dir>
"""
import json, pathlib, shutil, sys
root = pathlib.Path(__file__).resolve().parents[1]
out = pathlib.Path(sys.argv[1]); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
def clone(name):
    d = out / name
    shutil.copytree(root / "src", d / "src", ignore=shutil.ignore_patterns("__pycache__"))
    for sub in ("data/processed", "models", "reports"):
        shutil.copytree(root / sub, d / sub)
    return d
clone("normal")
d = clone("degraded"); f = d / "models/model_registry.json"; reg = json.loads(f.read_text(encoding="utf-8"))
for r in reg.values(): r["sklearn_version"] = "0.0.1-test"
f.write_text(json.dumps(reg, indent=1), encoding="utf-8")
d = clone("nomodel"); (d / "models/Bhn_from_Su.joblib").unlink()
d = clone("nodata"); (d / "data/processed/materials_clean.csv").unlink()
print("variants written to", out)
