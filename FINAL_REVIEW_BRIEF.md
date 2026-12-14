# P050 FrictionLedger — Final review brief (GPT final review R1)

FrictionLedger is a deterministic per-trade, per-leg transaction-cost ledger.
It computes entry/exit fill prices, spread/slippage/tick-rounding/commission
line items, gross/net P&L and stop-loss outcomes under two explicitly
labelled spread conventions (`QUOTE_WIDTH`, `PER_FILL_ADVERSE`), with an
independent exact-rational oracle as the verification reference. Frozen
specification: `PROJECT_BOOK.md` / `IMPLEMENTATION_PLAN.md` 1.0.0.

## Freeze identity

- T011 second re-review PASS base: `20346b6` (P0=0, P1=0, P2=1 S01, P3=2 S02/S03).
- Pre-freeze fix: `ab93626` — `P050-FIX-S01-S03: exact guard retest and export error surfacing`.
- Evidence commit: the commit containing this brief; recorded as
  `source_commit` in `release/RELEASE_MANIFEST.json`.
- Freeze commit: adds only `release/source.zip`,
  `release/RELEASE_MANIFEST.json`, `release/SHA256SUMS`. The zipped tree
  equals the `source_commit` tree minus those three paths, so the manifest
  per-file hashes verify against both the disk tree and the zip entries.
- `source.zip` is deterministic (sorted entries, fixed timestamps and
  permissions) and was packed twice with byte-identical results
  (`scripts/build_release.py` asserts this). Its SHA-256, byte count and
  file count are in the manifest and in `release/SHA256SUMS`; the final
  review submission message states them explicitly.
- A post-freeze sidecar commit adds `evidence/tests/clean_copy_transcript.txt`:
  a fresh-venv install from `requirements.lock` in an extracted copy of the
  zip, full gates re-run there, transcript bound to the final zip SHA-256.
  The sidecar file is the one tracked path excluded from the zip by design
  (it cannot exist before the zip does); `verify_release.py` encodes that
  exclusion explicitly.
- Drive archive: project folder `1JHmDzONGuOc54ljCpzHUl9OZqyE0AKHU`
  (`01_source/`, `02_tests_evidence/`, `03_review/`, `04_release/`), every
  uploaded file read back and MD5-verified against the local bytes.

## Specification anchors

| Area | Anchor | Where implemented |
|---|---|---|
| Spread semantics (half vs full per fill) | BOOK §6.1 | `core/prices.py` (`spread_per_fill_bps`, `adverse_rate`) |
| Fill formation, adverse tick rounding | BOOK §6.2–§6.3 | `core/prices.py`, `core/rounding.py` |
| Bilateral commissions, per-leg minimum, HALF_UP currency rounding | BOOK §6.4 | `core/fees.py` |
| Gross/friction/net, conservation, friction bps denominator | BOOK §6.5 | `core/ledger.py` |
| Stop trigger vs exit fill, ENTRY_MID/ENTRY_FILL anchors | BOOK §6.6 | `core/stops.py` |
| Schemas, decimal-string I/O, 10,000-trade / 2 MiB limits | BOOK §7.2, §9.3 | `validation.py`, `io/json_io.py`, `io/csv_export.py`, `cli.py` |
| Atomic exports, rollback | BOOK §7.2 (V13) | `io/json_io.py` (`atomic_write_many`) |
| Precision engineering (graph-sized Decimal precision) | BOOK §6, §11 V03 | `core/prices.py` (`_Bound` graph, `trade_required_precision`) |
| Exact guard retests | BOOK §6.3/§6.5/§6.6, V03 | `core/prices.py` (`exact_ledger_reconciles`, `exact_sum_equals`) |
| UI: convention labels, trigger/fill separation | BOOK §5 | `app.py`, `ui/components.py`, `ui/charts.py` |
| Sensitivity matrix | BOOK §5.1, FR11 | `core/sensitivity.py` |

## Evidence map (V01–V14)

Full table with commands and logs: `release/TEST_REPORT.md`. Headline
freeze results: pytest **572 passed**; oracle parity **1007/1007** (seed
20261129, golden exact 7/7, max abs error 2.39e-54); mutations **8/8
killed**; benchmark 10k median **2.3014 s PASS** (checksum `61a05eb3…`,
unchanged from T010); offline probe **PASS** (static + netns + server
audit); hash stability 100× **PASS**; 5 UI screenshots in
`release/screenshots/`; release verifier structural 12/12 pre-pack and
full package layer post-pack (clean-copy transcript).

## Review trajectory

| Round | Outcome | Evidence |
|---|---|---|
| T011 independent review | Findings F01–F13 (precision span, guard tautology, UI percent conversion, performance, lexical/schema drift, rename atomicity, bounds/validation/contract items) | `evidence/review/REVIEW_REPORT.md` |
| FIX-T011-1..5 | Decimal precision engineering, bounds/validation/contract consistency, exact golden assertions | commits `6df5138`, `6cb345a`, `a37fc59` |
| T011 re-review | R01–R03 raised (component reconciliation, UI conversion residue, V09 margin) | `evidence/review/REVIEW_REPORT_REREVIEW.md` |
| FIX-T011-6..9 | Graph-propagated precision + component guard, UI exponent-shift conversion, V09 performance, lexical alignment, rename transaction | commit `ccff16a` |
| T011 second re-review | **PASS P0=0/P1=0**; P2 S01 (guard retest derived from computation precision), P3 S02/S03 (export double-fault silence) | `evidence/review/REVIEW_REPORT_REREVIEW2.md` |
| FIX-S01-S03 | See disposition below; full gates re-run green | commit `ab93626`, `tests/unit/test_fix_s01_s03.py` |

