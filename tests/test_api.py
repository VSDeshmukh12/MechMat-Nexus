"""Backend API tests.   Run from the project folder:  python -m unittest discover -s tests -v   (needs fastapi + httpx)"""
import json, logging, math, os, pathlib, sys, tempfile, unittest
import joblib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"src"))
from fastapi.testclient import TestClient
from mmn.data import build_alternatives
from mmn.recommend import recommend as engine_recommend
from mmn_api.config import Settings
from mmn_api.main import create_app

logging.disable(logging.CRITICAL)
def strict(resp):
    """Parse JSON refusing NaN/Infinity (they are not valid JSON and would break a browser client)."""
    def bad(c): raise ValueError(f"non-finite JSON constant {c}")
    return json.loads(resp.text, parse_constant=bad)

CLEAN = pd.read_csv(ROOT/"data/processed/materials_clean.csv"); ALTS = build_alternatives(CLEAN)
REG = json.loads((ROOT/"models/model_registry.json").read_text(encoding="utf-8"))
CV = pd.read_csv(ROOT/"reports/metrics_cv_grouped.csv"); HO = pd.read_csv(ROOT/"reports/metrics_holdout.csv"); LOFO = pd.read_csv(ROOT/"reports/metrics_leave_one_family_out.csv")
client = None; _cm = None
def setUpModule():
    global client, _cm
    _cm = TestClient(create_app(Settings())); client = _cm.__enter__()
def tearDownModule(): _cm.__exit__(None, None, None)
def mid(name_part):
    r = client.get("/api/materials", params=dict(q=name_part, page_size=50)).json()["items"]; return r[0]["id"]

STEEL = "Steel / ferrous"
TASK_INPUTS = {"Sy_from_Su": dict(Su=500), "Su_from_Sy": dict(Sy=300), "A5_from_Su_Sy": dict(Su=500, Sy=300), "Bhn_from_Su": dict(Su=700), "Su_context_only": {}, "Sy_context_only": {}}

class TestHealth(unittest.TestCase):
    def test_health_ok(self):
        r = client.get("/api/health"); b = strict(r)
        self.assertEqual(r.status_code, 200); self.assertEqual(b["status"], "ok"); self.assertTrue(b["dataset"]["loaded"]); self.assertIn("1552", b["dataset"]["detail"])
        self.assertEqual(set(b["models"]), set(REG)); self.assertTrue(all(m["loaded"] for m in b["models"].values())); self.assertTrue(b["model_metrics"]["loaded"]); self.assertEqual(b["warnings"], [])
    def test_dataset_missing_gives_503_unavailable(self):
        with TestClient(create_app(Settings(clean_csv=ROOT/"nope.csv"))) as c:
            r = c.get("/api/health"); self.assertEqual(r.status_code, 503); self.assertEqual(r.json()["status"], "unavailable"); self.assertFalse(r.json()["dataset"]["loaded"])
            self.assertEqual(c.get("/api/materials").status_code, 503); self.assertEqual(c.post("/api/recommend", json=dict(criteria=[dict(property="Su")])).status_code, 503)
            self.assertEqual(c.get("/api/properties").status_code, 503)
    def test_models_missing_gives_degraded_and_predict_503(self):
        with TestClient(create_app(Settings(models_dir=ROOT/"no_models"))) as c:
            h = c.get("/api/health"); self.assertEqual(h.status_code, 200); self.assertEqual(h.json()["status"], "degraded")
            self.assertEqual(c.post("/api/predict", json=dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL)).status_code, 503)
            self.assertEqual(c.get("/api/materials").status_code, 200)             # the rest keeps working
    def test_single_model_failure_is_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            for f in (ROOT/"models").glob("*"):
                if f.name != "Sy_from_Su.joblib": (d/f.name).write_bytes(f.read_bytes())
            (d/"Sy_from_Su.joblib").write_bytes(b"corrupt")
            with TestClient(create_app(Settings(models_dir=d))) as c:
                self.assertEqual(c.get("/api/health").json()["status"], "degraded")
                self.assertEqual(c.post("/api/predict", json=dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL)).status_code, 503)
                self.assertEqual(c.post("/api/predict", json=dict(task="Su_from_Sy", inputs=dict(Sy=300), family=STEEL)).status_code, 200)
    def test_metrics_missing_gives_503_for_performance_only(self):
        with TestClient(create_app(Settings(reports_dir=ROOT/"no_reports"))) as c:
            self.assertEqual(c.get("/api/model-performance").status_code, 503); self.assertEqual(c.post("/api/predict", json=dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL)).status_code, 200)

