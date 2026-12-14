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
