# P050 FrictionLedger — Test report (T012 freeze)

Frozen candidate: T011 second re-review PASS base `20346b6`, plus
`P050-FIX-S01-S03` (`ab93626`), plus the T012 evidence commit (this file's
commit; recorded as `source_commit` in `release/RELEASE_MANIFEST.json`).
Specification: `PROJECT_BOOK.md` / `IMPLEMENTATION_PLAN.md` 1.0.0 (frozen).
Environment: Ubuntu 24.04.5 LTS, Linux 7.0.0-56-generic x86_64, Python 3.12.3,
4 logical cores, 7.8 GiB RAM (full probe: `evidence/env/T001_ENV.md`).
Windows: **NOT_TESTED** — no Windows run is claimed anywhere in this release.

## Gate results (freeze run, all exit 0)

| Gate | Command | Result | Log |
|---|---|---|---|
| Full test suite | `python -m pytest -q` | **572 passed** | `release/logs/pytest.log` |
| Oracle parity | `python scripts/run_parity.py --seed 20261129 --cases 1000` | **1007/1007 (100%)**, golden exact 7/7, max abs error 2.39e-54 (tolerance 1e-12) | `release/logs/parity.log` |
| Mutations | `python scripts/run_mutations.py` | **8/8 KILLED** | `evidence/tests/mutations.log` (freeze rerun identical) |
| Performance V09 | `python scripts/benchmark_10k.py` | **PASS**, median 2.3014 s (runs 2.1301 / 3.0116 / 2.3014), checksum `61a05eb3…` | `release/logs/benchmark.log`, `release/PERFORMANCE_REPORT.md` |
| Offline V10 | `python scripts/offline_probe.py` | **PASS** (static scan + no-network namespace flow + Streamlit audit) | `release/logs/offline_probe.log`, `release/OFFLINE_REPORT.md` |
| Hash stability V12 | `python scripts/hash_stability.py` | **PASS**, 100 iterations, canonical/raw/CSV unique = 1 | `evidence/tests/hash_stability.log` |
| Release verifier | `python scripts/verify_release.py` | structural 12/12 pre-pack; full package layer verified post-pack and in the clean-copy transcript | `release/logs/verify_release.log` (pre-pack structural run) |

The 572 tests include the 7 FIX-S01-S03 regression tests
(`tests/unit/test_fix_s01_s03.py`): forced-low-precision guard injection at
cross-scale k=40 (trade and batch), exact k=40 ledger, stop-guard injection,
rollback-restore failure reporting, backup-cleanup failure reporting, and the
successful-export no-backup control.

## Validation map (PROJECT_BOOK §11)

| ID | Criterion | Evidence |
|---|---|---|
| V01 | 8 golden fixtures vs independent oracle | `tests/golden/FL-A..H.json`, parity golden exact 7/7 calculable + FL-H rejection fixture; pytest golden tests |
| V02 | 1,000 fixed-seed parity 100% | `release/logs/parity.log` (seed 20261129, 1007/1007 incl. golden) |
| V03 | Conservation `gross − net == total_friction` | exact integer-aligned guard in `core/ledger.py` on every trade/batch; property + oracle tests; benchmark conservation_rows_checked=10000 |
| V04 | Both spread conventions per definition | FL-A/FL-C golden; convention comparison tests; README worked example |
| V05 | LONG/SHORT symmetry | parametrized unit tests; oracle generated cases both sides |
| V06 | Stop anchors: ENTRY_MID invariant to entry cost, ENTRY_FILL moves with fill | `tests/unit/test_stops.py`; FL-F/FL-G golden |
| V07 | Tick rounding BUY up / SELL down, cost non-negative | `tests/unit/test_rounding.py`; FL-E golden |
| V08 | 8 mutations killed | `scripts/run_mutations.py` RESULT: all 8 mutations killed |
| V09 | 10,000 trades ≤ 3 s | `release/PERFORMANCE_REPORT.md` |
| V10 | Zero external requests in local UI flow | `release/OFFLINE_REPORT.md` |
| V11 | ≥5 real UI screenshots | `release/screenshots/01..05*.png` (copies of `evidence/screenshots/`) |
| V12 | 100× repeat hash stability | `evidence/tests/hash_stability.log` PASS |
| V13 | CLI/schema: validate, calculate, batch, CSV | `evidence/tests/cli_e2e.log`; integration tests `tests/integration/` |
| V14 | Delivery completeness: manifest/SHA256SUMS/zip/docs consistent | `scripts/verify_release.py` package layer; `release/RELEASE_MANIFEST.json` |

Requirement-to-evidence mapping FR01–FR12: `docs/FR_EVIDENCE_MAP.md`.

## Review trajectory summary

- T011 independent review (Codex gpt-6.3-astra + independent reproduction):
  findings F01–F13. FIX-T011-1..5 closed F01–F08/F10–F12 classes; first
  re-review raised R01–R03; FIX-T011-6..9 closed them plus F09/F13.
- T011 second re-review (`evidence/review/REVIEW_REPORT_REREVIEW2.md`):
  **PASS, P0=0, P1=0**, P2=1 (S01), P3=2 (S02, S03) — all non-blocking
  defensive residuals.
- FIX-S01-S03 (`ab93626`, this freeze): S01 closed by unbounded exact
  integer-aligned guard retests (no `precision + 60` retest remains);
  S02/S03 closed by `AtomicWriteError` structured surfacing of rollback and
  cleanup failures. Full gates re-run green after the fix (above).

## Known limitations of this evidence

- `scripts/verify_review_coverage.py` (the T011 gate) requires every pack
  READ. The T012 packs were rebuilt over the final source and are honestly
  UNREAD until the GPT final reviewer reads them; coverage integrity
  (inventory hashes, full line coverage) is machine-checked by
  `verify_release.py` check `review_pack_coverage`. The T011 second
  re-review's 20/20 READ applied to the `ccff16a` pack build and does not
  transfer.
- Benchmark wall times are load-sensitive on the shared build VM; CPU-time
  median for the same workload is ≈1.9 s (see PERFORMANCE_REPORT).
- `release/logs/verify_release.log` is the pre-pack structural run; the
  post-pack full run (package layer) is recorded in the clean-copy
  transcript sidecar that binds the final `source.zip` SHA-256.
