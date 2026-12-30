import numpy as np
from scipy.optimize import linear_sum_assignment

from .config import MIN_SCORE
from .score import Scores


def solve(values):
    """Prefer dummies at the boundary. Other dummies and forbidden edges cost 2."""
    n, m = values.shape
    if not n or not m:
        return {}
    cost = np.full((n, m + n), 2.0)
    cost[:, :m] = np.where(values > MIN_SCORE, 1 - values, 2.0)
    cost[np.arange(n), m + np.arange(n)] = 1 - MIN_SCORE
    rows, cols = linear_sum_assignment(cost)
    return {int(i): int(j) for i, j in zip(rows, cols) if j < m}


def assign(scores: Scores, locked: dict, rejected: set):
    if not scores.values.size:
        return {}
    values = scores.eligible.copy()
    for aid, hid in locked.items():
        values[scores.ai[aid], :] = -1
        values[:, scores.hi[hid]] = -1
    for aid, hid in rejected:
        values[scores.ai[aid], scores.hi[hid]] = -1
    # Withhold contested maxima instead of breaking an identity tie by row index.
    best = values == values.max(axis=1, keepdims=True)
    top = values == values.max(axis=0, keepdims=True)
    values[best.sum(axis=1) > 1, :] = -1
    values[:, top.sum(axis=0) > 1] = -1
    return {scores.a[i].id: scores.h[j].id for i, j in solve(values).items()}