class TestMaterialsList(unittest.TestCase):
    def test_total_and_default_page(self):
        b = strict(client.get("/api/materials")); self.assertEqual(b["total"], len(ALTS)); self.assertEqual(len(b["items"]), 25); self.assertEqual(b["page"], 1); self.assertEqual(b["total_pages"], math.ceil(len(ALTS)/25))
        it = b["items"][0]; self.assertTrue({"id","name","family","standards","properties","available_properties","data_flags"} <= set(it)); self.assertEqual(b["property_units"]["Ro"], "kg/m³")
    def test_pagination_is_consistent_and_complete(self):
        names = []; ids = set()
        for p in (1, 2, 3):
            b = client.get("/api/materials", params=dict(page=p, page_size=100)).json(); names += [i["name"] for i in b["items"]]; ids |= {i["id"] for i in b["items"]}
        self.assertEqual(len(ids), 300); self.assertEqual(names, sorted(names)); full = client.get("/api/materials", params=dict(page=13, page_size=100)).json(); self.assertEqual(len(full["items"]), len(ALTS)-1200)
    def test_page_beyond_end_is_empty_not_error(self):
        r = client.get("/api/materials", params=dict(page=999)); self.assertEqual(r.status_code, 200); self.assertEqual(r.json()["items"], [])
    def test_invalid_pagination_params(self):
        for params in (dict(page=0), dict(page=-1), dict(page_size=0), dict(page_size=201), dict(page="x")): self.assertEqual(client.get("/api/materials", params=params).status_code, 422, params)
    def test_search_case_insensitive_and_multi_word(self):
        a = client.get("/api/materials", params=dict(q="ALCLAD", page_size=200)).json(); self.assertEqual(a["total"], int(sum("alclad" in (n + " " + " ".join(al)).lower() for n, al in zip(ALTS.name, ALTS.also_listed_as)))); self.assertGreater(a["total"], 0)
        b = client.get("/api/materials", params=dict(q="alclad 7075", page_size=200)).json(); self.assertTrue(0 < b["total"] < a["total"]); self.assertTrue(all("alclad" in i["name"].lower() and "7075" in i["name"].lower() for i in b["items"]))
        self.assertEqual(client.get("/api/materials", params=dict(q="zzzz-no-such")).json()["total"], 0)
    def test_search_finds_alternative_listing_names(self):
        alt = ALTS[ALTS.n_records > 1].iloc[0]; other = alt["also_listed_as"][0]
        ids = [i["id"] for i in client.get("/api/materials", params=dict(q=other, page_size=50)).json()["items"]]; self.assertIn(alt["alt_id"], ids)
    def test_family_standard_filters(self):
        f = client.get("/api/materials", params=dict(family="Magnesium alloy", page_size=200)).json(); self.assertEqual(f["total"], int((ALTS.family == "Magnesium alloy").sum())); self.assertTrue(all(i["family"] == "Magnesium alloy" for i in f["items"]))
        s = client.get("/api/materials", params=dict(standard="GOST", page_size=200)).json(); self.assertTrue(s["total"] > 0 and all("GOST" in i["standards"] for i in s["items"]))
        self.assertEqual(client.get("/api/materials", params=dict(family="Unobtainium")).status_code, 422); self.assertEqual(client.get("/api/materials", params=dict(standard="XYZ")).status_code, 422)
    def test_has_property_filter(self):
        b = client.get("/api/materials", params=dict(has="Bhn", page_size=200)).json(); self.assertEqual(b["total"], int(ALTS.Bhn.notna().sum())); self.assertTrue(all(i["properties"]["Bhn"] is not None for i in b["items"]))
        b2 = client.get("/api/materials", params=[("has", "Bhn"), ("has", "A5"), ("page_size", 200)]).json(); self.assertEqual(b2["total"], int((ALTS.Bhn.notna() & ALTS.A5.notna()).sum()))
        self.assertEqual(client.get("/api/materials", params=dict(has="pH")).status_code, 422)
    def test_filters_combine(self):
        b = client.get("/api/materials", params=dict(family="Steel / ferrous", has="HV", q="steel", page_size=200)).json(); self.assertTrue(all(i["family"] == STEEL and i["properties"]["HV"] is not None for i in b["items"]))
        self.assertEqual(b["filters_applied"]["family"], STEEL)
    def test_sorting_and_missing_last(self):
        d = client.get("/api/materials", params=dict(sort_by="Su", order="desc", page_size=50)).json()["items"]; v = [i["properties"]["Su"] for i in d]; self.assertEqual(v, sorted(v, reverse=True)); self.assertEqual(v[0], CLEAN.Su.max())
        b = client.get("/api/materials", params=dict(sort_by="Bhn", order="desc", page=1, page_size=200)).json()["items"]; self.assertIsNotNone(b[0]["properties"]["Bhn"])
        last = client.get("/api/materials", params=dict(sort_by="Bhn", order="asc", page=13, page_size=100)).json()["items"]; self.assertIsNone(last[-1]["properties"]["Bhn"])
        self.assertEqual(client.get("/api/materials", params=dict(sort_by="pH")).status_code, 422); self.assertEqual(client.get("/api/materials", params=dict(order="sideways")).status_code, 422)
    def test_missing_values_are_null_never_zero(self):
        for i in client.get("/api/materials", params=dict(page_size=200)).json()["items"]:
            for p, v in i["properties"].items(): self.assertTrue(v is None or v > 0, (i["name"], p, v))
            self.assertEqual(sorted(i["available_properties"]), sorted(k for k, v in i["properties"].items() if v is not None))

