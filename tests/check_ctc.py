"""The compiled aligner against a plain, slow version on random input."""
import sys, numpy as np
sys.path.insert(0, sys.path[0] + "/../src")
import engine as g
rng = np.random.default_rng(1); bad = 0
def slow(em, tok):
    T, L = len(em), len(tok); ext = np.zeros(2 * L + 1, int); ext[1::2] = tok; S = len(ext); em = np.c_[em, np.zeros(T)]
    a = np.full(S, -np.inf); a[0], a[1] = em[0, 0], em[0, ext[1]]
    for t in range(1, T):
        n = a.copy(); n[1:] = np.maximum(n[1:], a[:-1])
        for s in range(3, S, 2):
            if ext[s] != ext[s - 2]: n[s] = max(n[s], a[s - 2])
        a = n + em[t, ext]
    return max(a[-1], a[-2])
for n in range(300):
    L = int(rng.integers(1, 40)); T = int(rng.integers(2 * L + 1, 6 * L + 20)); tok = rng.integers(1, 6, L).tolist()
    em = np.log(rng.dirichlet(np.ones(31) * .3, T) + 1e-6).astype(np.float32)
    f, l, sc = g.viterbi(em, tok)
    tot = 0; e = np.c_[em, np.zeros(T)]; owner = np.zeros(T, int)
    for i in range(L): owner[f[i]:l[i]] = tok[i]
    ok = (f[1:] >= l[:-1]).all() and (l > f).all() and all(f[i + 1] > l[i] for i in range(L - 1) if tok[i] == tok[i + 1])
    tot = e[np.arange(T), owner].sum(); best = slow(em, tok)
    if not ok or abs(tot - best) > 1e-2: bad += 1; print(n, L, T, ok, tot, best)
print("random cases 300, wrong", bad)
