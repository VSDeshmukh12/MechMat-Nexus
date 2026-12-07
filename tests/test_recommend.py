"""Automated tests for the MMN recommendation engine.   Run from the project folder:  python -m unittest discover -s tests -v"""
import json, math, pathlib, sys, unittest
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"src"))
from mmn.data import build_alternatives, load_alternatives
from mmn.recommend import recommend, RequestError, RecommendationRequest
from mmn.topsis import topsis, normalize_weights, competition_ranks, competition_ranks_fast
from mmn.sensitivity import run_sensitivity

def mk_clean(rows):
    """rows: dicts with any of Material_full, Std, Family, Su, Sy, A5, Bhn, HV, E, Ro, spec(bool). Returns cleaned-schema DataFrame."""
    out = []
    for i, r in enumerate(rows):
        out.append(dict(Record_ID=f"R{i}", Std=r.get("Std","ANSI"), Material_full=r.get("Material_full", f"Mat{i}"), Family=r.get("Family","Steel / ferrous"),
                        HT_class="unspecified", Sy_is_spec_limit=r.get("spec", False), Sy_gt_Su_flag=False,
                        Su=r.get("Su"), Sy=r.get("Sy"), A5=r.get("A5"), Bhn=r.get("Bhn"), HV=r.get("HV"), E=r.get("E",206000), Ro=r.get("Ro",7850)))
    return pd.DataFrame(out).astype({c: float for c in ["Su","Sy","A5","Bhn","HV","E","Ro"]})
def alts(rows): return build_alternatives(mk_clean(rows))
def ranked_names(res): return [x["name"] for x in res["ranking"]]
REAL = load_alternatives(); RAW = pd.read_csv(ROOT/"data/processed/materials_clean.csv").set_index("Record_ID")

class TestTopsisMath(unittest.TestCase):
    def test_matches_independent_hand_calculation(self):
        X = [[250,16,12],[200,16,8],[300,32,16],[275,32,8]]; w = [0.3,0.4,0.3]; benefit = [True, False, True]
        # independent plain-python TOPSIS
        n, m = len(X), len(X[0]); norm = [math.sqrt(sum(X[i][j]**2 for i in range(n))) for j in range(m)]
        V = [[w[j]*X[i][j]/norm[j] for j in range(m)] for i in range(n)]
        best = [max(V[i][j] for i in range(n)) if benefit[j] else min(V[i][j] for i in range(n)) for j in range(m)]
        worst = [min(V[i][j] for i in range(n)) if benefit[j] else max(V[i][j] for i in range(n)) for j in range(m)]
        exp = []
        for i in range(n):
            sp = math.sqrt(sum((V[i][j]-best[j])**2 for j in range(m))); sm = math.sqrt(sum((V[i][j]-worst[j])**2 for j in range(m))); exp.append(sm/(sp+sm))
        got = topsis(X, w, benefit)["closeness"]
        np.testing.assert_allclose(got, exp, rtol=1e-12)
    def test_dominant_alternative_ranks_first_and_dominated_last(self):
        c = topsis([[10,1],[5,5],[1,10]], [.5,.5], [True, False])["closeness"]
        self.assertEqual(int(np.argmax(c)), 0); self.assertEqual(int(np.argmin(c)), 2); self.assertAlmostEqual(c[0], 1.0); self.assertAlmostEqual(c[2], 0.0)
    def test_benefit_vs_cost_reverses_order(self):
        X = [[1],[2],[3]]
        self.assertEqual(list(np.argsort(-topsis(X,[1],[True])["closeness"])), [2,1,0])
        self.assertEqual(list(np.argsort(-topsis(X,[1],[False])["closeness"])), [0,1,2])
    def test_rejects_nan_and_inf(self):
        for bad in (np.nan, np.inf): 
            with self.assertRaises(ValueError): topsis([[1,2],[3,bad]], [1,1], [True,True])
    def test_single_candidate_and_identical_candidates_give_undefined_not_zero(self):
        for X in ([[5,5]], [[5,5],[5,5],[5,5]]):
            c = topsis(X, [1,1], [True,True])["closeness"]; self.assertTrue(np.all(np.isnan(c)))
    def test_ranking_scale_invariance_per_criterion(self):
        X = np.array([[250.,16],[200,16],[300,32],[275,32]]); a = topsis(X,[1,1],[True,False])["closeness"]; b = topsis(X*np.array([1000.,0.001]),[1,1],[True,False])["closeness"]
        np.testing.assert_allclose(a, b)

