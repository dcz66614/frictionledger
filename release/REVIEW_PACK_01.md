# REVIEW_PACK_01.md — P050 FrictionLedger T011 review pack 1/22

## FILE: .streamlit/config.toml LINES 1-9 FILE_SHA256 0e4d491ea08e6975f83616772111d1c068af6489662a19cd7717d360ce1693ca FILE_BYTES 242

```text
# FrictionLedger Streamlit configuration (P050-T008): local-only, headless,
# no usage statistics — the app must run fully offline on 127.0.0.1.
[browser]
gatherUsageStats = false

[server]
address = "127.0.0.1"
headless = true
port = 8501
```

## FILE: FINAL_REVIEW_BRIEF.md LINES 1-171 FILE_SHA256 74559b54633b9ef11d61cd7eb2ce4271da14a21f1685c6a33af8ea49ec82dd05 FILE_BYTES 10860

```text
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
```

## FILE: LICENSE LINES 1-21 FILE_SHA256 242dbb862efd68948d76b262f04497b3a6f30c51f224c4452d2013c35d8fe4e3 FILE_BYTES 1084

```text
MIT License

Copyright (c) 2026 FrictionLedger contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## FILE: README.md LINES 1-185 FILE_SHA256 093f9f1b3591fcc4179239ca86ec7f38a2c94a14483b25088f55b72304036442 FILE_BYTES 8786

```text
# FrictionLedger

**Per-trade, per-leg transaction-cost accounting with explicit spread-convention semantics.**

FrictionLedger takes one completed round-trip trade — entry and exit mid prices,
direction, quantity, multiplier, spread, slippage and bilateral commissions — and
produces a traceable cost ledger: how each fill price was formed, what each cost
component charged on each leg, and how gross P&L becomes net P&L. It answers one
question precisely: *under the assumptions you declared, how was this trade's cost
calculated, line by line?*

It exists because "spread" does not mean the same thing in every backtest engine.
One engine treats the configured spread as the full bid–ask quote width and charges
half of it per fill; another charges the full configured value on every fill. The
round-trip cost differs by a factor of two on the spread component, and the
difference also moves stop-loss reference prices. FrictionLedger does not declare
one convention correct. It makes the convention an explicit, labelled input and
computes both side by side.

## The two spread conventions

| Convention | Meaning of the input `spread_bps` | Charged per fill |
|---|---|---|
| `QUOTE_WIDTH` | Full bid–ask quote width | Half the input (`spread_bps / 2`) |
| `PER_FILL_ADVERSE` | Adverse spread cost of one execution | The full input |

Every output — ledger, report, chart, export — carries the convention label, so a
screenshot or a CSV never loses its basis.

## Worked example (FL-A)

Flat market, LONG 10 units, entry and exit mid both 100, spread input 20 bps,
slippage 5 bps per leg, commission 0.05% of notional per leg, no tick rounding:

| | `QUOTE_WIDTH` | `PER_FILL_ADVERSE` |
|---|---:|---:|
| Entry fill | 100.15 | 100.25 |
| Exit fill | 99.85 | 99.75 |
| Spread cost (both legs) | 2.00 | 4.00 |
| Slippage cost (both legs) | 1.00 | 1.00 |
| Commission (both legs) | 1.00 | 1.00 |
| Gross P&L | 0.00 | 0.00 |
| **Net P&L** | **−4.00** | **−6.00** |
| Friction | 40 bps | 60 bps |

Same trade, same inputs, different declared semantics — a 2.00 difference that a
single ambiguous `spread` field would hide. This fixture is `examples/FL-A.json`;
the numbers above are reproduced by the test suite and by an independent
exact-rational oracle.

## What the ledger shows

- **Price account, per leg:** mid → spread component → slippage component → tick
  rounding → fill price. Spread, slippage and tick rounding are separate line
  items; rounding cost is never folded into spread or slippage.
- **Fee account, per leg:** entry and exit commissions are computed independently,
  each from its own schedule (fixed per order + per-unit + notional rate, with a
  per-leg minimum), rounded half-up to the currency decimals.
- **P&L account:** `gross_pnl − net_pnl == total_friction` holds exactly for every
  trade, and the eight cost components reconcile to `total_friction` exactly. Both
  identities are re-measured with unbounded exact integer arithmetic before any
  ledger is reported; a violation raises an internal error instead of emitting a
  wrong ledger.
- **Stop account:** the strategy reference trigger price (`stop_trigger_mid`) and
  the simulated exit fill at the trigger (`exit_fill_price`) are separate fields
  and are never conflated. Two anchors are supported: `ENTRY_MID` (trigger anchored
  to the entry mid; entry costs do not move it) and `ENTRY_FILL` (anchored to the
  entry fill; entry costs move it through the fill). For FL-A with a 1% stop:
  `ENTRY_MID` triggers at 99.00 with a simulated exit fill of 98.8515 and net P&L
  at stop of −13.975; `ENTRY_FILL` triggers at 99.1485, exit fill 98.99977725,
  net −12.4922275. The exit fill is always repriced with the exit leg's own spread,
  slippage, tick rounding and commission — the net at stop is not simply −1%.

