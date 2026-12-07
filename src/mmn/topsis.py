"""Pure-numpy TOPSIS. Refuses missing values: it must only ever see complete, real data."""
import numpy as np
TOL = 1e-9

def normalize_weights(weights) -> np.ndarray:
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1 or w.size == 0: raise ValueError("weights must be a non-empty 1-D list")
    if not np.all(np.isfinite(w)): raise ValueError("weights must be finite numbers")
    if np.any(w < 0): raise ValueError("weights must be >= 0")
    if w.sum() <= 0: raise ValueError("at least one weight must be > 0")
    return w / w.sum()

def normalize_matrix(X) -> np.ndarray:
    """Vector normalisation: r_ij = x_ij / sqrt(sum_i x_ij^2)  (computed over the candidate set)."""
    X = np.asarray(X, dtype=float)
    if X.ndim != 2 or X.shape[0] == 0 or X.shape[1] == 0: raise ValueError("decision matrix must be a non-empty 2-D array")
    if not np.all(np.isfinite(X)): raise ValueError("TOPSIS cannot accept missing or non-finite values")
    norms = np.sqrt((X**2).sum(axis=0)); norms[norms == 0] = 1.0
    return X / norms

def closeness_from_normalized(R, w, benefit):
    """Returns (closeness, s_plus, s_minus). closeness is NaN when undefined (all candidates identical on the weighted criteria,
    including the single-candidate case) - never 0."""
    R = np.asarray(R, float); w = np.asarray(w, float); benefit = np.asarray(benefit, bool)
    V = R * w
    best = np.where(benefit, V.max(axis=0), V.min(axis=0)); worst = np.where(benefit, V.min(axis=0), V.max(axis=0))
    sp = np.sqrt(((V - best)**2).sum(axis=1)); sm = np.sqrt(((V - worst)**2).sum(axis=1))
    den = sp + sm
    c = np.full(len(V), np.nan); ok = den > 1e-12
    c[ok] = sm[ok] / den[ok]
    return c, sp, sm

def topsis(X, weights, benefit):
    w = normalize_weights(weights); benefit = np.asarray(benefit, bool)
    if benefit.shape != w.shape: raise ValueError("benefit flags and weights must have the same length")
    R = normalize_matrix(X)
    if R.shape[1] != w.size: raise ValueError("number of weights must equal number of criteria")
    c, sp, sm = closeness_from_normalized(R, w, benefit)
    return dict(closeness=c, s_plus=sp, s_minus=sm, normalized=R, weights=w)

def competition_ranks(scores, tol=TOL):
    """1,2,2,4 style ranking (higher score = better). If every score is NaN (undefined) all candidates share rank 1."""
    s = np.asarray(scores, float)
    if np.all(np.isnan(s)): return np.ones(len(s), dtype=int)
    return np.array([1 + int((s > v + tol).sum()) for v in s])

def competition_ranks_fast(scores, tol=TOL):
    """Same result as competition_ranks in O(n log n) (used by the sensitivity Monte-Carlo)."""
    s = np.asarray(scores, float); srt = np.sort(s)
    return len(s) - np.searchsorted(srt, s + tol, side="right") + 1
