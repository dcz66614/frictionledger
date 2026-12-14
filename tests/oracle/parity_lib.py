"""Parity comparison helpers: Decimal main implementation vs Fraction oracle.

This is test-side glue (P050-T007). It is the only oracle-suite module
that imports the main implementation, and it does so solely to *compare*
outputs field by field. Expected values always come from
``fraction_oracle``; nothing here feeds a main-implementation result
back into an expectation.

Comparison contract (IMPLEMENTATION_PLAN section 5.3): converted
Decimal outputs may differ from the exact Fraction reference by at
most 1e-12 absolute; tick rounding and currency-fee rounding must
agree item-for-item, so fill prices and commissions are compared
exactly (Fraction(Decimal) is an exact conversion).

Golden contract (section 5.3, F10): the Decimal main implementation
must match the Decimal Golden expected values *exactly* — zero
tolerance. ``compare_main_to_expected`` enforces that against the
Golden files' ``expected`` maps; the 1e-12 tolerance above applies
only to the Fraction-oracle conversion comparison, never to Golden.
"""

from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fraction_oracle  # noqa: E402

TOLERANCE = Fraction(1, 10 ** 12)

# Fields compared exactly (tick/fee rounding rules, plan section 5.3).
_EXACT_LEG_FIELDS = ("fill_price", "commission")
_EXACT_STOP_FIELDS = ("exit_fill_price", "exit_commission")
_LEG_FIELDS = (
    "mid_price", "spread_per_fill_bps", "spread_cost", "slippage_cost",
    "rounding_cost", "fill_price", "commission",
)
_STOP_FIELDS = (
    "anchor_price", "stop_trigger_mid", "exit_fill_price",
    "exit_spread_cost", "exit_slippage_cost", "exit_rounding_cost",
    "exit_commission", "net_pnl_at_stop",
)


def _main_ledger(case: dict):
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.validation import parse_trade

    return calculate_trade(parse_trade(case))


def _check(label: str, oracle_value: Fraction, main_value, exact: bool,
           errors: list[str], worst: list[Fraction]) -> None:
    main_frac = Fraction(main_value)  # Decimal -> Fraction is exact
    diff = abs(oracle_value - main_frac)
    if diff > worst[0]:
        worst[0] = diff
    limit = Fraction(0) if exact else TOLERANCE
    if diff > limit:
        errors.append(
            f"{label}: oracle={fraction_oracle.fmt_fraction(oracle_value)} "
            f"main={fraction_oracle.fmt_fraction(main_frac)} "
            f"diff={fraction_oracle.fmt_fraction(diff)}"
            + (" (exact match required)" if exact else "")
        )


def compare_case(case: dict, mutation: str | None = None) -> tuple[list[str], Fraction]:
    """Return (mismatch descriptions, max abs error) for one case.

    With ``mutation`` set, the mutated oracle is compared against the
    (correct) main implementation: a non-empty mismatch list means the
    mutation is *detected* by parity.
    """
    oracle = fraction_oracle.calculate(case, mutation=mutation)
    ledger = _main_ledger(case)
    errors: list[str] = []
    worst = [Fraction(0)]

    for leg_name, oracle_leg, main_leg in (
        ("entry", oracle["entry"], ledger.entry_ledger),
        ("exit", oracle["exit"], ledger.exit_ledger),
    ):
        if oracle_leg["order_side"] != main_leg.order_side.value:
            errors.append(f"{leg_name}.order_side: oracle={oracle_leg['order_side']} main={main_leg.order_side.value}")
        for field_name in _LEG_FIELDS:
            _check(f"{leg_name}.{field_name}", oracle_leg[field_name],
                   getattr(main_leg, field_name), field_name in _EXACT_LEG_FIELDS, errors, worst)

    for field_name in ("gross_pnl", "total_friction", "net_pnl", "friction_bps"):
        _check(field_name, oracle[field_name], getattr(ledger, field_name), False, errors, worst)

    oracle_stop, main_stop = oracle["stop"], ledger.stop_ledger
    if (oracle_stop is None) != (main_stop is None):
        errors.append(f"stop presence: oracle={oracle_stop is not None} main={main_stop is not None}")
    elif oracle_stop is not None:
        if oracle_stop["anchor"] != main_stop.anchor.value:
            errors.append(f"stop.anchor: oracle={oracle_stop['anchor']} main={main_stop.anchor.value}")
        for field_name in _STOP_FIELDS:
            _check(f"stop.{field_name}", oracle_stop[field_name],
                   getattr(main_stop, field_name), field_name in _EXACT_STOP_FIELDS, errors, worst)
    return errors, worst[0]