All core arithmetic is `decimal.Decimal` at a precision sized to the computation
graph, so cross-scale inputs (a 1e120 gross meeting a 0.01 fixed fee) stay exact.
JSON inputs and outputs carry decimals as strings; JSON floats are rejected as
authoritative values.

## Install and run

Requires Python 3.12. From a clean checkout:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m pip install -e . --no-deps
```

Command line:

```bash
python -m frictionledger validate examples/FL-A.json
python -m frictionledger calculate examples/FL-A.json --out build/FL-A.report.json
python -m frictionledger batch examples/batch-100.json --csv build/ledger.csv --json build/report.json
```

Web UI (local only, binds 127.0.0.1, no telemetry, no external requests):

```bash
streamlit run app.py --server.address 127.0.0.1 --server.headless true
```

Tests and release checks:

```bash
python -m pytest -q
python scripts/run_parity.py --seed 20261129 --cases 1000
python scripts/run_mutations.py
python scripts/benchmark_10k.py
python scripts/offline_probe.py
python scripts/verify_release.py
```

## Inputs

- Single trade: `frictionledger.trade/v1` JSON (see `examples/FL-A.json`,
  `examples/schema/trade.schema.json`).
- Batch: `frictionledger.batch/v1`, at most 10,000 trades, input file at most
  2 MiB (`examples/batch-100.json`).
- Reports: `frictionledger.report/v1` JSON plus a per-leg CSV ledger. Exports are
  written atomically; a failed multi-file export rolls back to the previous
  generation, and any rollback or cleanup failure is reported with the affected
  paths instead of being silently dropped.

## Verification

The frozen release was verified on the build VM (Ubuntu 24.04, Python 3.12.3):

- 572 pytest tests pass, including 8 golden fixtures (FL-A…FL-H).
- An independent `fractions.Fraction` oracle (it does not call the main
  implementation) agrees on all golden fixtures and on 1,000 fixed-seed generated
  cases (parity 100%, max abs error ≈ 2.4e-54 against a 1e-12 tolerance).
- 8 semantic mutations (half/full spread swaps, single-leg fees, sign flips, stop
  anchor misuse, favourable slippage, reversed tick rounding) are all killed.
- 10,000-trade batch calculation completes within the 3 s budget (median ≈ 2.4 s
  wall on the loaded build VM; ≈ 1.9 s CPU time).
- Offline probe passes: static scan, a no-network namespace run of the full
  CLI/UI flow, and a Streamlit server audit show zero external requests.
- Identical inputs produce byte-identical reports across repeated runs.

Full evidence: `release/TEST_REPORT.md`, `release/PERFORMANCE_REPORT.md`,
`release/OFFLINE_REPORT.md`, `release/logs/`, and the review trajectory in
`FINAL_REVIEW_BRIEF.md`.

## Limitations — read before use

- **Not a backtest engine.** No strategy execution, no order matching, no market
  data, no broker connection, no trading advice.
- **Does not estimate real friction.** Spread, slippage and fee parameters are
  user inputs. The tool computes their consequences; it does not measure what a
  real venue would charge, and it does not model market impact, queue position,
  partial fills, latency, funding, borrow fees, taxes, rebates, maker/taker
  conditions, tiered fee schedules or FX conversion.
- **One complete round trip per trade** (one entry fill, one exit fill). Prices
  must be positive; negative-price assets are out of scope.
- **Stop semantics are the product's own reference definition.** `stop_trigger_mid`
  is expressed in mid terms; real venues trigger on last/bid/ask/mark/index prices
  under their own rules, which this tool does not simulate. Intrabar path
  inference is out of scope.
- **Windows: NOT_TESTED.** Development and all verification ran on Linux
  (Ubuntu 24.04, Python 3.12.3). The code uses only the standard library plus
  Streamlit/Plotly and is expected to run on Windows, but no Windows run is
  claimed as evidence.
- Which spread convention matches a given engine or venue is the user's
  responsibility to confirm against that engine's documentation.

## Project layout

```text
src/frictionledger/   core calculation, validation, JSON/CSV I/O, CLI
app.py, ui/           Streamlit interface and charts (no duplicated formulas)
examples/             FL-A…FL-D inputs, batch-100, JSON schemas
tests/                unit, integration, Fraction oracle, golden fixtures
scripts/              parity, mutations, benchmark, offline probe, release tools
evidence/             environment, test, performance, offline, screenshot, review evidence
release/              frozen release package (source.zip, manifest, reports, packs)
PROJECT_BOOK.md       frozen product contract (spec 1.0.0)
IMPLEMENTATION_PLAN.md  frozen implementation plan (spec 1.0.0)
```

## License

MIT — see `LICENSE`. Third-party dependency licenses are inventoried in
`THIRD_PARTY_NOTICES.md`.
```

## FILE: THIRD_PARTY_NOTICES.md LINES 1-76 FILE_SHA256 9c209fd4ade7cb30c357bf6924f8bfce3ae5cb50196afe66a9064f58c67f261a FILE_BYTES 4335

