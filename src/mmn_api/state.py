"""Application state: everything is loaded ONCE at start-up and reused by all requests (no per-request disk access)."""
import json, logging, time, warnings
import joblib, numpy as np, pandas as pd, sklearn
from mmn.data import build_alternatives
from .config import Settings

log = logging.getLogger("mmn.api")
METRIC_FILES = dict(cv="metrics_cv_grouped.csv", holdout="metrics_holdout.csv", lofo="metrics_leave_one_family_out.csv",
                    shuffled="shuffled_target_check.csv", importance="permutation_importance.csv")

class AppState:
    def __init__(self, settings: Settings):
        self.settings = settings; self.started = time.time()
        self.clean = None; self.alts = None; self.search_text = None; self.records = None; self.family_defaults = {}; self.family_counts = {}
        self.registry = {}; self.models = {}; self.model_errors = {}; self.model_warnings = {}
        self.metrics = {}; self.metrics_error = None; self.data_error = None
        self._load()

    def _load(self):
        s = self.settings
        try:
            self.clean = pd.read_csv(s.clean_csv, encoding="utf-8")
            self.alts = build_alternatives(self.clean).set_index("alt_id", drop=False)
            self.records = self.clean.set_index("Record_ID", drop=False)
            self.search_text = (self.alts["name"] + " " + self.alts["also_listed_as"].apply(" ".join)).str.lower()
            fam = self.clean.groupby("Family")[["E","Ro","mu"]].median()
            self.family_defaults = {f: {k: float(fam.loc[f, k]) for k in ("E","Ro","mu")} for f in fam.index}
            log.info("dataset loaded: %d records, %d alternatives", len(self.clean), len(self.alts))
        except Exception as e:   # noqa
            self.data_error = f"{type(e).__name__}: {e}"; log.error("dataset failed to load: %s", self.data_error)
        try:
            self.registry = json.loads((s.models_dir/"model_registry.json").read_text(encoding="utf-8"))
        except Exception as e:   # noqa
            self.registry = {}; self.model_errors["_registry"] = f"{type(e).__name__}: {e}"; log.error("model registry failed: %s", e)
        for task in self.registry:
            try:
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    self.models[task] = joblib.load(s.models_dir/f"{task}.joblib")
                if w: self.model_warnings[task] = [str(x.message)[:300] for x in w]
            except Exception as e:   # noqa
                self.model_errors[task] = f"{type(e).__name__}: {str(e)[:300]}"; log.error("model %s failed to load: %s", task, self.model_errors[task])
        try:
            self.metrics = {k: pd.read_csv(s.reports_dir/fn, encoding="utf-8") for k, fn in METRIC_FILES.items()}
        except Exception as e:   # noqa
            self.metrics_error = f"{type(e).__name__}: {e}"; log.error("metrics failed to load: %s", self.metrics_error)
        if self.clean is not None and self.registry: self._family_counts()

    def _family_counts(self):
        """Training rows per task and family, using the same row filters as scripts/03_train_models.py (checked by a test against the registry)."""
        d = self.clean; nolim = ~d.Sy_is_spec_limit
        masks = {"Sy_from_Su": nolim, "Su_from_Sy": nolim, "A5_from_Su_Sy": nolim & d.A5.notna(), "Bhn_from_Su": d.Bhn.notna(), "Su_context_only": nolim, "Sy_context_only": nolim}
        self.family_counts = {t: d[m].Family.value_counts().to_dict() for t, m in masks.items() if t in self.registry}

    @property
    def data_ok(self): return self.data_error is None and self.alts is not None
    @property
    def sklearn_runtime(self): return sklearn.__version__