class TestWeights(unittest.TestCase):
    def test_normalisation_and_scale_invariance(self):
        np.testing.assert_allclose(normalize_weights([2,2,4]), [.25,.25,.5]); np.testing.assert_allclose(normalize_weights([20,20,40]), [.25,.25,.5])
    def test_invalid_weights(self):
        for bad in ([0,0], [-1,2], [np.nan,1], [], [np.inf,1]):
            with self.assertRaises(ValueError): normalize_weights(bad)
    def test_zero_weight_criterion_has_no_effect(self):
        X = [[250,16],[200,16],[300,32]]; a = topsis(X,[1,0],[True,False])["closeness"]; b = topsis([[x[0]] for x in X],[1],[True])["closeness"]; np.testing.assert_allclose(a, b)
    def test_weight_all_on_one_criterion_orders_by_that_criterion(self):
        A = alts([dict(Su=500,Ro=8000),dict(Su=600,Ro=9000),dict(Su=400,Ro=7000)])
        r = recommend(A, dict(criteria=[dict(property="Su",weight=1),dict(property="Ro",weight=0)], sensitivity=False)); self.assertEqual([x["properties"]["Su"] for x in r["ranking"]], [600,500,400])
    def test_changing_weights_can_change_winner(self):
        A = alts([dict(Su=900,Ro=9000),dict(Su=500,Ro=5000)])      # strong+heavy vs weak+light
        s = recommend(A, dict(criteria=[dict(property="Su",weight=10),dict(property="Ro",weight=1)], sensitivity=False))["ranking"][0]["properties"]["Su"]
        d = recommend(A, dict(criteria=[dict(property="Su",weight=1),dict(property="Ro",weight=10)], sensitivity=False))["ranking"][0]["properties"]["Su"]
        self.assertEqual((s, d), (900, 500))
    def test_direction_override(self):
        A = alts([dict(Su=500,E=100000),dict(Su=500,E=200000)])
        hi = recommend(A, dict(criteria=[dict(property="E")], sensitivity=False))["ranking"][0]["properties"]["E"]
        lo = recommend(A, dict(criteria=[dict(property="E", direction="cost")], sensitivity=False))["ranking"][0]["properties"]["E"]; self.assertEqual((hi, lo), (200000, 100000))