def main_expected_values(case: dict) -> dict[str, Decimal | str]:
    """Main-implementation outputs keyed exactly like a Golden ``expected`` map.

    Keys mirror ``tests/golden/*.json`` expected entries (including the
    string-valued order sides / stop anchor). Round-trip sums are taken
    under a wide local context so the comparison itself never rounds.
    """
    ledger = _main_ledger(case)
    e, x = ledger.entry_ledger, ledger.exit_ledger
    with localcontext() as ctx:
        ctx.prec = 100
        values: dict[str, Decimal | str] = {
            "entry_order_side": e.order_side.value,
            "exit_order_side": x.order_side.value,
            "entry_fill": e.fill_price, "exit_fill": x.fill_price,
            "entry_spread_per_fill_bps": e.spread_per_fill_bps,
            "exit_spread_per_fill_bps": x.spread_per_fill_bps,
            "spread_per_fill_bps": e.spread_per_fill_bps,
            "entry_spread_cost": e.spread_cost, "exit_spread_cost": x.spread_cost,
            "entry_slippage_cost": e.slippage_cost, "exit_slippage_cost": x.slippage_cost,
            "entry_rounding_cost": e.rounding_cost, "exit_rounding_cost": x.rounding_cost,
            "entry_commission": e.commission, "exit_commission": x.commission,
            "round_trip_spread_cost": e.spread_cost + x.spread_cost,
            "round_trip_slippage_cost": e.slippage_cost + x.slippage_cost,
            "round_trip_commission": e.commission + x.commission,
            "gross_pnl": ledger.gross_pnl, "total_friction": ledger.total_friction,
            "net_pnl": ledger.net_pnl, "friction_bps": ledger.friction_bps,
        }
        if ledger.stop_ledger is not None:
            s = ledger.stop_ledger
            values.update({
                "stop_anchor": s.anchor.value,
                "stop_anchor_price": s.anchor_price,
                "stop_trigger_mid": s.stop_trigger_mid,
                "stop_exit_fill": s.exit_fill_price,
                "stop_exit_spread_cost": s.exit_spread_cost,
                "stop_exit_slippage_cost": s.exit_slippage_cost,
                "stop_exit_rounding_cost": s.exit_rounding_cost,
                "stop_exit_commission": s.exit_commission,
                "net_pnl_at_stop": s.net_pnl_at_stop,
            })
    return values


def _is_terminating(frac: Fraction) -> bool:
    """True iff the reduced fraction has a finite decimal expansion."""
    denominator = frac.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    return denominator == 1


def compare_main_to_expected(case: dict, expected: dict) -> list[str]:
    """Exact main-vs-Golden comparison (F10): zero tolerance.

    Every Golden ``expected`` entry must have a mapped main value.
    String entries must match verbatim. Numeric entries follow the
    two clauses of PLAN section 5.3:

    - Decimal Golden values (finite decimal expansion — every entry
      except FL-E ``friction_bps``): the main Decimal must be exactly
      equal, zero tolerance (``Decimal('1') == Decimal('1.00')``, so a
      1e-13 corruption of any such Golden value is detected).
    - Fraction Golden values (non-terminating, stored as ``p/q`` —
      FL-E ``friction_bps = 440000/10003``): no Decimal can equal a
      non-terminating quotient, so section 5.3's Fraction-conversion
      clause applies — the main Decimal must be the correctly rounded
      Decimal of the exact fraction at its own precision *and* within
      1e-12 of it. A 1e-13 corruption still changes the correctly
      rounded value and is detected.

    Returns mismatch descriptions; empty means the main implementation
    reproduces the Golden file exactly under section 5.3.
    """
    values = main_expected_values(case)
    errors: list[str] = []
    for key, text in expected.items():
        if key not in values:
            errors.append(f"{key}: no main-implementation value mapped for Golden key")
            continue
        main_value = values[key]
        if isinstance(main_value, str):
            if main_value != text:
                errors.append(f"{key}: main={main_value!r} expected={text!r} (verbatim match required)")
            continue
        expected_frac = Fraction(text)  # accepts decimal strings and p/q
        main_frac = Fraction(main_value)  # Decimal -> Fraction is exact
        if _is_terminating(expected_frac):
            if main_frac != expected_frac:
                errors.append(
                    f"{key}: main={main_value} expected={text} "
                    f"diff={fraction_oracle.fmt_fraction(main_frac - expected_frac)} "
                    "(exact match required)"
                )
        else:
            with localcontext() as ctx:
                ctx.prec = max(len(main_value.as_tuple().digits), 1)
                rounded = ctx.divide(
                    Decimal(expected_frac.numerator), Decimal(expected_frac.denominator)
                )
            if rounded != main_value or abs(main_frac - expected_frac) > TOLERANCE:
                errors.append(
                    f"{key}: main={main_value} expected={text} "
                    f"diff={fraction_oracle.fmt_fraction(main_frac - expected_frac)} "
                    "(correctly rounded Decimal of the exact fraction, within 1e-12, required)"
                )
    return errors


def canonical_oracle_json(case: dict) -> str:
    """Stable canonical form of an oracle result (fractions as p/q)."""
    oracle = fraction_oracle.calculate(case)

    def convert(value):
        if isinstance(value, Fraction):
            return f"{value.numerator}/{value.denominator}"
        if isinstance(value, dict):
            return {k: convert(v) for k, v in value.items()}
        return value

    return json.dumps(convert(oracle), sort_keys=True, separators=(",", ":"))


def canonical_hash(case: dict) -> str:
    return hashlib.sha256(canonical_oracle_json(case).encode("utf-8")).hexdigest()


def fraction_to_decimal_string(value: Fraction) -> str:
    """High-precision decimal rendering for report output only."""
    if value == 0:
        return "0"
    from decimal import Decimal, getcontext

    ctx = getcontext().copy()
    ctx.prec = 40
    rendered = ctx.divide(Decimal(value.numerator), Decimal(value.denominator))
    return format(rendered.normalize(ctx), "f") if rendered == rendered.to_integral_value() else str(rendered)
