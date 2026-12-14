# REVIEW_PACK_16.md — P050 FrictionLedger T011 review pack 16/22

## FILE: tests/oracle/test_parity.py LINES 1-305 FILE_SHA256 1457a70022a78ecd0ba6b6557b778090c97248f05c58f077e6b30c070f6a8853 FILE_BYTES 13053

```text
"""Oracle parity suite (P050-T007).

Covers IMPLEMENTATION_PLAN section 9.1-9.3 and PROJECT_BOOK V01-V08:
- the 8 golden fixtures: main Decimal output must equal the Golden
  expected values exactly (section 5.3, zero tolerance, F10); the
  Fraction-oracle conversion comparison keeps the section 5.3 1e-12
  tolerance, with tick and fee rounding exact;
- 1,000 fixed-seed (20261129) generated cases at 100% parity;
- property assertions on the goldens and all 1,000 generated cases:
  conservation, non-negative cost components, ENTRY_MID trigger
  invariance vs ENTRY_FILL trigger sensitivity, LONG/SHORT
  flat-market symmetry, 100x canonical-hash stability;
- the 8 section-9.3 semantic mutations, each required to be detected.
"""

from __future__ import annotations

import copy
import json
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import casegen  # noqa: E402
import fraction_oracle as fo  # noqa: E402
import parity_lib  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = ROOT / "tests" / "golden"
VALID_GOLDENS = ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]


def _golden(gid: str) -> dict:
    return json.loads((GOLDEN_DIR / f"{gid}.json").read_text(encoding="utf-8"))


def _expected_map(oracle: dict) -> dict[str, Fraction]:
    e, x = oracle["entry"], oracle["exit"]
    values = {
        "entry_fill": e["fill_price"], "exit_fill": x["fill_price"],
        "entry_spread_per_fill_bps": e["spread_per_fill_bps"],
        "exit_spread_per_fill_bps": x["spread_per_fill_bps"],
        "spread_per_fill_bps": e["spread_per_fill_bps"],
        "entry_spread_cost": e["spread_cost"], "exit_spread_cost": x["spread_cost"],
        "entry_slippage_cost": e["slippage_cost"], "exit_slippage_cost": x["slippage_cost"],
        "entry_rounding_cost": e["rounding_cost"], "exit_rounding_cost": x["rounding_cost"],
        "entry_commission": e["commission"], "exit_commission": x["commission"],
        "round_trip_spread_cost": e["spread_cost"] + x["spread_cost"],
        "round_trip_slippage_cost": e["slippage_cost"] + x["slippage_cost"],
        "round_trip_commission": e["commission"] + x["commission"],
        "gross_pnl": oracle["gross_pnl"], "total_friction": oracle["total_friction"],
        "net_pnl": oracle["net_pnl"], "friction_bps": oracle["friction_bps"],
    }
    if oracle["stop"] is not None:
        s = oracle["stop"]
        values.update({
            "stop_anchor_price": s["anchor_price"],
            "stop_trigger_mid": s["stop_trigger_mid"],
            "stop_exit_fill": s["exit_fill_price"],
            "stop_exit_spread_cost": s["exit_spread_cost"],
            "stop_exit_slippage_cost": s["exit_slippage_cost"],
            "stop_exit_rounding_cost": s["exit_rounding_cost"],
            "stop_exit_commission": s["exit_commission"],
            "net_pnl_at_stop": s["net_pnl_at_stop"],
        })
    return values


# --- independence -----------------------------------------------------------

def test_oracle_module_imports_no_main_implementation():
    source = (Path(__file__).resolve().parent / "fraction_oracle.py").read_text(encoding="utf-8")
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith(("import ", "from ")):
            assert "frictionledger" not in stripped, f"oracle imports main implementation: {line}"


# --- golden fixtures (V01, V04, V06, V07) -----------------------------------

@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_expected_matches_oracle(gid):
    golden = _golden(gid)
    oracle_values = _expected_map(fo.calculate(golden["input"]))
    for key, text in golden["expected"].items():
        if key in ("entry_order_side", "exit_order_side", "stop_anchor"):
            continue
        assert fo.parse_expected(text) == oracle_values[key], f"{gid}.{key}"


@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_main_vs_oracle_parity(gid):
    errors, worst = parity_lib.compare_case(_golden(gid)["input"])
    assert errors == [], f"{gid}: {errors}"
    assert worst <= parity_lib.TOLERANCE


@pytest.mark.parametrize("gid", VALID_GOLDENS)
def test_golden_main_matches_golden_expected_exactly(gid):
    """F10 / PLAN section 5.3: Decimal main output must equal the Golden
    expected decimal strings exactly — zero tolerance, every key."""
    golden = _golden(gid)
    errors = parity_lib.compare_main_to_expected(golden["input"], golden["expected"])
    assert errors == [], f"{gid}: {errors}"


@pytest.mark.parametrize("gid", ["FL-A", "FL-E", "FL-G"])
def test_golden_exact_gate_detects_1e13_corruption(gid):
    """F10 acceptance: corrupting any Golden value by 1e-13 turns the
    exact gate red (the old 1e-12-tolerance gate would have passed).
    FL-E covers the fraction-valued friction_bps entry."""
    golden = _golden(gid)
    for key, text in golden["expected"].items():
        if key in ("entry_order_side", "exit_order_side", "stop_anchor"):
            continue
        corrupted = dict(golden["expected"])
        shifted = Fraction(text) + Fraction(1, 10 ** 13)
        corrupted[key] = f"{shifted.numerator}/{shifted.denominator}"
        errors = parity_lib.compare_main_to_expected(golden["input"], corrupted)
        assert errors, f"{gid}.{key}: 1e-13 corruption not detected"


def test_golden_fl_h_rejected_by_oracle_and_main():
    from frictionledger.validation import InvalidInputError, parse_trade

    golden = _golden("FL-H")
    assert golden["expected"] == {"error": "INVALID_INPUT", "field": "entry.spread_bps"}
    with pytest.raises(fo.OracleInvalidInput) as oracle_exc:
        fo.calculate(golden["input"])
    assert oracle_exc.value.field == "entry.spread_bps"
    with pytest.raises(InvalidInputError) as main_exc:
        parse_trade(golden["input"])
    assert main_exc.value.field == "entry.spread_bps"


def test_section_8_book_values():
    """PROJECT_BOOK 8.1 / 8.2 / 8.3 pinned independently of golden files."""
    fl_a = fo.calculate(_golden("FL-A")["input"])
    assert fl_a["entry"]["fill_price"] == Fraction("100.15")
    assert fl_a["exit"]["fill_price"] == Fraction("99.85")
    assert fl_a["total_friction"] == Fraction(4)
    assert fl_a["net_pnl"] == Fraction(-4)
    assert fl_a["friction_bps"] == Fraction(40)

    fl_c = fo.calculate(_golden("FL-C")["input"])
    assert fl_c["entry"]["fill_price"] == Fraction("100.25")
    assert fl_c["exit"]["fill_price"] == Fraction("99.75")
    assert fl_c["net_pnl"] == Fraction(-6)

    assert fo.calculate(_golden("FL-F")["input"])["stop"]["stop_trigger_mid"] == Fraction(99)
    assert fo.calculate(_golden("FL-G")["input"])["stop"]["stop_trigger_mid"] == Fraction("99.1485")


# --- generated parity (V02) --------------------------------------------------

def test_generated_1000_cases_parity_100_percent():
    cases = casegen.generate_cases(seed=20261129, count=1000)
    failures = []
    worst = Fraction(0)
    for case in cases:
        errors, case_worst = parity_lib.compare_case(case)
        worst = max(worst, case_worst)
        if errors:
            failures.append((case["trade_id"], errors))
    assert failures == [], f"{len(failures)} failing cases, first: {failures[:1]}"
    assert worst <= parity_lib.TOLERANCE


# --- properties (V03, V05, V06, V12) -----------------------------------------

def _assert_properties(case: dict) -> None:
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.validation import parse_trade

    oracle = fo.calculate(case)
    ledger = calculate_trade(parse_trade(case))

    # Conservation, exact on both sides (section 6.5).
    assert oracle["gross_pnl"] - oracle["net_pnl"] == oracle["total_friction"]
    assert ledger.gross_pnl - ledger.net_pnl == ledger.total_friction
    components = (
        ledger.entry_ledger.spread_cost + ledger.exit_ledger.spread_cost
        + ledger.entry_ledger.slippage_cost + ledger.exit_ledger.slippage_cost
        + ledger.entry_ledger.rounding_cost + ledger.exit_ledger.rounding_cost
        + ledger.entry_ledger.commission + ledger.exit_ledger.commission
    )
    assert components == ledger.total_friction

    # Every cost component is non-negative (sections 6.3-6.4).
    for leg in (oracle["entry"], oracle["exit"]):
        for field_name in ("spread_cost", "slippage_cost", "rounding_cost", "commission"):
            assert leg[field_name] >= 0, (case["trade_id"], field_name)
    for main_leg in (ledger.entry_ledger, ledger.exit_ledger):
        assert main_leg.spread_cost >= 0 and main_leg.slippage_cost >= 0
        assert main_leg.rounding_cost >= 0 and main_leg.commission >= 0

    # Tick fills sit exactly on the tick grid when a tick is set.
    tick = Fraction(case.get("tick_size", "0"))
    if tick > 0:
        for leg in (oracle["entry"], oracle["exit"]):
            assert (leg["fill_price"] / tick).denominator == 1
        if oracle["stop"] is not None:
            assert (oracle["stop"]["exit_fill_price"] / tick).denominator == 1


def test_properties_on_goldens_and_all_generated_cases():
    """F10 / V03: conservation (gross-net == total_friction, exact) and the
    other properties are asserted on every Golden and all 1,000 generated
    cases — no 200-case sample."""
    for gid in VALID_GOLDENS:
        _assert_properties(_golden(gid)["input"])
    for case in casegen.generate_cases(seed=20261129, count=1000):
        _assert_properties(case)


def test_stop_anchor_trigger_sensitivity():
    """ENTRY_MID trigger ignores entry costs; ENTRY_FILL follows entry fill."""
    base = _golden("FL-F")["input"]
    dearer = copy.deepcopy(base)
    dearer["entry"]["spread_bps"] = "80"
    dearer["entry"]["slippage_bps"] = "40"

    mid_before = fo.calculate(base)["stop"]
    mid_after = fo.calculate(dearer)["stop"]
    assert mid_before["stop_trigger_mid"] == mid_after["stop_trigger_mid"]
    assert mid_before["net_pnl_at_stop"] != mid_after["net_pnl_at_stop"]

    fill_base = copy.deepcopy(base)
    fill_base["stop"]["anchor"] = "ENTRY_FILL"
    fill_dearer = copy.deepcopy(dearer)
    fill_dearer["stop"]["anchor"] = "ENTRY_FILL"
    assert (fo.calculate(fill_base)["stop"]["stop_trigger_mid"]
            != fo.calculate(fill_dearer)["stop"]["stop_trigger_mid"])

    # Same properties through the main implementation.
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.validation import parse_trade

    def main_trigger(case):
        return calculate_trade(parse_trade(case)).stop_ledger.stop_trigger_mid

    assert main_trigger(base) == main_trigger(dearer)
    assert main_trigger(fill_base) != main_trigger(fill_dearer)


def test_long_short_flat_market_symmetry():
    """Tick-free flat market: LONG and SHORT pay identical friction (V05)."""
    long_case = _golden("FL-A")["input"]
    short_case = _golden("FL-B")["input"]
    long_oracle, short_oracle = fo.calculate(long_case), fo.calculate(short_case)
    assert long_oracle["total_friction"] == short_oracle["total_friction"]
    assert long_oracle["net_pnl"] == short_oracle["net_pnl"]
    mid = Fraction(100)
    assert long_oracle["entry"]["fill_price"] - mid == mid - short_oracle["entry"]["fill_price"]
    assert long_oracle["exit"]["fill_price"] - mid == mid - short_oracle["exit"]["fill_price"]
    assert long_oracle["entry"]["order_side"] == "BUY"
    assert short_oracle["entry"]["order_side"] == "SELL"


def test_canonical_hash_stable_over_100_repetitions():
    case = _golden("FL-G")["input"]
    hashes = {parity_lib.canonical_hash(case) for _ in range(100)}
    assert len(hashes) == 1


# --- mutations (V08, plan section 9.3) ---------------------------------------

# Each mutation must be exposed by at least one golden parity check or
# generated-case parity check (mutated oracle vs correct main).
_MUTATION_WITNESSES = {
    "M1_quote_width_no_half": ["FL-A"],
    "M2_per_fill_halved": ["FL-C"],
    "M3_entry_only_spread": ["FL-A"],
    "M4_exit_only_commission": ["FL-A"],
    "M5_short_sign_inverted": ["FL-B"],
    "M6_entry_fill_uses_mid": ["FL-G"],
    "M7_favourable_slippage": ["FL-A"],
    "M8_tick_rounding_reversed": ["FL-E"],
}


@pytest.mark.parametrize("mutation", fo.MUTATIONS)
def test_mutation_detected_by_golden_parity(mutation):
    detected = False
    for gid in _MUTATION_WITNESSES[mutation]:
        errors, _ = parity_lib.compare_case(_golden(gid)["input"], mutation=mutation)
        if errors:
            detected = True
    assert detected, f"mutation {mutation} survived its golden witnesses"


@pytest.mark.parametrize("mutation", fo.MUTATIONS)
def test_mutation_detected_by_generated_parity(mutation):
    detected = False
    for case in casegen.generate_cases(seed=20261129, count=200):
        errors, _ = parity_lib.compare_case(case, mutation=mutation)
        if errors:
            detected = True
            break
    assert detected, f"mutation {mutation} survived 200 generated cases"
```

