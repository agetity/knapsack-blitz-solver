#!/usr/bin/env python3
"""0/1 Knapsack Blitz - exact solver (Python 3 stdlib only).

Reads the single batch file /input/<id>.in and writes /output/<id>.out
(one maximum total value per test case, in order).

Input : T, then per case "N W" followed by N lines "weight value".
Bounds: T<=2000, N<=20000, total items<=60000, W<=1e18,
        1<=weight<=1e12, 0<=value<=1e9.  Every case satisfies at
        least one of: n*W<=2e6, n*total_value<=2e6, n<=30,
        total usable weight<=W  (n = usable items, weight<=W).

Method per case (all exact, deterministic):
  1. Drop unusable items (weight>W or value=0); if everything fits,
     answer is the total value.
  2. Try a Pareto-frontier (sparse DP) pass with a fixed work budget
     derived from the cheapest guaranteed method below.  It wins big
     when the frontier stays small (typical meet-in-the-middle and
     large-capacity cases); if the budget is exceeded it aborts.
  3. Cheapest guaranteed method by estimated cost:
     - SWAR capacity DP: the whole DP table is packed into one big
       integer (one field per capacity) and each item is applied with
       ~12 C-level big-int ops (add/shift/elementwise-max via guard
       bits) instead of a Python loop over capacities.
     - SWAR value DP: same packing, one field per total value,
       storing biased remaining capacity so elementwise max applies.
     - Meet-in-the-middle for n<=30 (fallback if the frontier blows
       up, e.g. adversarial weights=values).
  Identical items are grouped and binary-split before SWAR DP when
  that reduces the item count.
"""
import os
import sys
from bisect import bisect_right
from collections import Counter
from operator import itemgetter

INF_COST = float("inf")


# ---------------------------------------------------------------- SWAR DP
def _field_bits(limit):
    """Field width with a guard bit above `limit`."""
    return limit.bit_length() + 1


def _repunit(fields, f):
    """Integer with a 1 in the low bit of each of `fields` f-bit fields."""
    return ((1 << (fields * f)) - 1) // ((1 << f) - 1)


def _group_bundles(items, W):
    """Group identical (w, v) items and binary-split the counts.

    Only used when it actually shrinks the item list.
    """
    counts = Counter(items)
    if len(counts) == len(items):
        return items
    bundles = []
    for (w, v), c in counts.items():
        cap = W // w
        if c > cap:
            c = cap
        k = 1
        while c:
            take = k if k < c else c
            bundles.append((w * take, v * take))
            c -= take
            k <<= 1
    return bundles if len(bundles) < len(items) else items


def swar_capacity(items, W, total_v):
    """dp[c] = max value with capacity c, packed into one big int."""
    f = _field_bits(total_v)
    g = f - 1
    R = _repunit(W + 1, f)
    H = R << g                      # guard bit of every field
    FULL = (1 << ((W + 1) * f)) - 1
    dp = 0
    for w, v in items:
        cand = ((dp + v * R) << (w * f)) & FULL
        t = cand + H - dp           # guard bit set iff cand >= dp
        x = t & H
        mask = x | (x - (x >> g))   # expand guard bits to field masks
        dp ^= (dp ^ cand) & mask
    return (dp >> (W * f)) & ((1 << f) - 1)


def swar_value(items, W, total_v):
    """dp[v] = (W+1) + remaining capacity for exact value v.

    Infeasible entries sit at the bias W+1; feasible ones are above it.
    Taking an item subtracts its weight from every field, so the same
    elementwise-max SWAR step as the capacity DP applies, and fields
    below the item's value stay 0 after the shift (never selected).
    """
    bias = W + 1
    f = _field_bits(2 * W + 2)
    g = f - 1
    R = _repunit(total_v + 1, f)
    H = R << g
    FULL = (1 << ((total_v + 1) * f)) - 1
    dp = bias * R + bias            # field 0: bias + (W+1); rest: bias
    for w, v in items:
        cand = ((dp - w * R) << (v * f)) & FULL
        t = cand + H - dp
        x = t & H
        mask = x | (x - (x >> g))
        dp ^= (dp ^ cand) & mask
    # Highest field strictly above the bias is the answer.
    t = dp + H - (bias + 1) * R     # guard set iff field >= bias+1
    x = t & H
    return (x.bit_length() - 1 - g) // f