```text
# Third-party notices

FrictionLedger itself is MIT-licensed (see `LICENSE`). It depends on the
third-party Python distributions below, pinned in `requirements.lock`.
Licenses were verified at release freeze (P050-T012) from the installed
distributions' package metadata (`License-Expression` / `License` fields and
license classifiers) and, where the metadata carried only a classifier, from
the distribution's bundled license file. No third-party source code is copied
into this repository; the packages are used as installed dependencies only.

Direct dependencies (declared in `pyproject.toml`): Streamlit, Plotly, and
pytest (development/test only). Everything else is a transitive dependency of
those. The FrictionLedger calculation core imports only the Python standard
library; NumPy/Pandas/PyArrow appear solely as Streamlit transitive
dependencies and are not imported by product code.

| Distribution | Version | License | Role |
|---|---|---|---|
| altair | 6.4.0 | BSD-3-Clause | transitive (Streamlit) |
| anyio | 4.16.0 | MIT | transitive (Streamlit/Starlette) |
| attrs | 26.1.0 | MIT | transitive (pytest/jsonschema) |
| certifi | 2026.11.20 | MPL-2.0 | transitive (requests) |
| charset-normalizer | 3.5.3 | MIT | transitive (requests) |
| click | 8.5.1 | BSD-3-Clause | transitive (Streamlit/Uvicorn) |
| h11 | 0.16.0 | MIT | transitive (Uvicorn) |
| idna | 3.22 | BSD-3-Clause | transitive (requests) |
| iniconfig | 2.3.1 | MIT | transitive (pytest) |
| itsdangerous | 2.2.0 | BSD-3-Clause | transitive (Streamlit) |
| Jinja2 | 3.1.6 | BSD-3-Clause | transitive (Streamlit) |
| jsonschema | 4.26.0 | MIT | transitive (Streamlit) |
| jsonschema-specifications | 2025.9.1 | MIT | transitive (jsonschema) |
| MarkupSafe | 3.0.4 | BSD-3-Clause | transitive (Jinja2) |
| narwhals | 2.31.0 | MIT | transitive (Streamlit/Plotly) |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | transitive (Streamlit/Pandas) |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | transitive (pytest/Streamlit) |
| pandas | 3.1.2 | BSD-3-Clause | transitive (Streamlit) |
| pillow | 13.0.0 | MIT-CMU | transitive (Streamlit) |
| plotly | 6.9.0 | MIT | **direct** (charts) |
| pluggy | 1.7.0 | MIT | transitive (pytest) |
| protobuf | 7.37.0 | BSD-3-Clause | transitive (Streamlit) |
| pyarrow | 26.0.1 | Apache-2.0 | transitive (Streamlit/Pandas) |
| pydeck | 0.9.4 | Apache-2.0 | transitive (Streamlit) |
| Pygments | 2.21.0 | BSD-2-Clause | transitive (pytest) |
| pytest | 9.2.0 | MIT | **direct** (dev/test) |
| python-dateutil | 4.0.0 | BSD-3-Clause | transitive (Pandas) |
| python-multipart | 0.0.34 | Apache-2.0 | transitive (Streamlit/Starlette) |
| referencing | 0.37.0 | MIT | transitive (jsonschema) |
| requests | 2.34.2 | Apache-2.0 | transitive (Streamlit) |
| rpds-py | 2026.9.1 | MIT | transitive (jsonschema) |
| starlette | 1.10.0 | BSD-3-Clause | transitive (Streamlit) |
| streamlit | 1.68.0 | Apache-2.0 | **direct** (web UI) |
| typing_extensions | 4.16.0 | PSF-2.0 | transitive |
| tzdata | 2026.6 | Apache-2.0 | transitive (Pandas) |
| urllib3 | 2.8.0 | MIT | transitive (requests) |
| uvicorn | 0.57.0 | BSD-3-Clause | transitive (Streamlit) |
| watchdog | 7.1.1 | Apache-2.0 | transitive (Streamlit) |
| websockets | 17.4 | BSD-3-Clause | transitive (Streamlit/Uvicorn) |

Notes on individual verifications:

- `itsdangerous` and `Jinja2` metadata carry a BSD classifier without a
  license expression; their bundled `LICENSE.txt` files (Pallets) are the
  BSD 3-Clause text, recorded above.
- `pydeck` metadata states "Apache License 2.0"; its bundled license file is
  the Apache License 2.0 text, recorded as Apache-2.0.
- `numpy` declares a compound expression covering its bundled components
  (BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0); reproduced verbatim.
- `packaging` is dual-licensed (Apache-2.0 OR BSD-2-Clause).
- `certifi` (MPL-2.0) is a data bundle of CA certificates used unmodified as
  a requests dependency; no MPL-licensed code is modified or redistributed
  in this repository.

Reference material consulted during design (backtesting.py issue/PR
discussions, NautilusTrader documentation, academic papers) is cited in
`PROJECT_BOOK.md` §15. No code from those projects is included; vectorbt in
particular is neither a dependency nor a source of copied code.
```