## FILE: tests/test_smoke.py LINES 1-12 FILE_SHA256 c95067abce84ed08752d7cf21d7ef5c4f6b99d9e9a14a645c8e31282184d1da8 FILE_BYTES 316

```text
"""Skeleton smoke test (P050-T001).

Placeholder only: proves the package imports and pytest runs green on the
empty skeleton. Real unit tests arrive with P050-T002 onward; this file is
replaced/expanded then.
"""

import frictionledger


def test_package_imports():
    assert frictionledger.__version__ == "0.1.0"
```

## FILE: tests/unit/test_charts.py LINES 1-155 FILE_SHA256 7f54e8ed7a2e35ba0145341721827443ae53df4a242efa8404132d47c8bb854c FILE_BYTES 5744

```text
"""P050-T009 chart-builder tests.

Anchored to PROJECT_BOOK §5.1 (cost waterfall; sensitivity figure
with spread bps x slippage bps and net P&L values), §5.2 (every
figure keeps its spread-convention label) and the P050-T009
completion definition: each chart is labelled with its spread
convention and its numbers come from the core API.
"""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frictionledger.core.ledger import calculate_trade
from frictionledger.core.sensitivity import (
    DEFAULT_SLIPPAGE_BPS,
    DEFAULT_SPREAD_BPS,
    sensitivity_matrix,
    waterfall_data,
)
from frictionledger.validation import InvalidInputError, parse_trade
from ui.charts import parse_bps_grid, sensitivity_heatmap, waterfall_chart

EXAMPLES = ROOT / "examples"
D = Decimal


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


def _title(figure) -> str:
    return figure.layout.title.text


# --- waterfall chart -----------------------------------------------------------


def test_waterfall_title_names_trade_and_convention():
    figure = waterfall_chart(calculate_trade(_fl_a()), currency="USD")
    assert "FL-A" in _title(figure)
    assert "QUOTE_WIDTH" in _title(figure)
    assert "USD" in figure.layout.yaxis.title.text
    assert "P&L component" in figure.layout.xaxis.title.text


def test_waterfall_data_matches_core_waterfall():
    ledger = calculate_trade(_fl_a())
    figure = waterfall_chart(ledger, currency="USD")
    trace = figure.data[0]
    data = waterfall_data(ledger)
    assert list(trace.x) == [item.label for item in data.items]
    assert list(trace.measure) == [item.measure for item in data.items]
    assert list(trace.y) == pytest.approx(
        [float(item.value) for item in data.items]
    )
    # §8.1: Gross 0, costs -1/-1/-0.5/-0.5/0/-0.5/-0.5, Net -4.
    assert list(trace.y) == pytest.approx([0, -1, -1, -0.5, -0.5, 0, -0.5, -0.5, -4])
    assert "QUOTE_WIDTH" in trace.hovertemplate


def test_waterfall_per_fill_title_uses_its_convention():
    trade = parse_trade(json.loads((EXAMPLES / "FL-C.json").read_text(encoding="utf-8")))
    figure = waterfall_chart(calculate_trade(trade), currency="USD")
    assert "PER_FILL_ADVERSE" in _title(figure)
    assert list(figure.data[0].y)[-1] == pytest.approx(-6.0)  # §8.2


# --- sensitivity heatmap -------------------------------------------------------


def test_heatmap_title_and_axes_name_convention_and_units():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    figure = sensitivity_heatmap(matrix, currency="USD")
    assert "FL-A" in _title(figure)
    assert "QUOTE_WIDTH" in _title(figure)
    assert "bps" in figure.layout.xaxis.title.text
    assert "bps" in figure.layout.yaxis.title.text
    assert "QUOTE_WIDTH" in figure.data[0].colorbar.title.text
    assert "USD" in figure.data[0].colorbar.title.text


def test_heatmap_grid_values_match_matrix():
    matrix = sensitivity_matrix(_fl_a(), DEFAULT_SPREAD_BPS, DEFAULT_SLIPPAGE_BPS)
    figure = sensitivity_heatmap(matrix, currency="USD")
    trace = figure.data[0]
    assert list(trace.x) == [0.0, 10.0, 20.0, 40.0, 80.0]
    assert list(trace.y) == [0.0, 5.0, 10.0, 20.0]
    z = [list(row) for row in trace.z]
    assert len(z) == 4 and all(len(row) == 5 for row in z)
    # Slippage-5 row (index 1), spread-20 column (index 2): FL-A itself.
    assert z[1][2] == pytest.approx(-4.0)
    assert trace.text[1][2] == "-4"
    expected = [[float(value) for value in row] for row in matrix.net_pnl_grid()]
    assert z == [pytest.approx(row) for row in expected]


def test_heatmap_per_fill_convention_label():
    trade = parse_trade(json.loads((EXAMPLES / "FL-C.json").read_text(encoding="utf-8")))
    matrix = sensitivity_matrix(trade, [D(20)], [D(5)])
    figure = sensitivity_heatmap(matrix, currency="USD")
    assert "PER_FILL_ADVERSE" in _title(figure)
    assert figure.data[0].z[0][0] == pytest.approx(-6.0)


# --- grid text parsing ---------------------------------------------------------


def test_parse_bps_grid_accepts_comma_separated_decimals():
    assert parse_bps_grid("0,10, 20,40.5", "sensitivity.spread_bps_values") == (
        D("0"),
        D("10"),
        D("20"),
        D("40.5"),
    )


@pytest.mark.parametrize("text", ["", "10,,20", "abc", "10,"])
def test_parse_bps_grid_rejects_malformed_text(text):
    with pytest.raises(InvalidInputError):
        parse_bps_grid(text, "sensitivity.spread_bps_values")


# --- discipline ----------------------------------------------------------------


def test_charts_source_copies_no_core_formula():
    source = (ROOT / "ui" / "charts.py").read_text(encoding="utf-8")
    assert "waterfall_data" in source  # numbers come from the core
    assert "10000" not in source
    assert "compute_leg_price" not in source
    assert "calculate_fee" not in source


# --- app smoke: charts wired into the main result area -------------------------

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_apptest_shows_waterfall_and_sensitivity_sections():
    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    subheaders = [element.value for element in at.subheader]
    assert "Cost waterfall" in subheaders
    assert "Scenario sensitivity" in subheaders
    assert len(at.download_button) == 2  # T008 downloads unchanged
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Net P&L"] == "-4.00 USD"  # §8.1 FL-A default
```