class TestConstraints(unittest.TestCase):
    def setUp(self): self.A = alts([dict(Su=300,Ro=7000,A5=10),dict(Su=400,Ro=7500,A5=20),dict(Su=500,Ro=8000,A5=30),dict(Su=600,Ro=9000,A5=5)])
    def run_(self, cons, crit=None): return recommend(self.A, dict(constraints=cons, criteria=crit or [dict(property="Su")], sensitivity=False, include_excluded=True))
    def test_min_boundary_is_inclusive(self): self.assertEqual(sorted(x["properties"]["Su"] for x in self.run_([dict(property="Su",min=400)])["ranking"]), [400,500,600])
    def test_max_boundary_is_inclusive(self): self.assertEqual(sorted(x["properties"]["Ro"] for x in self.run_([dict(property="Ro",max=8000)])["ranking"]), [7000,7500,8000])
    def test_combined_constraints_and_exclusion_reasons(self):
        r = self.run_([dict(property="Su",min=400), dict(property="Ro",max=8000), dict(property="A5",min=15)])
        self.assertEqual(sorted(x["properties"]["Su"] for x in r["ranking"]), [400,500]); self.assertEqual(r["funnel"]["failed_constraints"], 2)
        self.assertTrue(all(e["reasons"] for e in r["excluded"]))
    def test_every_returned_item_satisfies_every_constraint(self):
        for x in self.run_([dict(property="Su",min=400), dict(property="Ro",max=8000)])["ranking"]:
            self.assertGreaterEqual(x["properties"]["Su"], 400); self.assertLessEqual(x["properties"]["Ro"], 8000); self.assertTrue(all(k["satisfied"] for k in x["constraints_satisfied"]))
    def test_excluded_materials_do_not_influence_scores_of_survivors(self):
        base = recommend(alts([dict(Su=500,Ro=8000),dict(Su=450,Ro=7000)]), dict(constraints=[dict(property="Su",min=400)], criteria=[dict(property="Su"),dict(property="Ro")], sensitivity=False))
        more = recommend(alts([dict(Su=500,Ro=8000),dict(Su=450,Ro=7000),dict(Su=50,Ro=100000)]), dict(constraints=[dict(property="Su",min=400)], criteria=[dict(property="Su"),dict(property="Ro")], sensitivity=False))
        self.assertEqual([x["topsis_score"] for x in base["ranking"]], [x["topsis_score"] for x in more["ranking"]])
    def test_no_survivors_gives_message_not_crash(self):
        r = self.run_([dict(property="Su",min=10_000)]); self.assertEqual(r["ranking"], []); self.assertTrue(r["messages"])
    def test_invalid_requests(self):
        bad = [dict(criteria=[]), dict(criteria=[dict(property="Foo")]), dict(criteria=[dict(property="Su")], constraints=[dict(property="Su",min=5,max=1)]),
               dict(criteria=[dict(property="Su")], constraints=[dict(property="pH",min=1)]), dict(criteria=[dict(property="Su",weight=0)]),
               dict(criteria=[dict(property="Su",weight=-1)]), dict(criteria=[dict(property="Su"),dict(property="Su")]), dict(criteria=[dict(property="Su")], constraints=[dict(property="Su")]),
               dict(criteria=[dict(property="Su")], families=["Unobtainium"]), dict(criteria=[dict(property="Su",direction="sideways")]), dict(criteria=[dict(property="Su")], top_n=0),
               dict(criteria=[dict(property="Su", weight=float("nan"))])]
        for b in bad:
            with self.subTest(b=b), self.assertRaises(RequestError): recommend(self.A, b)
    def test_pH_is_not_a_selectable_property(self):
        with self.assertRaises(RequestError): recommend(self.A, dict(criteria=[dict(property="pH")]))

class TestMissingValues(unittest.TestCase):
    def setUp(self): self.A = alts([dict(Su=500,Bhn=150),dict(Su=600),dict(Su=700,Bhn=200),dict(Su=550,Bhn=100)])
    def test_missing_constraint_property_excludes_candidate_with_clear_reason(self):
        r = recommend(self.A, dict(constraints=[dict(property="Bhn",min=90)], criteria=[dict(property="Su")], sensitivity=False, include_excluded=True))
        self.assertEqual(r["funnel"]["excluded_only_because_property_missing"], 1); self.assertEqual(len(r["ranking"]), 3)
        self.assertIn("not available", r["excluded"][0]["reasons"][0])
    def test_missing_ranking_criterion_means_not_ranked_and_never_zero_filled(self):
        r = recommend(self.A, dict(criteria=[dict(property="Su"), dict(property="Bhn")], sensitivity=False))
        self.assertEqual(r["total_ranked"], 3); self.assertEqual([n["missing_criteria"] for n in r["not_rankable"]], [["Bhn"]])
        self.assertNotIn(600, [x["properties"]["Su"] for x in r["ranking"]])
        # zero-filling would have changed the ranking outcome; engine must equal the complete-case result
        complete = alts([dict(Su=500,Bhn=150),dict(Su=700,Bhn=200),dict(Su=550,Bhn=100)])
        r2 = recommend(complete, dict(criteria=[dict(property="Su"), dict(property="Bhn")], sensitivity=False)); self.assertEqual([x["topsis_score"] for x in r["ranking"]], [x["topsis_score"] for x in r2["ranking"]])
    def test_ranking_on_complete_criteria_keeps_candidate_with_other_missing_values(self):
        r = recommend(self.A, dict(criteria=[dict(property="Su")], sensitivity=False)); self.assertEqual(r["total_ranked"], 4)
    def test_input_dataframe_is_not_mutated_and_no_nan_replaced(self):
        before = self.A.copy(deep=True); recommend(self.A, dict(criteria=[dict(property="Su"), dict(property="Bhn")])); pd.testing.assert_frame_equal(before, self.A)
    def test_sy_specification_limit_is_treated_as_missing(self):
        A = alts([dict(Su=270,Sy=280,spec=True),dict(Su=400,Sy=300)])
        self.assertTrue(A[A.Su==270].Sy.isna().all())
        r = recommend(A, dict(constraints=[dict(property="Sy",min=250)], criteria=[dict(property="Su")], sensitivity=False)); self.assertEqual(r["total_ranked"], 1)
    def test_all_candidates_missing_criterion_gives_message(self):
        r = recommend(alts([dict(Su=1),dict(Su=2)]), dict(criteria=[dict(property="HV")], sensitivity=False)); self.assertEqual(r["ranking"], []); self.assertTrue(r["messages"])