class TestMaterialDetail(unittest.TestCase):
    def test_detail_matches_dataset(self):
        alt = ALTS[ALTS.n_records > 1].iloc[0]; r = client.get(f"/api/materials/{alt.alt_id}"); b = strict(r)
        self.assertEqual(r.status_code, 200); self.assertEqual(b["name"], alt["name"]); self.assertEqual(b["also_listed_as"], list(alt["also_listed_as"])); self.assertEqual(b["n_dataset_records"], alt.n_records); self.assertEqual(len(b["source_records"]), alt.n_records)
        self.assertEqual(b["properties"]["Su"], alt.Su); self.assertEqual(b["properties"]["Ro"], alt.Ro); self.assertEqual(sorted(s["record_id"] for s in b["source_records"]), sorted(alt.record_ids))
        self.assertTrue(any("identical property values" in n for n in b["data_quality_notes"])); self.assertTrue(any("minimum-specified or typical" in n for n in b["data_quality_notes"]))
        self.assertEqual(b["property_info"]["Ro"]["unit"], "kg/m³"); self.assertEqual(b["missing_properties"], [k for k, v in b["properties"].items() if v is None])
    def test_spec_limit_and_shear_modulus_notes(self):
        lim = ALTS[ALTS.sy_was_spec_limit].iloc[0]; b = client.get(f"/api/materials/{lim.alt_id}").json()
        self.assertIsNone(b["properties"]["Sy"]); self.assertIn("Sy", b["missing_properties"]); self.assertTrue(any("maximum specification limit" in n for n in b["data_quality_notes"])); self.assertTrue(any(s["sy_is_specification_limit"] for s in b["source_records"]))
        g = CLEAN[CLEAN.G_quality_flag != "ok"].Record_ID.iloc[0]; alt = ALTS[ALTS.record_ids.apply(lambda L: g in L)].iloc[0]; b = client.get(f"/api/materials/{alt.alt_id}").json()
        self.assertTrue(any("shear modulus" in n.lower() for n in b["data_quality_notes"])); self.assertTrue(all(s["shear_modulus_mpa"] is None for s in b["source_records"] if s["shear_modulus_quality"] != "ok"))
    def test_missing_hardness_note_no_estimate(self):
        alt = ALTS[ALTS.Bhn.isna() & ALTS.HV.isna()].iloc[0]; b = client.get(f"/api/materials/{alt.alt_id}").json(); self.assertIsNone(b["properties"]["Bhn"]); self.assertTrue(any("No hardness value" in n for n in b["data_quality_notes"]))
    def test_unknown_and_malformed_ids_return_404(self):
        for bad in ("doesnotexist", "0000000000", "%20", "..%2F..%2Fetc%2Fpasswd", "a" * 300):
            r = client.get(f"/api/materials/{bad}"); self.assertEqual(r.status_code, 404, bad); self.assertIn("detail", r.json())
    def test_id_is_stable_between_list_and_detail(self):
        for i in client.get("/api/materials", params=dict(page_size=5)).json()["items"]: self.assertEqual(client.get(f"/api/materials/{i['id']}").json()["name"], i["name"])

class TestProperties(unittest.TestCase):
    def test_properties_and_tasks(self):
        r = client.get("/api/properties"); b = strict(r); self.assertEqual(r.status_code, 200)
        codes = {p["code"]: p for p in b["properties"]}; self.assertEqual(set(codes), {"Su","Sy","Ro","E","A5","Bhn","HV","Su_per_Ro","Sy_per_Ro"}); self.assertNotIn("pH", codes)
        self.assertEqual(codes["Ro"]["direction"], "cost"); self.assertEqual(codes["Su"]["unit"], "MPa"); self.assertEqual(codes["Bhn"]["alternatives_with_value"], int(ALTS.Bhn.notna().sum()))
        self.assertIn("pH", b["excluded_fields"]); self.assertEqual({t["task"] for t in b["prediction_tasks"]}, set(REG)); self.assertEqual(set(codes["Sy"]["prediction_targets"]), {"Sy_from_Su", "Sy_context_only"})
        for t in b["prediction_tasks"]:
            self.assertTrue(t["target_is_never_an_input"]); self.assertNotIn(t["target"], t["numeric_inputs"])
            self.assertEqual(t["result_label"], "Typical Property Estimate" if "context_only" in t["task"] else "Model estimate (property-to-property relationship)")
        self.assertEqual(b["families"], sorted(set(ALTS.family)))
    def test_required_inputs_flagged(self):
        t = {x["task"]: x for x in client.get("/api/properties").json()["prediction_tasks"]}
        self.assertTrue(t["Sy_from_Su"]["numeric_inputs"]["Su"]["required"]); self.assertFalse(t["Sy_from_Su"]["numeric_inputs"]["E"]["required"]); self.assertFalse(any(v["required"] for v in t["Su_context_only"]["numeric_inputs"].values()))
        self.assertEqual(set(t["Bhn_from_Su"]["categorical_inputs"]["Family"]), {"Steel / ferrous", "Aluminium alloy", "Cast iron"})