## FILE: tests/unit/test_cli.py LINES 1-183 FILE_SHA256 a4c1aaf6f92d71b753e38a47d36d726f9d3209c10c912c89c5b0e85de068ebc8 FILE_BYTES 5994

```text
"""CLI tests for FrictionLedger (P050-T006, PROJECT_BOOK §7.3).

Covers the three acceptance commands plus the failure contract: invalid
input exits non-zero with the field-level error on stderr.
"""

from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.cli import main

REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = REPO_ROOT / "examples"


def _invalid_trade_file(tmp_path: Path) -> Path:
    data = json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8"))
    data["quantity"] = 10.5  # JSON float: rejected at field "quantity"
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_validate_trade_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(EXAMPLES / "FL-A.json")]) == 0
    out = capsys.readouterr().out
    assert "OK FL-A" in out


def test_validate_batch_exit_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", str(EXAMPLES / "batch-100.json")]) == 0
    assert "OK batch trades=100" in capsys.readouterr().out


def test_validate_invalid_exit_nonzero_field_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _invalid_trade_file(tmp_path)
    assert main(["validate", str(path)]) != 0
    err = capsys.readouterr().err
    assert "INVALID_INPUT" in err
    assert "quantity" in err


def test_validate_missing_file_exit_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["validate", str(tmp_path / "nope.json")]) != 0
    assert "INVALID_INPUT" in capsys.readouterr().err


def test_calculate_writes_report_and_prints_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_path = tmp_path / "build" / "FL-A.report.json"
    code = main(
        ["calculate", str(EXAMPLES / "FL-A.json"), "--out", str(out_path)]
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "net_pnl=-4" in stdout
    assert "total_friction=4" in stdout
    assert "calculation_version=frictionledger.calc/v1" in stdout

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 1
    row = report["rows"][0]
    assert row["trade_id"] == "FL-A"
    assert Decimal(row["net_pnl"]) == Decimal("-4.00")
    assert Decimal(row["total_friction"]) == Decimal("4.00")


def test_calculate_without_out_still_prints_summary(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["calculate", str(EXAMPLES / "FL-A.json")]) == 0
    assert "net_pnl=-4" in capsys.readouterr().out


def test_calculate_stop_trade_prints_stop_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["calculate", str(EXAMPLES / "FL-D-stop.json")]) == 0
    out = capsys.readouterr().out
    assert "stop_trigger_mid=99" in out
    assert "exit_fill_price=" in out
    assert "net_pnl_at_stop=" in out


def test_calculate_invalid_exit_nonzero_no_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = _invalid_trade_file(tmp_path)
    out_path = tmp_path / "should-not-exist.json"
    assert main(["calculate", str(bad), "--out", str(out_path)]) != 0
    assert "quantity" in capsys.readouterr().err
    assert not out_path.exists()


def test_batch_writes_csv_and_json_and_prints_totals(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = tmp_path / "build" / "ledger.csv"
    json_path = tmp_path / "build" / "report.json"
    code = main(
        [
            "batch",
            str(EXAMPLES / "batch-100.json"),
            "--csv",
            str(csv_path),
            "--json",
            str(json_path),
        ]
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "trades=100" in stdout

    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["schema"] == "frictionledger.report/v1"
    assert report["trade_count"] == 100
    totals = report["totals"]
    assert f"gross_pnl={totals['gross_pnl']}" in stdout
    assert f"total_friction={totals['total_friction']}" in stdout
    assert f"net_pnl={totals['net_pnl']}" in stdout
    assert (
        Decimal(totals["gross_pnl"]) - Decimal(totals["net_pnl"])
        == Decimal(totals["total_friction"])
    )

    csv_lines = csv_path.read_text(encoding="utf-8").splitlines()
    assert csv_lines[0].startswith("trade_id,leg,order_side,")
    assert len(csv_lines) == 1 + 2 * 100


def test_batch_invalid_exit_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = json.loads((EXAMPLES / "batch-100.json").read_text(encoding="utf-8"))
    data["trades"][3]["side"] = "SIDEWAYS"
    bad = tmp_path / "bad-batch.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    assert main(["batch", str(bad), "--json", str(tmp_path / "r.json")]) != 0
    err = capsys.readouterr().err
    assert "trades[3].side" in err
    assert not (tmp_path / "r.json").exists()


def test_unknown_subcommand_exits_nonzero() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["frobnicate"])
    assert excinfo.value.code != 0


def test_module_entry_point_subprocess() -> None:
    """`python -m frictionledger` (§7.3) works as a real process."""
    ok = subprocess.run(
        [sys.executable, "-m", "frictionledger", "validate", "examples/FL-A.json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ok.returncode == 0, ok.stderr
    assert "OK FL-A" in ok.stdout

    bad = subprocess.run(
        [sys.executable, "-m", "frictionledger", "validate", "examples/nope.json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert bad.returncode != 0
    assert "INVALID_INPUT" in bad.stderr
```