class TestDuplicates(unittest.TestCase):
    def test_identical_property_vectors_collapse_to_one_alternative_keeping_aliases(self):
        A = alts([dict(Std="GOST",Material_full="GOST 45",Su=600,Sy=355), dict(Std="ANSI",Material_full="ANSI 1045",Su=600,Sy=355), dict(Std="DIN",Material_full="DIN C45",Su=600,Sy=355), dict(Su=650,Sy=400)])
        self.assertEqual(len(A), 2); row = A[A.n_records == 3].iloc[0]
        self.assertEqual(row["name"], "ANSI 1045"); self.assertEqual(sorted(row["also_listed_as"]), ["DIN C45", "GOST 45"]); self.assertEqual(row["standards"], ["ANSI","DIN","GOST"])
    def test_duplicates_appear_once_in_ranking(self):
        A = alts([dict(Material_full="A",Su=600),dict(Material_full="B",Su=600),dict(Material_full="C",Su=500)])
        r = recommend(A, dict(criteria=[dict(property="Su")], sensitivity=False)); self.assertEqual(r["total_ranked"], 2); self.assertEqual(r["ranking"][0]["n_dataset_records"], 2)
    def test_duplicates_do_not_change_scores_of_others(self):
        one = alts([dict(Su=600,Ro=8000),dict(Su=500,Ro=7000)]); many = alts([dict(Su=600,Ro=8000),dict(Su=600,Ro=8000),dict(Su=600,Ro=8000),dict(Su=500,Ro=7000)])
        q = dict(criteria=[dict(property="Su"),dict(property="Ro")], sensitivity=False)
        self.assertEqual([x["topsis_score"] for x in recommend(one,q)["ranking"]], [x["topsis_score"] for x in recommend(many,q)["ranking"]])
    def test_same_display_name_different_values_stay_separate_and_unique(self):
        A = alts([dict(Material_full="Grey cast iron",Su=150),dict(Material_full="Grey cast iron",Su=350)]); self.assertEqual(len(A), 2); self.assertTrue(A["name"].is_unique)
    def test_real_dataset_dedup_integrity(self):
        self.assertEqual(int(REAL.n_records.sum()), 1552); self.assertLess(len(REAL), 1552); self.assertTrue(REAL.alt_id.is_unique and REAL.name.is_unique)
        ids = [i for L in REAL.record_ids for i in L]; self.assertEqual(len(ids), len(set(ids)))
        for _, a in REAL.iterrows():   # every merged record really has identical Su/E/Ro in the raw cleaned data
            sub = RAW.loc[a.record_ids]; self.assertEqual(sub.Su.nunique(), 1); self.assertEqual(sub.Ro.nunique(), 1); self.assertEqual(sub.E.nunique(), 1)
    def test_real_dataset_sy_spec_limit_rows_have_no_sy(self):
        lim = RAW[RAW.Sy_is_spec_limit].index
        for rid in lim: self.assertTrue(pd.isna(REAL[REAL.record_ids.apply(lambda L: rid in L)].Sy.iloc[0]))