class TestPredict(unittest.TestCase):
    def post(self, task, inputs=None, family=STEEL, **kw): return client.post("/api/predict", json=dict(task=task, inputs=TASK_INPUTS[task] if inputs is None else inputs, family=family, **kw))
    def test_every_supported_task(self):
        for task, inputs in TASK_INPUTS.items():
            with self.subTest(task=task):
                r = self.post(task); b = strict(r); self.assertEqual(r.status_code, 200, r.text); reg = REG[task]
                self.assertTrue(math.isfinite(b["predicted_value"])); self.assertEqual(b["target"], reg["target"]); self.assertEqual(b["unit"], reg["target_unit"]); self.assertEqual(b["model_name"], reg["model"])
                self.assertIs(b["is_experimental_measurement"], False); self.assertEqual(b["data_origin"], "machine-learning model estimate"); self.assertIsNone(b["prediction_interval"])
                self.assertEqual(b["result_label"], "Typical Property Estimate" if "context_only" in task else "Model estimate (property-to-property relationship)")
                self.assertTrue(any("NOT an experimental measurement" in w for w in b["warnings"])); self.assertNotIn(reg["target"], b["inputs_used"]["numeric"])
                self.assertEqual(set(b["inputs_used"]["numeric"]), set(reg["numeric_inputs"]))
                h = HO[(HO.task == task) & (HO.model == reg["model"])].iloc[0]; self.assertAlmostEqual(b["model_metrics"]["holdout"]["R2"], h.R2); self.assertAlmostEqual(b["typical_error"]["holdout_mae"], h.MAE)
                c = CV[(CV.task == task) & (CV.model == reg["model"])].iloc[0]; self.assertAlmostEqual(b["model_metrics"]["cv_grouped"]["R2_mean"], c.R2_mean)
                self.assertTrue(any("families_in_training" in k for k in b["family_generalisation"])); self.assertIn("Steel / ferrous", b["family_generalisation"]["families_in_training"])
                if "context_only" in task: self.assertTrue(any("Typical Property Estimate" in w for w in b["warnings"]))
    def test_value_equals_direct_model_call_and_is_deterministic(self):
        m = joblib.load(ROOT/"models/Sy_from_Su.joblib"); fd = CLEAN.groupby("Family")[["E","Ro","mu"]].median().loc[STEEL]
        X = pd.DataFrame([dict(Su=500.0, E=fd.E, Ro=fd.Ro, mu=fd.mu, Family=STEEL, HT_class="normalized")]); exp = float(m.predict(X)[0])
        a = self.post("Sy_from_Su", family=STEEL, heat_treatment_class="normalized").json(); b = self.post("Sy_from_Su", family=STEEL, heat_treatment_class="normalized").json()
        self.assertAlmostEqual(a["predicted_value"], exp, places=9); self.assertEqual(a["predicted_value"], b["predicted_value"])
    def test_defaults_are_reported_and_can_be_overridden(self):
        b = self.post("Sy_from_Su").json(); self.assertEqual(set(b["defaulted_inputs"]), {"E", "Ro", "mu"}); self.assertTrue(any("Defaulted inputs" in w for w in b["warnings"])); self.assertIn("median", b["defaulted_inputs"]["E"]["source"])
        o = self.post("Sy_from_Su", inputs=dict(Su=500, E=206000, Ro=7860, mu=0.3)).json(); self.assertEqual(o["defaulted_inputs"], {}); self.assertEqual(self.post("Sy_from_Su", inputs=dict(Su=500), allow_family_defaults=False).status_code, 422)
    def test_wrong_inputs_are_rejected(self):
        cases = [("unknown task", dict(task="Nope", inputs=dict(Su=500), family=STEEL)), ("target as input", dict(task="Sy_from_Su", inputs=dict(Su=500, Sy=300), family=STEEL)),
                 ("target as input Su", dict(task="Su_from_Sy", inputs=dict(Sy=300, Su=500), family=STEEL)), ("missing required", dict(task="Sy_from_Su", inputs={}, family=STEEL)),
                 ("wrong feature", dict(task="Sy_from_Su", inputs=dict(Sy=300), family=STEEL)), ("context-only with strength input", dict(task="Su_context_only", inputs=dict(Sy=300), family=STEEL)),
                 ("negative", dict(task="Sy_from_Su", inputs=dict(Su=-5), family=STEEL)), ("zero", dict(task="Sy_from_Su", inputs=dict(Su=0), family=STEEL)), ("absurd", dict(task="Sy_from_Su", inputs=dict(Su=1e9), family=STEEL)),
                 ("string", dict(task="Sy_from_Su", inputs=dict(Su="abc"), family=STEEL)), ("bad poisson", dict(task="Sy_from_Su", inputs=dict(Su=500, mu=0.9), family=STEEL)), ("bad density", dict(task="Sy_from_Su", inputs=dict(Su=500, Ro=-1), family=STEEL)),
                 ("unknown family", dict(task="Sy_from_Su", inputs=dict(Su=500), family="Polymer")), ("family without training data for task", dict(task="Bhn_from_Su", inputs=dict(Su=300), family="Copper-base / other non-ferrous")),
                 ("unknown HT", dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL, heat_treatment_class="magic")), ("extra field", dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL, hack=1)),
                 ("missing family", dict(task="Sy_from_Su", inputs=dict(Su=500))), ("missing task", dict(inputs=dict(Su=500), family=STEEL)), ("inputs not an object", dict(task="Sy_from_Su", inputs=[500], family=STEEL))]
        for name, body in cases:
            with self.subTest(name): r = client.post("/api/predict", json=body); self.assertEqual(r.status_code, 422, (name, r.text)); self.assertIn("detail", r.json()); self.assertTrue(not name.startswith("target as input") or "can never be used as an input" in r.json()["detail"], r.text)
    def test_nan_and_infinity_literals_rejected(self):
        for lit in ("NaN", "Infinity", "-Infinity"):
            r = client.post("/api/predict", content=f'{{"task":"Sy_from_Su","inputs":{{"Su":{lit}}},"family":"{STEEL}"}}', headers={"Content-Type": "application/json"}); self.assertEqual(r.status_code, 422, lit)
    def test_malformed_and_empty_body(self):
        self.assertEqual(client.post("/api/predict", content="{bad", headers={"Content-Type": "application/json"}).status_code, 422); self.assertEqual(client.post("/api/predict").status_code, 422)
    def test_unsupported_family_message_mentions_supported_families(self):
        r = client.post("/api/predict", json=dict(task="Bhn_from_Su", inputs=dict(Su=300), family="Magnesium alloy")); self.assertIn("Supported", r.json()["detail"]); self.assertIn("no training data", r.json()["detail"])
    def test_extrapolation_warning_but_still_answers(self):
        b = self.post("Sy_from_Su", inputs=dict(Su=5000)).json(); self.assertTrue(any("Extrapolation" in w for w in b["warnings"]))
    def test_small_family_and_weak_generalisation_warnings(self):
        b = self.post("Sy_from_Su", family="Magnesium alloy").json(); self.assertTrue(any("Only" in w and "training records" in w for w in b["warnings"]))
        a = self.post("A5_from_Su_Sy", family=STEEL).json(); lo = LOFO[(LOFO.task == "A5_from_Su_Sy") & (LOFO.model == REG["A5_from_Su_Sy"]["model"]) & (LOFO.held_out_family == STEEL)].iloc[0]
        self.assertAlmostEqual(a["family_generalisation"]["leave_one_family_out_for_requested_family"]["r2"], lo.R2)
        self.assertEqual(any("Cross-family validation" in w for w in a["warnings"]), lo.R2 < 0.3)
        self.assertTrue(any("Validity is limited" in w for w in a["warnings"]))
    def test_responses_are_never_labelled_as_measurements(self):
        for task in TASK_INPUTS:
            b = self.post(task).json(); txt = json.dumps(b).lower(); self.assertNotIn("measured value", txt); self.assertFalse(b["is_experimental_measurement"])
    def test_hardness_task_other_families(self):
        for fam in ("Aluminium alloy", "Cast iron"): self.assertEqual(self.post("Bhn_from_Su", inputs=dict(Su=300), family=fam).status_code, 200)

