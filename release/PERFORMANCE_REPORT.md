# P050 FrictionLedger — Performance report (V09)

Criterion (PROJECT_BOOK §11 V09): 10,000 synthetic trades through the core
`calculate_batch` in a median of at most 3 s, with the VM environment recorded.

## Freeze run

- Command: `python scripts/benchmark_10k.py` (seed 20261129, 10,000 trades,
  3 timed runs after parsing; full output `release/logs/benchmark.log`,
  machine record `evidence/performance/benchmark_10k.json`).
- Parse time: 1.098 s (excluded from the timed calculation runs).
- Calculation runs: 2.1301 s / 3.0116 s / 2.3014 s — **median 2.3014 s, PASS**.
- Totals checksum SHA-256 `61a05eb31e29861fded867cfb0600ebc4ab4349f3837747201bed8d48d611699`,
  identical across runs and identical to the T010/T011 checksum (the
  FIX-S01-S03 guard change does not alter any amount).
- Conservation verified on all 10,000 rows during the benchmark.

## Environment

Linux-7.0.0-56-generic-x86_64-with-glibc2.39; AMD EPYC 9D25 (4 logical cores
visible); RAM 8,189,844 kB; Python 3.12.3 (`.venv`).

## Load sensitivity (disclosed)

Wall-clock medians on this shared VM move with host load: the same workload
measured 1.26–1.34 s median in the T011 second re-review (load ≈3), 2.30 s in
this freeze run, and above 3 s in one discarded run under load ≈5.9 with the
earlier Fraction-based guard. CPU time (`process_time`, load-independent)
for the frozen code is ≈1.86 s median over 5 runs, i.e. roughly 38% margin
against the 3 s budget on CPU time. The exact-guard retest (FIX-S01) costs
≈0.25 s CPU per 10,000 trades over the pre-fix baseline; it is included in
all figures above. The V09 verdict is PASS on the freeze run; on a heavily
loaded host the wall-clock median can approach the threshold, which is a
property of the shared VM, not of the algorithm (per-trade work is O(1)
Decimal operations at graph-sized precision).
