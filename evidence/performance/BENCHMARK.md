# Benchmark — 10,000-trade core calculation (V09)

- Verdict: **PASS** (median 2.3014s vs threshold 3.0s)
- Seed: 20261129; trades: 10000; runs: 3 (median reported)
- Parse time (excluded from gate): 1.098s
- Calculate times: 2.1301s, 3.0116s, 2.3014s
- Totals checksum (SHA-256, identical across runs): `61a05eb31e29861fded867cfb0600ebc4ab4349f3837747201bed8d48d611699`
- Conservation checked on all 10000 rows per run: `gross_pnl - net_pnl == total_friction`

## VM environment

- Platform: Linux-7.0.0-56-generic-x86_64-with-glibc2.39
- CPU: AMD EPYC 9D25 126-Core Processor (4 logical cores)
- RAM total: 8189844 kB
- Python: 3.12.3 (/home/hatch/workspace/p050-establishment/P050-FrictionLedger/.venv/bin/python)

Generation is deterministic (seed 20261129, integer-only); inputs mix LONG/SHORT, both spread conventions, tick on/off, stop on/off and varied commissions. Reproduce with `python scripts/benchmark_10k.py`.