class TestRecommend(unittest.TestCase):
    BODY = dict(constraints=[dict(property="Su", min=400), dict(property="Sy", min=250), dict(property="Ro", max=3000)],
                criteria=[dict(property="Su", weight=3), dict(property="Sy", weight=2), dict(property="Ro", weight=2), dict(property="A5", weight=1)], top_n=5)
    def test_matches_engine_exactly(self):
        api = strict(client.post("/api/recommend", json=self.BODY)); eng = engine_recommend(ALTS.set_index("alt_id", drop=False), dict(self.BODY, sensitivity=True, sensitivity_samples=1000, sensitivity_seed=42, include_excluded=False, families=None))
        self.assertEqual(api["funnel"], eng["funnel"]); self.assertEqual([x["name"] for x in api["ranking"]], [x["name"] for x in eng["ranking"]]); self.assertEqual([x["topsis_score"] for x in api["ranking"]], [x["topsis_score"] for x in eng["ranking"]])
        self.assertEqual(api["sensitivity"]["summary"], eng["sensitivity"]["summary"])
    def test_ranking_content(self):
        b = strict(client.post("/api/recommend", json=self.BODY)); self.assertEqual(len(b["ranking"]), 5)
        for x in b["ranking"]:
            self.assertGreaterEqual(x["properties"]["Su"], 400); self.assertLessEqual(x["properties"]["Ro"], 3000); self.assertIn("Ranked #", x["explanation"]); self.assertTrue(all(k["satisfied"] for k in x["constraints_satisfied"])); self.assertEqual(x["data_source"], "dataset values (no predictions)")
        self.assertTrue(any("minimum-specified or typical" in d for d in b["disclosures"])); self.assertTrue(b["sensitivity"]["available"]); self.assertTrue({c["direction"] for c in b["criteria"]} == {"benefit", "cost"})
    def test_duplicates_counted_once(self):
        b = client.post("/api/recommend", json=dict(self.BODY, top_n=None)).json(); ids = [x["alt_id"] for x in b["ranking"]]; self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any(x["n_dataset_records"] > 1 and x["also_listed_as"] for x in b["ranking"]))
    def test_missing_data_rules_preserved(self):
        b = client.post("/api/recommend", json=dict(constraints=[dict(property="Bhn", min=150)], criteria=[dict(property="Su")], sensitivity=False)).json()
        self.assertGreater(b["funnel"]["excluded_only_because_property_missing"], 500); self.assertTrue(all(x["properties"]["Bhn"] is not None and x["properties"]["Bhn"] >= 150 for x in b["ranking"]))
        c = client.post("/api/recommend", json=dict(constraints=[dict(property="Bhn", min=150)], criteria=[dict(property="Su"), dict(property="A5")], sensitivity=False, top_n=None)).json()
        self.assertGreater(len(c["not_rankable"]), 0); self.assertTrue(all("A5" in n["missing_criteria"] for n in c["not_rankable"])); self.assertTrue(all(x["properties"]["A5"] is not None for x in c["ranking"]))
    def test_family_filter_weights_and_direction_override(self):
        b = client.post("/api/recommend", json=dict(criteria=[dict(property="Su")], families=["Aluminium alloy"], top_n=20, sensitivity=False)).json(); self.assertTrue(all(x["family"] == "Aluminium alloy" for x in b["ranking"]))
        hi = client.post("/api/recommend", json=dict(criteria=[dict(property="E")], sensitivity=False, top_n=1)).json()["ranking"][0]["properties"]["E"]; lo = client.post("/api/recommend", json=dict(criteria=[dict(property="E", direction="cost")], sensitivity=False, top_n=1)).json()["ranking"][0]["properties"]["E"]
        self.assertEqual(hi, CLEAN.E.max()); self.assertEqual(lo, CLEAN.E.min())
        a = client.post("/api/recommend", json=dict(criteria=[dict(property="Su", weight=1), dict(property="Ro", weight=0)], sensitivity=False, top_n=3)).json(); b2 = client.post("/api/recommend", json=dict(criteria=[dict(property="Su", weight=7)], sensitivity=False, top_n=3)).json()
        self.assertEqual([x["name"] for x in a["ranking"]], [x["name"] for x in b2["ranking"]])
    def test_sensitivity_options(self):
        off = client.post("/api/recommend", json=dict(self.BODY, sensitivity=False)).json(); self.assertFalse(off["sensitivity"]["available"])
        a = client.post("/api/recommend", json=dict(self.BODY, sensitivity_samples=100, sensitivity_seed=1)).json()["sensitivity"]; b = client.post("/api/recommend", json=dict(self.BODY, sensitivity_samples=100, sensitivity_seed=1)).json()["sensitivity"]; self.assertEqual(a, b)
        self.assertEqual(a["method"]["n_samples"], 100); self.assertIn("one_at_a_time", a); self.assertIn("monte_carlo", a)
    def test_include_excluded_lists_reasons(self):
        b = client.post("/api/recommend", json=dict(self.BODY, include_excluded=True, sensitivity=False)).json(); self.assertTrue(b["excluded"] and all(e["reasons"] for e in b["excluded"]))
    def test_no_survivors_is_200_with_message(self):
        b = client.post("/api/recommend", json=dict(constraints=[dict(property="Su", min=99999)], criteria=[dict(property="Su")])).json(); self.assertEqual(b["ranking"], []); self.assertTrue(b["messages"]); self.assertFalse(b["sensitivity"]["available"])
    def test_invalid_requests_return_422(self):
        C = [dict(property="Su")]
        bad = {"no criteria": dict(criteria=[]), "missing criteria": dict(), "unknown property": dict(criteria=[dict(property="Foo")]), "pH": dict(criteria=[dict(property="pH")]),
               "negative weight": dict(criteria=[dict(property="Su", weight=-1)]), "all zero weights": dict(criteria=[dict(property="Su", weight=0), dict(property="Ro", weight=0)]),
               "min>max": dict(criteria=C, constraints=[dict(property="Su", min=500, max=100)]), "empty constraint": dict(criteria=C, constraints=[dict(property="Su")]),
               "duplicate constraint": dict(criteria=C, constraints=[dict(property="Su", min=1), dict(property="Su", max=9)]), "duplicate criterion": dict(criteria=[dict(property="Su"), dict(property="Su")]),
               "unknown family": dict(criteria=C, families=["Unobtainium"]), "top_n 0": dict(criteria=C, top_n=0), "top_n huge": dict(criteria=C, top_n=100000), "samples low": dict(criteria=C, sensitivity_samples=5), "samples high": dict(criteria=C, sensitivity_samples=6000),
               "bad direction": dict(criteria=[dict(property="Su", direction="up")]), "extra field": dict(criteria=C, bonus=1), "string weight": dict(criteria=[dict(property="Su", weight="heavy")]), "constraint min string": dict(criteria=C, constraints=[dict(property="Su", min="x")])}
        for name, body in bad.items():
            with self.subTest(name): r = client.post("/api/recommend", json=body); self.assertEqual(r.status_code, 422, (name, r.text)); self.assertIn("detail", r.json())
        for lit in ("NaN", "Infinity"): self.assertEqual(client.post("/api/recommend", content=f'{{"criteria":[{{"property":"Su","weight":{lit}}}]}}', headers={"Content-Type": "application/json"}).status_code, 422)
    def test_derived_criterion_supported(self):
        b = client.post("/api/recommend", json=dict(criteria=[dict(property="Su_per_Ro")], sensitivity=False, top_n=1)).json()["ranking"][0]; self.assertAlmostEqual(b["properties"]["Su_per_Ro"], b["properties"]["Su"] / b["properties"]["Ro"] * 1000)