class TestRankingBehaviour(unittest.TestCase):
    def test_ties_share_rank(self):
        r = recommend(alts([dict(Su=500,Sy=300),dict(Su=500,Sy=400),dict(Su=400,Sy=300)]), dict(criteria=[dict(property="Su")], sensitivity=False))
        self.assertEqual([x["rank"] for x in r["ranking"]], [1,1,3]); self.assertEqual(competition_ranks([.9,.9,.5]).tolist(), [1,1,3])
    def test_ordering_is_deterministic(self):
        q = dict(criteria=[dict(property="Su"),dict(property="Ro")], sensitivity=False); a = recommend(REAL, q); b = recommend(REAL, q); self.assertEqual(ranked_names(a), ranked_names(b))
    def test_single_candidate_returns_na_score_and_message(self):
        r = recommend(alts([dict(Su=500)]), dict(criteria=[dict(property="Su")], sensitivity=False)); x = r["ranking"][0]
        self.assertIsNone(x["topsis_score"]); self.assertEqual(x["rank"], 1); self.assertTrue(r["messages"])
    def test_identical_candidates_are_all_tied_with_na_scores(self):
        r = recommend(alts([dict(Su=500,Sy=1),dict(Su=500,Sy=2)]), dict(criteria=[dict(property="Su")], sensitivity=False)); self.assertTrue(all(x["topsis_score"] is None and x["rank"]==1 for x in r["ranking"]))
    def test_top_n_limits_output_but_reports_total(self):
        r = recommend(REAL, dict(criteria=[dict(property="Su")], top_n=3, sensitivity=False)); self.assertEqual(len(r["ranking"]), 3); self.assertGreater(r["total_ranked"], 3)
    def test_family_filter(self):
        r = recommend(REAL, dict(criteria=[dict(property="Su")], families=["Aluminium alloy"], top_n=None, sensitivity=False)); self.assertTrue(all(x["family"] == "Aluminium alloy" for x in r["ranking"]))
    def test_derived_specific_strength_equals_su_over_density(self):
        r = recommend(REAL, dict(criteria=[dict(property="Su_per_Ro")], top_n=5, sensitivity=False))
        for x in r["ranking"]: self.assertAlmostEqual(x["properties"]["Su_per_Ro"], x["properties"]["Su"]/x["properties"]["Ro"]*1000)

class TestRealDataRecommendation(unittest.TestCase):
    REQ = dict(constraints=[dict(property="Su",min=400), dict(property="Sy",min=250), dict(property="Ro",max=3000)],
               criteria=[dict(property="Su",weight=3), dict(property="Sy",weight=2), dict(property="Ro",weight=2), dict(property="A5",weight=1)], top_n=None, include_excluded=True)
    def test_results_verified_against_raw_records(self):
        r = recommend(REAL, self.REQ); self.assertGreater(len(r["ranking"]), 5)
        for x in r["ranking"]:
            raw = RAW.loc[REAL[REAL.alt_id == x["alt_id"]].record_ids.iloc[0][0]]
            self.assertEqual(x["properties"]["Su"], raw.Su); self.assertEqual(x["properties"]["Ro"], raw.Ro)
            self.assertGreaterEqual(raw.Su, 400); self.assertGreaterEqual(raw.Sy, 250); self.assertLessEqual(raw.Ro, 3000)
    def test_nothing_that_passes_is_wrongly_excluded(self):
        r = recommend(REAL, self.REQ); ranked_ids = {x["alt_id"] for x in r["ranking"]} | {n["alt_id"] for n in r["not_rankable"]}
        ok = REAL[(REAL.Su>=400)&(REAL.Sy>=250)&(REAL.Ro<=3000)]; self.assertEqual(set(ok.alt_id), ranked_ids)
    def test_funnel_adds_up(self):
        f = recommend(REAL, self.REQ)["funnel"]
        self.assertEqual(f["unique_alternatives"], f["excluded_by_family_filter"]+f["failed_constraints"]+f["excluded_only_because_property_missing"]+f["passed_constraints"])
        self.assertEqual(f["passed_constraints"], f["ranked"]+f["not_ranked_missing_criterion_values"])
    def test_output_is_json_safe_and_contains_disclosures_and_no_predictions(self):
        r = recommend(REAL, dict(self.REQ, top_n=5)); s = json.dumps(r, allow_nan=False)
        self.assertIn("minimum-specified or typical", s); self.assertNotIn('"pH"', s); self.assertTrue(all(x["data_source"] == "dataset values (no predictions)" for x in r["ranking"]))
    def test_missing_hardness_materials_are_reported_not_guessed(self):
        r = recommend(REAL, dict(constraints=[dict(property="Bhn",min=150)], criteria=[dict(property="Su")], sensitivity=False))
        self.assertGreater(r["funnel"]["excluded_only_because_property_missing"], 500); self.assertTrue(all(x["properties"]["Bhn"] >= 150 for x in r["ranking"]))
    def test_explanations_present(self):
        for x in recommend(REAL, dict(self.REQ, top_n=5))["ranking"]: self.assertIn("Ranked #", x["explanation"]); self.assertIn("mandatory", x["explanation"])

