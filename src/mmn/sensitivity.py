"""Weight-sensitivity analysis for TOPSIS rankings.
Experimental dataset-level analysis: it shows how rankings react to the CRITERION WEIGHTS only. It is NOT a confidence interval and
does not model uncertainty in the property values themselves."""
import numpy as np
from .topsis import closeness_from_normalized, competition_ranks, competition_ranks_fast

def _ranks(R, w, benefit):
    c, _, _ = closeness_from_normalized(R, w, benefit)
    return competition_ranks(c)

def run_sensitivity(R, weights, benefit, names, criteria, base_closeness, k=5, n_samples=1000, seed=42, concentration=20.0, grid=11):
    """R: normalised matrix of the ranked candidates; weights: normalised base weights; criteria: list of property codes."""
    R = np.asarray(R, float); w0 = np.asarray(weights, float); benefit = np.asarray(benefit, bool)
    names = list(names); n = len(names)
    eff = [j for j in range(len(w0)) if w0[j] > 0]
    if n < 2: return dict(available=False, reason="Only one candidate was ranked, so there is no ranking to perturb.")
    if len(eff) < 2: return dict(available=False, reason="Only one criterion has a positive weight; changing weights cannot change the order.")
    base_rank = competition_ranks(base_closeness)
    top_idx = [i for i in np.argsort(base_rank, kind="stable")[:k]]
    out = dict(available=True, method=dict(
        description="One-at-a-time weight sweep and random weight perturbation (Dirichlet). Experimental; not a confidence interval; ignores uncertainty in property values.",
        n_samples=int(n_samples), seed=int(seed), concentration=float(concentration), sweep_grid=[round(x,3) for x in np.linspace(0,1,grid)]),
        tracked=[names[i] for i in top_idx])
    # ---- one-at-a-time sweep ----
    oat = {}
    for j in eff:
        ws = list(np.linspace(0, 1, grid)); ranks = {names[i]: [] for i in top_idx}; leaders = []
        for x in ws:
            w = w0.copy(); rest = 1.0 - w0[j]
            w = w0 * ((1.0 - x) / rest); w[j] = x
            r = _ranks(R, w, benefit)
            for i in top_idx: ranks[names[i]].append(int(r[i]))
            leaders.append([names[i] for i in np.flatnonzero(r == 1)][:3])
        base_leader = names[top_idx[0]]
        stays = [round(float(x),3) for x, L in zip(ws, leaders) if base_leader in L]
        oat[criteria[j]] = dict(weights=[round(float(x),3) for x in ws], rank_of_tracked=ranks, leader_at_weight=leaders,
                                base_weight=round(float(w0[j]),4), base_leader_first_at_weights=stays)
    out["one_at_a_time"] = oat
    # ---- Monte Carlo perturbation around the base weights ----
    rng = np.random.default_rng(seed); alpha = w0[eff] * concentration
    samples = rng.dirichlet(alpha, size=n_samples)
    rk = np.empty((n_samples, n), dtype=int)
    for s in range(n_samples):
        w = np.zeros_like(w0); w[eff] = samples[s]
        c, _, _ = closeness_from_normalized(R, w, benefit); rk[s] = competition_ranks_fast(c) if not np.all(np.isnan(c)) else 1
    stab = []
    for i in top_idx:
        col = rk[:, i]
        stab.append(dict(name=names[i], base_rank=int(base_rank[i]), share_rank1=round(float((col == 1).mean()), 4),
                         share_top3=round(float((col <= 3).mean()), 4), rank_min=int(col.min()), rank_p05=float(np.percentile(col, 5)),
                         rank_median=float(np.median(col)), rank_p95=float(np.percentile(col, 95)), rank_max=int(col.max())))
    out["monte_carlo"] = dict(stability=stab, note="Ties count as shared rank, so rank-1 shares of tied candidates can add to more than 100%.")
    lead = stab[0]
    out["summary"] = (f"Across {n_samples} random weight sets close to yours, '{lead['name']}' (rank {lead['base_rank']} with your weights) "
                      f"ranked first in {lead['share_rank1']*100:.0f}% and in the top 3 in {lead['share_top3']*100:.0f}% of them.")
    return out