### S01–S03 disposition (this freeze)

- **S01 [P2] closed.** The conservation/component guards in
  `core/ledger.py`, the batch totals guard, the convention-delta check and
  the §6.6 stop guard no longer re-measure at `precision + 60`. They use
  unbounded exact integer alignment (`core/prices.py::_aligned_integers`):
  each Decimal is taken as its exact rational `num/den`
  (`Decimal.as_integer_ratio`; the reduced denominator of a Decimal divides
  a power of ten) and scaled by `10**(-lowest)` over the operands' minimum
  exponent, making every division exact. This is the Fraction-equivalent
  retest for base-10 rationals, with no dependence on the Decimal context
  precision that produced the operands and no per-operation gcd
  normalization (a literal `Fraction` guard measured ≈1.4 s extra CPU per
  10,000 trades and put V09 at risk; the integer alignment costs ≈0.25 s).
  Regression: injecting `trade_required_precision → 28` on the k=40
  cross-scale shape (the rereview2 leak case) now raises `RuntimeError`
  from both `calculate_trade` and `calculate_batch`; the stop guard has the
  same injection test. Amounts are unchanged (benchmark checksum identical).
- **S02 [P3] closed.** Rollback failures in `atomic_write_many` are
  collected and raised as `AtomicWriteError` (an `OSError` subclass, so CLI
  handling is unchanged) naming each affected target and the retained
  backup path, chained from the original error. Fault-injection test with
  a real filesystem reproduces the rereview2 double fault and asserts the
  backup path appears in the message and on disk.
- **S03 [P3] closed.** Post-install backup-cleanup failures raise
  `AtomicWriteError` after the outputs are installed (outputs stay in
  place), naming each retained previous-generation backup. The same
  treatment covers temp-file cleanup failures in `_write_temp_file` /
  `atomic_write_text`. Fault-injection test asserts the error surfaces,
  the new outputs are intact, and the retained backup is named.

## Divergences for adjudication

- **D-1 (guard method):** S01's suggested direction was an
  operand-derived span or exact retest; the freeze implements exact
  integer alignment (Fraction-equivalent for Decimals) rather than a
  literal `fractions.Fraction` summation, for the measured V09 reason
  above. The retest is exact at any scale and independent of computation
  precision; tests cross-check it against `Fraction` identities.
- **D-2 (export error semantics):** a backup-cleanup failure after a
  successful install now makes the export call raise (CLI exits nonzero)
  even though the outputs are correctly installed. The alternative
  (warning channel) does not exist in the §7.2 API; surfacing was chosen
  over silence, per S03.
- **D-3 (review-pack read status):** final packs are rebuilt over the
  final source and are UNREAD until this final review reads them;
  `verify_review_coverage.py` (T011 gate) therefore exits nonzero on read
  status while `verify_release.py` machine-checks coverage integrity
  (hashes + full line coverage). Marking them READ pre-review would be
  false evidence.
- **D-4 (benchmark margin):** V09 wall-clock medians on the shared VM are
  load-sensitive (2.30 s freeze run; ≈1.86 s CPU-time median). The gate is
  the official script's median ≤ 3 s, met on the freeze run; the margin
  statement in `release/PERFORMANCE_REPORT.md` is part of the evidence.

## Known limitations

- **Windows NOT_TESTED.** All verification ran on Linux (Ubuntu 24.04,
  Python 3.12.3). Cross-platform code paths (path handling via `pathlib`,
  same-directory renames) are written portably but carry no Windows
  evidence; the README states this.
- Product scope limits (BOOK §3.2): not a backtest engine; does not
  estimate real market friction; one round trip per trade; positive prices
  only; no order book, partial fills, market impact, funding, FX,
  maker/taker or tiered fees; stop trigger is the product's mid-terms
  reference definition, not a venue trigger simulation.
- P0003 AlphaSentinel dedupe: `docs/DEDUPE_NOTE.md` records the evidence
  actually available and the gap (original project book not obtainable in
  full); no core-mechanism collision was found in the available material,
  and the note does not claim a full-text read that did not happen.
- `_reserve_backup_name` retains a theoretical mkstemp-then-unlink race
  window (noted in rereview2 as below-P3 for the local export scenario);
  its observable consequences are covered by the S02/S03 surfacing.
- `object.__setattr__` tampering with frozen input objects can bypass
  revalidation (rereview2 API caveat, outside the frozen contract);
  calculation entry points validate the objects they receive through the
  documented paths.

## What the reviewer is asked to verify

1. Freeze identity: manifest per-file hashes vs disk and zip entries; zip
   SHA-256 vs manifest/`SHA256SUMS`; double-pack determinism claim
   (`scripts/build_release.py`); spec four-file hashes.
2. §6 semantics against the frozen book, especially: spread conventions,
   per-leg commission independence, tick-rounding direction and separate
   booking, stop trigger/fill separation and anchor behaviour,
   conservation and component reconciliation (including the S01 guard
   method, D-1).
3. Export failure semantics (S02/S03, D-2) by fault injection.
4. V01–V14 evidence sufficiency, including oracle independence (the oracle
   must not call main-implementation functions for expected values) and
   mutation coverage.
5. Clean-copy reproducibility from `requirements.lock` and the sidecar
   transcript's binding to the zip SHA-256.
6. Documentation honesty: README limitations, Windows NOT_TESTED,
   THIRD_PARTY_NOTICES accuracy against `requirements.lock`.

Delivery requires the literal verdict line `FINAL_VERDICT: PASS` (or FAIL
with anchored findings) in the final review response.