class TestCompare(unittest.TestCase):
    def test_compare_basic(self):
        al, st = mid("7075-T6"), mid("SAE 1020 normalized"); r = client.post("/api/compare", json=dict(ids=[al, st])); b = strict(r); self.assertEqual(r.status_code, 200); self.assertEqual([m["id"] for m in b["materials"]], [al, st])
        self.assertEqual(len(b["table"]), 9); ro = next(t for t in b["table"] if t["property"] == "Ro"); self.assertEqual(ro["best_ids"], [al]); self.assertEqual(ro["direction"], "cost")
        su = next(t for t in b["table"] if t["property"] == "Su"); a, s = ALTS.set_index("alt_id").loc[al], ALTS.set_index("alt_id").loc[st]
        self.assertEqual(su["values"][al], a.Su); self.assertEqual(su["values"][st], s.Su); self.assertEqual(su["spread"], abs(a.Su - s.Su)); self.assertEqual(su["best_ids"], [al if a.Su > s.Su else st])
        self.assertAlmostEqual(max(v for v in su["share_of_max"].values()), 1.0)
    def test_missing_values_are_null_not_imputed(self):
        with_b = ALTS[ALTS.Bhn.notna() & ALTS.Su.notna()].iloc[0]; without_b = ALTS[ALTS.Bhn.isna()].iloc[0]
        b = client.post("/api/compare", json=dict(ids=[with_b.alt_id, without_b.alt_id])).json(); t = next(x for x in b["table"] if x["property"] == "Bhn")
        self.assertIsNone(t["values"][without_b.alt_id]); self.assertEqual(t["values"][with_b.alt_id], with_b.Bhn); self.assertFalse(t["comparable"]); self.assertEqual(t["best_ids"], []); self.assertIsNone(t["spread"]); self.assertEqual(t["n_with_value"], 1)
        self.assertTrue(any("never estimated" in n and "Bhn" in n for n in b["notes"]))
        for row in b["table"]:
            for v in row["values"].values(): self.assertTrue(v is None or v > 0)
    def test_no_value_for_any_selected_material(self):
        two = ALTS[ALTS.HV.isna()].iloc[:2]; b = client.post("/api/compare", json=dict(ids=list(two.alt_id), properties=["HV"])).json(); self.assertEqual(len(b["table"]), 1); self.assertEqual(b["table"][0]["n_with_value"], 0); self.assertTrue(any("no dataset value for any" in n for n in b["notes"]))
    def test_hb_hv_never_converted(self):
        hb = ALTS[ALTS.Bhn.notna()].iloc[0].alt_id; hv = ALTS[ALTS.HV.notna() & ALTS.Bhn.isna()].iloc[0].alt_id; b = client.post("/api/compare", json=dict(ids=[hb, hv])).json(); self.assertTrue(any("never converted" in n for n in b["notes"]))
        self.assertIsNone(next(x for x in b["table"] if x["property"] == "HV")["values"][hb])
    def test_property_subset_and_six_materials(self):
        ids = list(ALTS.alt_id.iloc[:6]); b = client.post("/api/compare", json=dict(ids=ids, properties=["Su", "Ro"])).json(); self.assertEqual([t["property"] for t in b["table"]], ["Su", "Ro"]); self.assertEqual(len(b["materials"]), 6)
    def test_invalid_compare_requests(self):
        ok = list(ALTS.alt_id.iloc[:2]); self.assertEqual(client.post("/api/compare", json=dict(ids=[ok[0], "nope1234"])).status_code, 404); r = client.post("/api/compare", json=dict(ids=[ok[0], "nope1234"])); self.assertEqual(r.json()["unknown_ids"], ["nope1234"])
        for name, body in {"duplicate": dict(ids=[ok[0], ok[0]]), "one id": dict(ids=[ok[0]]), "none": dict(ids=[]), "seven": dict(ids=list(ALTS.alt_id.iloc[:7])), "bad property": dict(ids=ok, properties=["pH"]), "extra": dict(ids=ok, x=1), "not list": dict(ids="abc"), "missing ids": dict()}.items():
            with self.subTest(name): self.assertEqual(client.post("/api/compare", json=body).status_code, 422, name)

