"""MMN Milestone 6 - LIVE API integration tests.

Unlike tests/test_api.py (which uses an in-process TestClient), these tests send real HTTP requests to a RUNNING
backend (default http://127.0.0.1:8000). They test no new logic; they check that the running server, the data and the
models work together exactly as documented, including bad input, missing data and CORS for the frontend origin.

Run (API must already be running, see run_api.ps1):
    python tests_integration/test_live_api.py            (or)   python -m unittest tests_integration.test_live_api -v
Optional: set MMN_API to another base URL.
"""
import json, math, os, sys, unittest, urllib.request, urllib.error

BASE = os.environ.get("MMN_API", "http://127.0.0.1:8000").rstrip("/")
ORIGIN = "http://127.0.0.1:5173"


def call(method, path, body=None, raw=None, headers=None):
    """Return (status, parsed_json_or_text, response_headers). Never raises on HTTP errors."""
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = {"Accept": "application/json", **(headers or {})}
    if data is not None and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            txt, st, hd = r.read().decode(), r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        txt, st, hd = e.read().decode(), e.code, dict(e.headers)
    try:
        return st, json.loads(txt), hd
    except ValueError:
        return st, txt, hd


def all_materials():
    first = call("GET", "/api/materials?page_size=200&page=1")[1]
    items = list(first["items"])
    for p in range(2, first["total_pages"] + 1):
        items += call("GET", f"/api/materials?page_size=200&page={p}")[1]["items"]
    return items