# ------------------------------------------------------- Pareto frontier
def frontier(items, W, budget):
    """Sparse DP over Pareto-optimal (weight, value) states.

    Returns the optimum, or None if the state-work budget is exceeded
    (caller then falls back to a guaranteed method).
    """
    states = [(0, 0)]
    work = 0
    for w, v in items:
        work += len(states)
        if work > budget:
            return None
        cand = [(x + w, y + v) for x, y in states if x + w <= W]
        merged = []
        ap = merged.append
        best = -1
        i = j = 0
        A, B = states, cand
        la, lb = len(A), len(B)
        while i < la and j < lb:
            a = A[i]
            b = B[j]
            if a[0] < b[0]:
                if a[1] > best:
                    ap(a)
                    best = a[1]
                i += 1
            elif b[0] < a[0]:
                if b[1] > best:
                    ap(b)
                    best = b[1]
                j += 1
            else:                   # same weight: keep higher value
                if a[1] >= b[1]:
                    if a[1] > best:
                        ap(a)
                        best = a[1]
                elif b[1] > best:
                    ap(b)
                    best = b[1]
                i += 1
                j += 1
        while i < la:
            a = A[i]
            if a[1] > best:
                ap(a)
                best = a[1]
            i += 1
        while j < lb:
            b = B[j]
            if b[1] > best:
                ap(b)
                best = b[1]
            j += 1
        states = merged
    return states[-1][1]


# ----------------------------------------------------- meet in the middle
def meet_in_middle(items, W):
    n = len(items)
    h = n // 2

    def enum(part):
        states = [(0, 0)]
        for w, v in part:
            states += [(x + w, y + v) for x, y in states if x + w <= W]
        return states

    left = enum(items[:h])
    right = enum(items[h:])
    right.sort()
    rw = []
    rv = []
    best = -1
    for w, v in right:
        if v > best:
            rw.append(w)
            rv.append(v)
            best = v
    ans = 0
    for w, v in left:
        i = bisect_right(rw, W - w) - 1
        if i >= 0:
            tot = v + rv[i]
            if tot > ans:
                ans = tot
    return ans


# ------------------------------------------------------------------ solve
def solve_case(items_in, W):
    items = [(w, v) for w, v in items_in if w <= W and v > 0]
    if not items:
        return 0
    n = len(items)
    total_w = sum(map(itemgetter(0), items))
    total_v = sum(map(itemgetter(1), items))
    if total_w <= W:
        return total_v

    # Estimated cost (microseconds, rough model) of each guaranteed
    # method that is feasible for this case.
    est_cap = est_val = est_mitm = INF_COST
    if W <= 2_000_000:
        f = _field_bits(total_v)
        est_cap = n * (0.7 + W * f / 3500.0) + W * f / 2000.0
    if total_v <= 2_000_000:
        f = _field_bits(2 * W + 2)
        est_val = n * (0.7 + total_v * f / 3500.0) + total_v * f / 2000.0
    if n <= 34:
        est_mitm = (1 << (n // 2)) * 2.8
    est_best = min(est_cap, est_val, est_mitm)

    # Pareto frontier first, with a work budget worth about half the
    # cheapest guaranteed method (~0.29 us per state processed).  If
    # no guaranteed method is feasible (outside the stated bounds),
    # run the frontier unbounded rather than failing.
    if est_best == INF_COST:
        return frontier(items, W, 1 << 62)
    if est_best > 200.0:
        # Frontier usually saturates near min(W, total_v) on DP-bound
        # cases, so gamble less there; on MITM cases it usually wins.
        factor = 0.5 if est_best == est_mitm else 0.15
        budget = int(factor * est_best / 0.32)
        ans = frontier(items, W, budget)
        if ans is not None:
            return ans

    if est_best == est_mitm:
        return meet_in_middle(items, W)
    if n >= 1000:
        items = _group_bundles(items, W)
    if est_cap <= est_val:
        return swar_capacity(items, W, total_v)
    return swar_value(items, W, total_v)


def solve(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    t = nums[0]
    pos = 1
    out = []
    for _ in range(t):
        n = nums[pos]
        W = nums[pos + 1]
        pos += 2
        seg = nums[pos:pos + 2 * n]
        pos += 2 * n
        items = list(zip(seg[0::2], seg[1::2]))
        out.append(str(solve_case(items, W)))
    return ("\n".join(out) + "\n").encode()


def main(argv):
    if len(argv) >= 3:              # local testing: main.py in out
        with open(argv[1], "rb") as fh:
            data = fh.read()
        with open(argv[2], "wb") as fh:
            fh.write(solve(data))
        return
    names = sorted(name for name in os.listdir("/input")
                   if name.endswith(".in"))
    name = names[0]
    with open(os.path.join("/input", name), "rb") as fh:
        data = fh.read()
    os.makedirs("/output", exist_ok=True)
    with open(os.path.join("/output", name[:-3] + ".out"), "wb") as fh:
        fh.write(solve(data))


if __name__ == "__main__":
    main(sys.argv)
