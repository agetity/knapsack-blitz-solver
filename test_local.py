#!/usr/bin/env python3
"""Local verification for main.py: brute force on small random cases,
one constructed case per guaranteed bound, edge cases, file I/O and
determinism, plus rough timing on the large DP cases."""
import itertools
import random
import subprocess
import sys
import time

sys.path.insert(0, ".")
from main import solve, solve_case

random.seed(20261208)
fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    if not ok:
        fails += 1
    print(f"{'PASS' if ok else 'FAIL'} {name}: got={got} want={want}")


def brute(items, W):
    best = 0
    for r in range(len(items) + 1):
        for combo in itertools.combinations(items, r):
            if sum(w for w, _ in combo) <= W:
                best = max(best, sum(v for _, v in combo))
    return best


# --- edge cases -------------------------------------------------------
check("N=0", solve_case([], 100), 0)
check("W=0", solve_case([(1, 5), (2, 9)], 0), 0)
check("all too heavy", solve_case([(10, 5), (20, 9)], 5), 0)
check("value 0 only", solve_case([(1, 0), (2, 0)], 10), 0)
check("single fits", solve_case([(5, 7)], 5), 7)
check("exact fit", solve_case([(3, 4), (4, 5), (5, 6)], 7), 9)

# --- brute force, small random (incl. zero values / overweight) -------
bad = 0
for trial in range(400):
    n = random.randint(0, 16)
    W = random.choice([0, 1, 5, 20, 100, 10**12])
    items = [(random.randint(1, 30), random.randint(0, 20))
             for _ in range(n)]
    if solve_case(items, W) != brute(items, W):
        bad += 1
        print("MISMATCH", W, items)
check("brute random x400 mismatches", bad, 0)

# --- bound 4: everything fits -----------------------------------------
items = [(random.randint(1, 10**12), random.randint(0, 10**9))
         for _ in range(5000)]
W = sum(w for w, _ in items)
check("bound4 all fit", solve_case(items, W), sum(v for _, v in items))

# --- bound 1: n*W = 2e6 capacity DP ------------------------------------
n, W = 1000, 2000
items = [(random.randint(1, W), random.randint(1, 10**6))
         for _ in range(n)]
dp = [0] * (W + 1)
for w, v in items:
    for c in range(W, w - 1, -1):
        if dp[c - w] + v > dp[c]:
            dp[c] = dp[c - w] + v
t0 = time.perf_counter()
got = solve_case(items, W)
dt = time.perf_counter() - t0
check(f"bound1 capacity DP n*W=2e6 ({dt:.3f}s)", got, dp[W])

# --- bound 2: n*total_value ~ 2e6 value DP ------------------------------
n = 2000
items = [(random.randint(1, 10**12), random.randint(0, 1))
         for _ in range(n)]
W = 2 * 10**14
total_v = sum(v for _, v in items)
INF = float("inf")
dpv = [INF] * (total_v + 1)
dpv[0] = 0
for w, v in items:
    if v:
        for c in range(total_v, v - 1, -1):
            if dpv[c - v] + w < dpv[c]:
                dpv[c] = dpv[c - v] + w
want = max(c for c in range(total_v + 1) if dpv[c] <= W)
t0 = time.perf_counter()
got = solve_case(items, W)
dt = time.perf_counter() - t0
check(f"bound2 value DP n*V={n * total_v} ({dt:.3f}s)", got, want)

# --- bound 3: n=30 meet-in-the-middle ----------------------------------
items = [(random.randint(1, 10**12), random.randint(1, 10**9))
         for _ in range(30)]
W = 10**13
# independent MITM reference
half = 15
def enum(part):
    states = [(0, 0)]
    for w, v in part:
        states += [(x + w, y + v) for x, y in states if x + w <= W]
    return states
right = sorted(enum(items[half:]))
pruned, best = [], -1
for w, v in right:
    if v > best:
        pruned.append((w, v))
        best = v
want = 0
for w, v in enum(items[:half]):
    for rw, rv in pruned:
        if w + rw <= W:
            want = max(want, v + rv)
t0 = time.perf_counter()
got = solve_case(items, W)
dt = time.perf_counter() - t0
check(f"bound3 n=30 MITM ({dt:.3f}s)", got, want)

# adversarial MITM: weights=values=powers of two (frontier explodes,
# must fall back); optimum is exactly W.
items = [(1 << i, 1 << i) for i in range(30)]
W = (1 << 29) + 12345
t0 = time.perf_counter()
got = solve_case(items, W)
dt = time.perf_counter() - t0
check(f"bound3 adversarial powers of two ({dt:.3f}s)", got, W)

# --- batch parsing + file I/O + determinism ----------------------------
batch = b"3\n0 10\n3 7\n3 4\n4 5\n5 6\n2 0\n1 5\n2 9\n"
check("batch solve()", solve(batch), b"0\n9\n0\n")
with open("/tmp/ks_test.in", "wb") as fh:
    fh.write(batch)
outs = []
for i in range(2):
    subprocess.run([sys.executable, "main.py", "/tmp/ks_test.in",
                    f"/tmp/ks_test{i}.out"], check=True)
    outs.append(open(f"/tmp/ks_test{i}.out", "rb").read())
check("file I/O deterministic x2", outs[0] == outs[1] == b"0\n9\n0\n", True)

print("FAILURES:", fails)
sys.exit(1 if fails else 0)