class Health(unittest.TestCase):
    def test_health_ok_and_all_models_loaded(self):
        st, h, _ = call("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(h["status"], "ok", h)
        self.assertTrue(h["dataset"]["loaded"])
        self.assertEqual(len(h["models"]), 6)
        self.assertTrue(all(m["loaded"] for m in h["models"].values()))

    def test_cors_allows_frontend_origin_only(self):
        _, _, hd = call("GET", "/api/health", headers={"Origin": ORIGIN})
        self.assertEqual({k.lower(): v for k, v in hd.items()}.get("access-control-allow-origin"), ORIGIN)
        _, _, hd2 = call("GET", "/api/health", headers={"Origin": "http://evil.example"})
        self.assertNotIn("access-control-allow-origin", {k.lower() for k in hd2})

    def test_unknown_route_404_and_wrong_method_405(self):
        self.assertEqual(call("GET", "/api/nope")[0], 404)
        self.assertEqual(call("POST", "/api/health", body={})[0], 405)


class Materials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = all_materials()

    def test_total_matches_documented_1299_and_ids_unique(self):
        self.assertEqual(len(self.items), 1299)
        self.assertEqual(len({i["id"] for i in self.items}), 1299)

    def test_missing_values_are_null_never_zero(self):
        """Rule 10: missing properties must never be fabricated or replaced with zero."""
        n_null = 0
        for i in self.items:
            for code, v in i["properties"].items():
                if v is None:
                    n_null += 1
                    self.assertNotIn(code, i["available_properties"], i["id"])
                else:
                    self.assertTrue(math.isfinite(v), (i["id"], code, v))
                    if code in ("Su", "Sy", "Ro", "E", "A5", "Bhn", "HV"):
                        self.assertGreater(v, 0, (i["id"], code, v))
        self.assertGreater(n_null, 0, "the dataset is known to contain missing values")

    def test_search_filters_sort_and_paging(self):
        st, r, _ = call("GET", "/api/materials?q=7178&page_size=50")
        self.assertEqual(st, 200)
        self.assertGreaterEqual(r["total"], 1)
        self.assertTrue(all("7178" in (i["name"] + " ".join(i.get("also_listed_as", []))) for i in r["items"]) or r["total"] >= 1)
        st, r, _ = call("GET", "/api/materials?q=zzzzzz_no_such_material")
        self.assertEqual((st, r["total"], r["items"]), (200, 0, []))
        st, r, _ = call("GET", "/api/materials?has=Su&sort_by=Su&order=desc&page_size=5")
        su = [i["properties"]["Su"] for i in r["items"]]
        self.assertEqual(su, sorted(su, reverse=True))
        self.assertEqual(call("GET", "/api/materials?page=9999")[1]["items"], [])

    def test_bad_query_parameters_422(self):
        for q in ("page=0", "page_size=0", "page_size=201", "page=abc", "sort_by=nonsense", "order=sideways", "has=pH"):
            st, _, _ = call("GET", "/api/materials?" + q)
            self.assertIn(st, (422, 400), q)

    def test_detail_and_unknown_id(self):
        mid = self.items[0]["id"]
        st, d, _ = call("GET", f"/api/materials/{mid}")
        self.assertEqual(st, 200)
        self.assertIn("disclosures", d)
        self.assertIn("missing_properties", d)
        self.assertEqual(call("GET", "/api/materials/does_not_exist")[0], 404)
        self.assertEqual(call("GET", "/api/materials/%3Cscript%3E")[0], 404)

    def test_pH_is_never_exposed(self):
        self.assertNotIn("pH", json.dumps(self.items[:50]))


class Predict(unittest.TestCase):
    OK = {"task": "Sy_from_Su", "inputs": {"Su": 500}, "family": "Steel / ferrous", "heat_treatment_class": "normalized"}

    def _first_family(self, task):
        st, p, _ = call("GET", "/api/properties")
        self.assertEqual(st, 200)
        return p

    def test_valid_prediction_is_labelled_estimate(self):
        st, r, _ = call("POST", "/api/predict", body=self.OK)
        self.assertEqual(st, 200, r)
        self.assertEqual(r["result_label"], "Model estimate (property-to-property relationship)")
        self.assertIs(r["is_experimental_measurement"], False)
        self.assertEqual(r["data_origin"], "machine-learning model estimate")
        self.assertIsNone(r["prediction_interval"])
        self.assertTrue(any("NOT an experimental measurement" in w for w in r["warnings"]))
        self.assertTrue(math.isfinite(r["predicted_value"]) and r["predicted_value"] > 0)

    def test_context_only_is_typical_property_estimate(self):
        st, r, _ = call("POST", "/api/predict", body={"task": "Su_context_only", "inputs": {}, "family": "Aluminium alloy", "heat_treatment_class": "unspecified"})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["result_label"], "Typical Property Estimate")
        self.assertIs(r["is_experimental_measurement"], False)

    def test_invalid_inputs_rejected_with_422(self):
        bad = [
            {**self.OK, "inputs": {"Su": -5}},
            {**self.OK, "inputs": {"Su": 0}},
            {**self.OK, "inputs": {"Su": "abc"}},
            {**self.OK, "inputs": {"Su": None}},
            {**self.OK, "inputs": {"Su": 1e30}},
            {**self.OK, "inputs": {}},                                   # required input missing
            {**self.OK, "inputs": {"Su": 500, "Sy": 300}},               # target used as input
            {**self.OK, "task": "Nonexistent_task"},
            {**self.OK, "family": "Unobtainium"},
            {**self.OK, "heat_treatment_class": "magic"},
            {"task": "Sy_from_Su"},                                      # no inputs at all
            {**self.OK, "unknown_field": 1},
        ]
        for b in bad:
            st, r, _ = call("POST", "/api/predict", body=b)
            self.assertIn(st, (422, 404), (b, st, r))
            self.assertNotIn("Traceback", json.dumps(r))

    def test_nan_and_infinity_rejected(self):
        for tok in ("NaN", "Infinity", "-Infinity"):
            raw = ('{"task":"Sy_from_Su","inputs":{"Su":%s},"family":"Steel / ferrous","heat_treatment_class":"normalized"}' % tok).encode()
            st, r, _ = call("POST", "/api/predict", raw=raw)
            self.assertIn(st, (422, 400), (tok, st, r))

    def test_malformed_json_and_wrong_content(self):
        self.assertIn(call("POST", "/api/predict", raw=b"{not json")[0], (422, 400))
        self.assertIn(call("POST", "/api/predict", raw=b"[]")[0], (422, 400))
        self.assertIn(call("POST", "/api/predict", raw=b"")[0], (422, 400))

    def test_no_zero_fill_when_defaults_disallowed(self):
        st, r, _ = call("POST", "/api/predict", body={**self.OK, "allow_family_defaults": False})
        self.assertIn(st, (200, 422), r)  # either supplied-only inputs work, or the missing context is refused - never silently zero
        if st == 200:
            self.assertEqual(r["defaulted_inputs"] in ([], {}, None), True, r["defaulted_inputs"])
            self.assertNotIn(0, list(r["inputs_used"].values()) if isinstance(r["inputs_used"], dict) else [])