## FILE: tests/unit/test_fees.py LINES 1-218 FILE_SHA256 169ebf4b60a5e18c202757786721844c411ace4f1354c857be3719f9585082b6 FILE_BYTES 8062

```text
"""P050-T004 commission tests.

Anchored to PROJECT_BOOK §6.4: per-leg
``raw_fee = fixed + per_unit*q + notional_rate*(q*M*fill)`` and
``fee = round_currency(max(minimum, raw_fee), currency_decimals, HALF_UP)``.
Entry and exit are charged once each under their own schedule, and each
leg's minimum binds independently. The §8.1 full-table assertions live
in test_fla_full.py.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from frictionledger.core.fees import calculate_fee, raw_fee, round_currency
from frictionledger.core.ledger import calculate_trade
from frictionledger.models import CommissionSchedule
from frictionledger.validation import InvalidInputError, parse_trade

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

D = Decimal


def _schedule(fixed="0", per_unit="0", notional="0", minimum="0") -> CommissionSchedule:
    return CommissionSchedule(
        fixed_per_order=D(fixed),
        per_unit=D(per_unit),
        notional_rate=D(notional),
        minimum=D(minimum),
    )


def _fl_a():
    return parse_trade(json.loads((EXAMPLES / "FL-A.json").read_text(encoding="utf-8")))


# --- §6.4 components -----------------------------------------------------


def test_fixed_only_charged_once_per_leg():
    fee = calculate_fee(_schedule(fixed="1.25"), D("10"), D("1"), D("100"), 2)
    assert fee == D("1.25")


def test_per_unit_scales_with_quantity():
    fee = calculate_fee(_schedule(per_unit="0.07"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.70")


def test_notional_rate_on_fill_notional():
    # §8.1 FL-A leg: 0.0005 * (10 * 1 * 100.15) = 0.50075 -> 0.50.
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("100.15"), 2)
    assert fee == D("0.50")
    # Exit leg: 0.0005 * (10 * 1 * 99.85) = 0.49925 -> 0.50.
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("99.85"), 2)
    assert fee == D("0.50")


def test_notional_includes_multiplier():
    fee = calculate_fee(_schedule(notional="0.001"), D("10"), D("2"), D("100"), 2)
    assert fee == D("2.00")  # 0.001 * (10 * 2 * 100)


def test_all_components_combine():
    schedule = _schedule(fixed="0.30", per_unit="0.02", notional="0.001")
    # raw = 0.30 + 0.02*10 + 0.001*(10*1*100) = 0.30 + 0.20 + 1.00
    assert raw_fee(schedule, D("10"), D("1"), D("100")) == D("1.50")
    assert calculate_fee(schedule, D("10"), D("1"), D("100"), 2) == D("1.50")


def test_zero_schedule_is_free():
    assert calculate_fee(_schedule(), D("10"), D("1"), D("100"), 2) == D("0.00")


# --- minimum (§6.4: per leg, applied before currency rounding) -----------


def test_minimum_binds_when_raw_below_it():
    fee = calculate_fee(_schedule(fixed="0.10", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.75")


def test_minimum_ignored_when_raw_above_it():
    fee = calculate_fee(_schedule(fixed="2.00", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("2.00")


def test_minimum_equal_to_raw():
    fee = calculate_fee(_schedule(fixed="0.75", minimum="0.75"), D("10"), D("1"), D("100"), 2)
    assert fee == D("0.75")


def test_minimum_applied_before_currency_rounding():
    # max(minimum, raw) first, then HALF_UP: 0.005 -> 0.01, 0.004 -> 0.00.
    assert calculate_fee(_schedule(minimum="0.005"), D("1"), D("1"), D("100"), 2) == D("0.01")
    assert calculate_fee(_schedule(minimum="0.004"), D("1"), D("1"), D("100"), 2) == D("0.00")


def test_minimum_binds_independently_per_leg():
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="0.10", minimum="0.90"),
        commission_exit=_schedule(fixed="2.00", minimum="0.90"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission == D("0.90")  # minimum binds
    assert ledger.exit_ledger.commission == D("2.00")  # raw above minimum


# --- currency rounding: ROUND_HALF_UP (§6.4) -----------------------------


@pytest.mark.parametrize(
    ("amount", "decimals", "expected"),
    [
        ("0.005", 2, "0.01"),  # exact half rounds up
        ("0.004", 2, "0.00"),
        ("0.015", 2, "0.02"),
        ("2.675", 2, "2.68"),  # Decimal-string boundary (binary would give 2.67)
        ("2.665", 2, "2.67"),  # HALF_UP, not HALF_EVEN (which gives 2.66)
        ("2.5", 0, "3"),
        ("3.5", 0, "4"),
        ("0.000000005", 8, "0.00000001"),
        ("1.234567891", 8, "1.23456789"),
        ("10", 2, "10.00"),
    ],
)
def test_round_currency_half_up(amount, decimals, expected):
    assert round_currency(D(amount), decimals) == D(expected)


def test_fee_rounding_uses_half_up_at_half_cent():
    assert calculate_fee(_schedule(fixed="0.005"), D("1"), D("1"), D("100"), 2) == D("0.01")
    assert calculate_fee(_schedule(fixed="2.675"), D("1"), D("1"), D("100"), 2) == D("2.68")


def test_currency_decimals_zero_and_eight():
    assert calculate_fee(_schedule(fixed="2.5"), D("1"), D("1"), D("100"), 0) == D("3")
    assert calculate_fee(_schedule(fixed="0.000000005"), D("1"), D("1"), D("100"), 8) == D("0.00000001")


# --- bilateral: entry and exit each charged once (§6.4) ------------------


def test_entry_and_exit_use_their_own_schedules():
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="1.00"),
        commission_exit=_schedule(per_unit="0.05", notional="0.0005"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission == D("1.00")
    # exit: 0.05*10 + 0.0005*(10*1*99.85) = 0.50 + 0.49925 = 0.99925 -> 1.00
    assert ledger.exit_ledger.commission == D("1.00")
    # price-side friction 3.00 + commissions 2.00
    assert ledger.total_friction == D("5.00")
    assert ledger.net_pnl == D("-5.00")


def test_fixed_fee_not_doubled_within_a_leg():
    # A fixed_per_order is charged once per leg: two legs -> 2x, never more.
    trade = dataclasses.replace(
        _fl_a(),
        commission_entry=_schedule(fixed="0.40"),
        commission_exit=_schedule(fixed="0.40"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.commission + ledger.exit_ledger.commission == D("0.80")


def test_commission_uses_rounded_fill_price():
    # With tick rounding the notional base is the final (rounded) fill.
    trade = dataclasses.replace(
        _fl_a(),
        tick_size=D("0.25"),
        commission_entry=_schedule(notional="0.01"),
        commission_exit=_schedule(notional="0.01"),
    )
    ledger = calculate_trade(trade)
    assert ledger.entry_ledger.fill_price == D("100.25")  # 100.15 ceiling to 0.25 tick
    assert ledger.exit_ledger.fill_price == D("99.75")  # 99.85 floor to 0.25 tick
    assert ledger.entry_ledger.commission == D("10.03")  # 0.01*10*100.25 = 10.025 -> 10.03
    assert ledger.exit_ledger.commission == D("9.98")  # 0.01*10*99.75 = 9.975 -> 9.98


# --- defensive rejection (§6.4: no negative rates / rebates) -------------


@pytest.mark.parametrize("field", ["fixed_per_order", "per_unit", "notional_rate", "minimum"])
def test_negative_schedule_field_rejected(field):
    schedule = dataclasses.replace(_schedule(), **{field: D("-0.01")})
    with pytest.raises(InvalidInputError):
        calculate_fee(schedule, D("10"), D("1"), D("100"), 2)


@pytest.mark.parametrize("decimals", [-1, 9])
def test_currency_decimals_out_of_range_rejected(decimals):
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("1"), D("100"), decimals)


def test_non_positive_leg_inputs_rejected():
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("0"), D("1"), D("100"), 2)
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("0"), D("100"), 2)
    with pytest.raises(InvalidInputError):
        calculate_fee(_schedule(fixed="1"), D("10"), D("1"), D("0"), 2)


def test_fee_result_is_decimal():
    fee = calculate_fee(_schedule(notional="0.0005"), D("10"), D("1"), D("100.15"), 2)
    assert isinstance(fee, Decimal)
```
