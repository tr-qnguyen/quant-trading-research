"""Article 25 maths (design.md, Models / Validation): penalised logistic regression, isotonic regression, scores and the
moving-block bootstrap over days. numpy only."""
import numpy as np

P_CLIP = (0.00025, 0.99975)          # half a path out of 2 000: Monte Carlo probabilities of 0 or 1 stay finite


def standardize(train, *others):
    """Scale every column with the training mean and standard deviation (a constant column is left centred)."""
    mu, sd = train.mean(axis=0), train.std(axis=0)
    sd = np.where(sd > 0, sd, 1.0)
    return [(x - mu) / sd for x in (train, *others)]


def lr_fit(X, y, lam=1.0, iters=100, tol=1e-10):
    """Minimise -sum[y log p + (1-y) log(1-p)] + lam/2 * ||w||^2 (intercept not penalised), p = 1/(1+exp(-a·w)).
    Newton: w <- w - H^-1 g, g = A'(p - y) + lam w, H = A' diag(p(1-p)) A + lam I. Returns [intercept, w...]."""
    A = np.column_stack([np.ones(len(X)), X])
    pen = np.full(A.shape[1], float(lam))
    pen[0] = 0.0
    w = np.zeros(A.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-A @ w))
        g = A.T @ (p - y) + pen * w
        H = (A * (p * (1 - p))[:, None]).T @ A + np.diag(pen)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < tol:
            break
    return w


def lr_predict(w, X):
    return 1 / (1 + np.exp(-(w[0] + X @ w[1:])))


def isotonic_fit(x, y):
    """Pool-adjacent-violators: the non-decreasing step function of x closest to y in squared error.
    Equal x values are pooled first (weights = counts). Returns (lower x of each block, block value)."""
    ux, inv = np.unique(x, return_inverse=True)
    w = np.bincount(inv).astype(float)
    v = np.bincount(inv, weights=y) / w
    vals, wts, starts = [], [], []
    for i in range(len(ux)):
        vals.append(v[i]), wts.append(w[i]), starts.append(ux[i])
        while len(vals) > 1 and vals[-2] > vals[-1]:              # violation: merge the last two blocks
            wv = wts[-2] + wts[-1]
            vals[-2] = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / wv
            wts[-2] = wv
            del vals[-1], wts[-1], starts[-1]
    return np.array(starts), np.array(vals)


def isotonic_predict(model, x):
    starts, vals = model
    return vals[np.clip(np.searchsorted(starts, x, side="right") - 1, 0, len(vals) - 1)]


def log_loss(p, y):
    p = np.clip(p, *P_CLIP)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (p - y) ** 2


def block_index(n, block, rng):
    """Moving-block bootstrap (Kunsch 1989): blocks of `block` consecutive positions with uniform starts, cut to n."""
    starts = rng.integers(0, n - block + 1, -(-n // block))
    return (starts[:, None] + np.arange(block)).ravel()[:n]


def boot_ci(stat, n, blocks=(5, 10, 20), n_boot=2000, seed=25):
    """Percentile 95% CI of stat(index array) over day-block resamples, for each block length; the widest is kept."""
    lo, hi = np.inf, -np.inf
    for b in blocks:
        rng = np.random.default_rng([seed, b])
        s = np.array([stat(block_index(n, b, rng)) for _ in range(n_boot)])
        lo, hi = min(lo, np.percentile(s, 2.5)), max(hi, np.percentile(s, 97.5))
    return float(lo), float(hi)


def reliability(p, y, bins=10):
    """Deciles of p: count, mean probability, observed frequency."""
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    k = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    return [{"n": int((k == i).sum()), "mean_p": float(p[k == i].mean()), "observed": float(y[k == i].mean())}
            for i in range(bins) if (k == i).any()]