class TestPerformance(unittest.TestCase):
    def test_values_come_from_evaluation_files(self):
        r = client.get("/api/model-performance"); b = strict(r); self.assertEqual(r.status_code, 200); self.assertEqual({t["task"] for t in b["tasks"]}, set(REG))
        for t in b["tasks"]:
            m = REG[t["task"]]["model"]; h = HO[(HO.task == t["task"]) & (HO.model == m)].iloc[0]; c = CV[(CV.task == t["task"]) & (CV.model == m)].iloc[0]
            self.assertEqual(t["best_model"], m); self.assertAlmostEqual(t["best"]["holdout"]["R2"], h.R2); self.assertAlmostEqual(t["best"]["holdout"]["RMSE"], h.RMSE); self.assertAlmostEqual(t["best"]["cv_grouped"]["R2_mean"], c.R2_mean); self.assertAlmostEqual(t["best"]["cv_grouped"]["R2_sd"], c.R2_sd)
            lo = LOFO[(LOFO.task == t["task"]) & (LOFO.model == m)]; self.assertEqual(len(t["leave_one_family_out"]), len(lo)); self.assertEqual({x["held_out_family"] for x in t["leave_one_family_out"]}, set(lo.held_out_family))
            self.assertLess(t["shuffled_target_check_r2"], 0.1); self.assertIn("numeric_inputs", t["input_requirements"]); self.assertTrue(t["permutation_importance"]); self.assertIn("Baseline (mean)", t["baseline"]["model"])
        self.assertTrue(any("NOT external validation" in x for x in b["limitations"]))
    def test_weak_results_are_reported_not_hidden(self):
        t = next(t for t in client.get("/api/model-performance", params=dict(task="Bhn_from_Su")).json()["tasks"]); r2 = {x["held_out_family"]: x["R2"] for x in t["leave_one_family_out"]}
        self.assertTrue(any(v < 0 for v in r2.values())); ctx = next(t for t in client.get("/api/model-performance", params=dict(task="Su_context_only")).json()["tasks"]); self.assertEqual(ctx["result_label"], "Typical Property Estimate"); self.assertTrue(ctx["limitations"])
    def test_task_filter_and_all_models(self):
        b = client.get("/api/model-performance", params=dict(task="Sy_from_Su", include_all_models=True)).json(); self.assertEqual(len(b["tasks"]), 1); self.assertEqual(len(b["tasks"][0]["all_models"]), 6); self.assertEqual(len(b["tasks"][0]["leave_one_family_out_all_models"]), len(LOFO[LOFO.task == "Sy_from_Su"]))
        self.assertEqual(client.get("/api/model-performance", params=dict(task="Nope")).status_code, 404)

