# knapsack-blitz-solver

[![make.fun bounty](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/agetity/knapsack-blitz-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/agetity/knapsack-blitz-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver in pure Python 3 (standard library only),
built for speed on the bounty bounds: `T<=2000`, `N<=20000`, total
items `<=60000`, `W<=1e18`, `1<=weight<=1e12`, `0<=value<=1e9`, where
every case satisfies at least one of `n*W<=2,000,000`,
`n*total_value<=2,000,000`, `n<=30`, or total usable weight `<=W`
(`n` = usable items with `weight<=W`).

## Usage

The program runs once per test: it reads the single batch file
`/input/<id>.in` and writes the answers to `/output/<id>.out`.

Input format: first line `T`; per case a line `N W` followed by `N`
lines `weight value`. Output: `T` lines, the exact maximum total
value per case.

For local testing, explicit paths are also accepted:

```
python3 main.py input.in output.out
python3 test_local.py
```

## How it works

Per case, unusable items (`weight>W`, `value=0`) are dropped and the
all-items-fit case is answered directly. Then:

1. **Pareto-frontier sparse DP first**, with a fixed work budget
   derived from the cheapest guaranteed method. It is far faster than
   meet-in-the-middle on typical `n<=30` cases and on large-capacity
   cases where the frontier stays small; if the budget is exceeded it
   aborts and falls through.
2. **Cheapest guaranteed method** by estimated cost:
   - **SWAR capacity DP** — the whole DP table is packed into one big
     integer (one field per capacity, guard bit per field) and each
     item is applied with ~12 C-level big-int operations
     (add / shift / elementwise max via guard-bit masks) instead of a
     Python loop over capacities.
   - **SWAR value DP** — one field per total value, storing biased
     remaining capacity so the same elementwise-max step applies.
   - **Meet-in-the-middle** for `n<=30` when the frontier blows up
     (e.g. adversarial weights = values).
3. Identical items are grouped and binary-split before SWAR DP when
   that shrinks the item list.

Everything is exact and deterministic: no randomness, no time-based
decisions, identical output on repeated runs.

## Verification

`test_local.py` checks edge cases (`N=0`, `W=0`, all items too heavy,
zero values), 400 small random cases against brute force, one
constructed case per guaranteed bound (capacity DP at `n*W=2e6`,
value DP at `n*V≈2e6`, `n=30` meet-in-the-middle including an
adversarial powers-of-two case, and the all-fit case) against
independent reference implementations, plus batch parsing, file I/O
and two-run determinism.

## License

MIT — see [LICENSE](LICENSE).