class TestSensitivity(unittest.TestCase):
    def setUp(self):
        self.req = dict(constraints=[dict(property="Su",min=400),dict(property="Ro",max=3000)], criteria=[dict(property="Su",weight=3),dict(property="Sy",weight=2),dict(property="A5",weight=1)], top_n=5, sensitivity_samples=300)
    def test_reproducible_with_seed_and_changes_with_other_seed(self):
        a = recommend(REAL, self.req)["sensitivity"]; b = recommend(REAL, self.req)["sensitivity"]; c = recommend(REAL, dict(self.req, sensitivity_seed=7))["sensitivity"]
        self.assertEqual(a, b); self.assertNotEqual(a["monte_carlo"], c["monte_carlo"])
    def test_sweep_at_base_weight_equals_base_ranking_and_extremes_use_one_criterion(self):
        r = recommend(REAL, self.req); s = r["sensitivity"]["one_at_a_time"]["Su"]
        self.assertEqual(set(s["weights"][:1]), {0.0}); self.assertEqual(s["weights"][-1], 1.0)
        # weight 1 on Su: leader(s) must have maximum Su among the ranked candidates
        top_su = max(x["properties"]["Su"] for x in recommend(REAL, dict(self.req, top_n=None, sensitivity=False))["ranking"])
        leaders = s["leader_at_weight"][-1]; names = {x["name"]: x["properties"]["Su"] for x in recommend(REAL, dict(self.req, top_n=None, sensitivity=False))["ranking"]}
        self.assertTrue(all(names[n] == top_su for n in leaders))
    def test_monte_carlo_fields_valid(self):
        for x in recommend(REAL, self.req)["sensitivity"]["monte_carlo"]["stability"]:
            self.assertTrue(0 <= x["share_rank1"] <= x["share_top3"] <= 1); self.assertLessEqual(x["rank_min"], x["rank_median"]); self.assertLessEqual(x["rank_median"], x["rank_max"])
    def test_rank1_shares_cover_all_samples(self):
        A = alts([dict(Su=900,Ro=9000),dict(Su=500,Ro=5000),dict(Su=700,Ro=7000)]); r = recommend(A, dict(criteria=[dict(property="Su"),dict(property="Ro")], sensitivity_samples=200))
        self.assertGreaterEqual(sum(x["share_rank1"] for x in r["sensitivity"]["monte_carlo"]["stability"]), 1.0 - 1e-9)
    def test_not_available_cases(self):
        self.assertFalse(recommend(REAL, dict(criteria=[dict(property="Su")]))["sensitivity"]["available"])                     # one criterion
        self.assertFalse(recommend(alts([dict(Su=5,Ro=1)]), dict(criteria=[dict(property="Su"),dict(property="Ro")]))["sensitivity"]["available"])   # one candidate
    def test_fast_rank_equals_slow_rank(self):
        rng = np.random.default_rng(0); s = np.round(rng.random(200), 2); np.testing.assert_array_equal(competition_ranks(s), competition_ranks_fast(s))

if __name__ == "__main__": unittest.main(verbosity=2)