class TestHttpBehaviour(unittest.TestCase):
    def test_cors(self):
        ok = client.options("/api/recommend", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}); self.assertEqual(ok.status_code, 200); self.assertEqual(ok.headers["access-control-allow-origin"], "http://localhost:5173")
        self.assertEqual(client.get("/api/health", headers={"Origin": "http://127.0.0.1:3000"}).headers["access-control-allow-origin"], "http://127.0.0.1:3000")
        self.assertNotIn("access-control-allow-origin", client.get("/api/health", headers={"Origin": "http://evil.example"}).headers)
    def test_unknown_route_and_wrong_method(self):
        self.assertEqual(client.get("/api/nothing").status_code, 404); self.assertEqual(client.get("/api/predict").status_code, 405); self.assertEqual(client.delete("/api/materials").status_code, 405)
    def test_unexpected_error_returns_safe_500(self):
        app = create_app(Settings())
        @app.get("/boom")
        def boom(): raise RuntimeError("secret internal detail C:\\\\path")
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/boom"); self.assertEqual(r.status_code, 500); b = r.json(); self.assertIn("error_id", b); self.assertNotIn("secret", r.text); self.assertNotIn("Traceback", r.text)
    def test_openapi_documents_all_endpoints(self):
        paths = client.get("/openapi.json").json()["paths"]
        for p, m in [("/api/health", "get"), ("/api/materials", "get"), ("/api/materials/{material_id}", "get"), ("/api/properties", "get"), ("/api/predict", "post"), ("/api/recommend", "post"), ("/api/compare", "post"), ("/api/model-performance", "get")]: self.assertIn(m, paths[p], p)
        self.assertEqual(client.get("/docs").status_code, 200)
    def test_utf8_json(self):
        r = client.get("/api/materials/" + ALTS.alt_id.iloc[0]); self.assertIn("kg/m³", r.content.decode("utf-8")); self.assertTrue(r.headers["content-type"].startswith("application/json"))

class TestRobustness(unittest.TestCase):
    def test_works_from_any_working_directory(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                with TestClient(create_app(Settings())) as c: self.assertEqual(c.get("/api/health").json()["status"], "ok")
            finally: os.chdir(old)
    def test_default_settings_use_project_relative_paths(self):
        s = Settings(); self.assertTrue(s.clean_csv.exists() and (s.models_dir/"model_registry.json").exists() and (s.reports_dir/"metrics_cv_grouped.csv").exists()); self.assertTrue(str(s.clean_csv).startswith(str(ROOT)))
    def test_family_counts_match_registry_training_rows(self):
        st = client.app.state.mmn
        for t, r in REG.items(): self.assertEqual(sum(st.family_counts[t].values()), r["n_rows_used"], t)
    def test_models_loaded_once_not_per_request(self):
        st = client.app.state.mmn; before = {k: id(v) for k, v in st.models.items()}
        for _ in range(3): client.post("/api/predict", json=dict(task="Sy_from_Su", inputs=dict(Su=500), family=STEEL))
        self.assertEqual(before, {k: id(v) for k, v in st.models.items()}); self.assertIs(st, client.app.state.mmn)
    def test_all_get_endpoints_return_strict_json(self):
        for p in ("/api/health", "/api/materials", "/api/properties", "/api/model-performance"): strict(client.get(p))

if __name__ == "__main__": unittest.main(verbosity=2)