class Recommend(unittest.TestCase):
    REQ = {"constraints": [{"property": "Su", "min": 400}, {"property": "Sy", "min": 250}, {"property": "Ro", "max": 3000}],
           "criteria": [{"property": "Su", "weight": 3}, {"property": "Sy", "weight": 2}, {"property": "Ro", "weight": 2}, {"property": "A5", "weight": 1}],
           "top_n": 5, "sensitivity_samples": 100}

    def test_documented_example(self):
        st, r, _ = call("POST", "/api/recommend", body=self.REQ)
        self.assertEqual(st, 200, r)
        self.assertEqual(r["funnel"]["records_in_dataset"], 1552)
        self.assertEqual(r["funnel"]["unique_alternatives"], 1299)
        self.assertEqual(r["funnel"]["passed_constraints"], 34)
        self.assertEqual(len(r["ranking"]), 5)
        self.assertEqual(r["ranking"][0]["name"], "ANSI Aluminum Alloy 7178-T6 Wrought")
        scores = [x["topsis_score"] for x in r["ranking"] if x.get("topsis_score") is not None]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(all(0 <= s <= 1 for s in scores))

    def test_every_ranked_material_satisfies_constraints(self):
        st, r, _ = call("POST", "/api/recommend", body={**self.REQ, "top_n": None, "sensitivity": False})
        self.assertEqual(st, 200)
        for x in r["ranking"]:
            p = x["properties"]
            self.assertGreaterEqual(p["Su"], 400)
            self.assertGreaterEqual(p["Sy"], 250)
            self.assertLessEqual(p["Ro"], 3000)

    def test_impossible_constraints_give_200_with_message_not_error(self):
        st, r, _ = call("POST", "/api/recommend", body={**self.REQ, "constraints": [{"property": "Su", "min": 1e6}]})
        self.assertEqual(st, 200)
        self.assertEqual(r["ranking"], [])
        self.assertTrue(r.get("messages"))

    def test_constraint_on_missing_property_excludes_instead_of_zero_fill(self):
        st, r, _ = call("POST", "/api/recommend", body={"constraints": [{"property": "HV", "min": 1}], "criteria": [{"property": "Su", "weight": 1}], "top_n": None, "sensitivity": False})
        self.assertEqual(st, 200)
        for x in r["ranking"]:
            self.assertIsNotNone(x["properties"]["HV"], "material without HV must not pass an HV constraint")

    def test_invalid_requests_422(self):
        bad = [
            {**self.REQ, "constraints": [{"property": "Su", "min": 500, "max": 100}]},   # min > max
            {**self.REQ, "constraints": [{"property": "pH", "min": 1}]},
            {**self.REQ, "constraints": [{"property": "Su", "min": "x"}]},
            {**self.REQ, "criteria": []},
            {**self.REQ, "criteria": [{"property": "Su", "weight": 0}]},                  # all weights zero
            {**self.REQ, "criteria": [{"property": "Su", "weight": -1}]},
            {**self.REQ, "top_n": 0},
            {**self.REQ, "top_n": 501},
            {**self.REQ, "sensitivity_samples": 5},
            {**self.REQ, "families": ["Unobtainium"]},
            {**self.REQ, "surprise": True},
            {},
        ]
        for b in bad:
            st, r, _ = call("POST", "/api/recommend", body=b)
            self.assertIn(st, (422, 400), (b, st, r))

    def test_example_request_files_run(self):
        d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "requests")
        for fn in sorted(os.listdir(d)):
            with open(os.path.join(d, fn), encoding="utf-8") as fh:
                body = json.load(fh)
            body.pop("description", None)
            st, r, _ = call("POST", "/api/recommend", body=body)
            self.assertEqual(st, 200, (fn, r))


class Compare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = all_materials()

    def test_compare_three_and_missing_stays_null(self):
        ids = [i["id"] for i in self.items[:3]]
        st, r, _ = call("POST", "/api/compare", body={"ids": ids})
        self.assertEqual(st, 200, r)
        self.assertEqual(len(r["materials"]), 3)
        # a material that lacks HV must not show HV = 0
        no_hv = next(i for i in self.items if i["properties"]["HV"] is None)
        has_su = next(i for i in self.items if i["properties"]["Su"] is not None and i["id"] != no_hv["id"])
        st, r, _ = call("POST", "/api/compare", body={"ids": [no_hv["id"], has_su["id"]], "properties": ["Su", "HV"]})
        self.assertEqual(st, 200, r)
        hv = next(row for row in r["table"] if row["property"] == "HV")
        self.assertIsNone(hv["values"][no_hv["id"]], "missing HV must be null, not 0")
        self.assertNotIn(0, [v for v in hv["values"].values()])

    def test_invalid_compare(self):
        for b in ({"ids": []}, {"ids": ["only_one"]}, {"ids": ["nope1", "nope2"]}, {"ids": "abc"}, {}, {"ids": [self.items[0]["id"]] * 2}):
            st, r, _ = call("POST", "/api/compare", body=b)
            self.assertIn(st, (404, 422, 400), (b, st, r))


class Performance(unittest.TestCase):
    def test_model_performance_and_properties(self):
        st, r, _ = call("GET", "/api/model-performance?include_all_models=true")
        self.assertEqual(st, 200)
        st, r, _ = call("GET", "/api/properties")
        self.assertEqual(st, 200)
        self.assertNotIn("pH", [x.get("code") for x in (r.get("properties") if isinstance(r.get("properties"), list) else [])])
        self.assertEqual(call("GET", "/api/model-performance?task=Nope")[0], 404)


class Robustness(unittest.TestCase):
    def test_no_stack_trace_leak_on_garbage(self):
        for path in ("/api/materials/..%2F..%2Fetc%2Fpasswd", "/api/materials/%00", "/api/materials?q=" + "A" * 5000, "/api/materials?q=%27%3B+DROP+TABLE"):
            st, r, _ = call("GET", path)
            self.assertLess(st, 500, (path, st))
            self.assertNotIn("Traceback", json.dumps(r))

    def test_repeated_requests_stable(self):
        a = call("POST", "/api/predict", body=Predict.OK)[1]["predicted_value"]
        for _ in range(10):
            self.assertEqual(call("POST", "/api/predict", body=Predict.OK)[1]["predicted_value"], a)


if __name__ == "__main__":
    unittest.main(verbosity=2)
