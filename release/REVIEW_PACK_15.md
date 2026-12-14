# REVIEW_PACK_15.md — P050 FrictionLedger T011 review pack 15/22

## FILE: tests/oracle/fraction_oracle.py LINES 1-373 FILE_SHA256 93839499aaa55f2576ab2b91d135d4e24f2be2f791f11f4a50c763d7a7b2c0fb FILE_BYTES 16372

```text
"""Independent Fraction reference oracle for FrictionLedger (P050-T007).

INDEPENDENCE STATEMENT
----------------------
This module was written solely from the frozen written contract:
PROJECT_BOOK.md section 6 (formulas), section 8 (worked samples) and the
T002-frozen input/output field contracts (models.py field names and the
JSON input shape). It does NOT import, call, or read any computation
function from ``src/frictionledger/core/``; every expected value below is
re-derived from the section-6 formulas with exact rational arithmetic
(``fractions.Fraction``). The only frictionledger-adjacent knowledge used
is the *shape* of the input dict (decimal strings) and the *names* of
the ledger fields, which are the frozen T002 contract.

Formulas implemented (PROJECT_BOOK section 6):

- section 6.1: ``d=+1`` LONG / ``d=-1`` SHORT; per-fill spread
  ``h = s/2`` for QUOTE_WIDTH, ``h = s`` for PER_FILL_ADVERSE.
- section 6.2: adverse rate ``a = (h + l) / 10000``; entry sign
  ``u_e = d``, exit sign ``u_x = -d`` (u=+1 BUY, u=-1 SELL);
  ``raw_fill = mid * (1 + u * a)``; tick rounding BUY up / SELL down.
- section 6.3: ``spread_cost = q*M*mid*h/10000``,
  ``slippage_cost = q*M*mid*l/10000``,
  ``rounding_cost = q*M*u*(fill - raw_fill)`` (>= 0 by construction).
- section 6.4: ``raw_fee = fixed + per_unit*q + notional_rate*(q*M*fill)``;
  ``fee = HALF_UP(max(minimum, raw_fee), currency_decimals)`` per leg.
- section 6.5: ``gross = d*q*M*(exit_mid - entry_mid)``;
  ``total_friction`` = sum of the 8 cost components;
  ``net = gross - total_friction``;
  ``friction_bps = total_friction / (entry_mid*q*M) * 10000``.
- section 6.6: anchor price = entry mid (ENTRY_MID) or entry fill
  (ENTRY_FILL); ``stop_trigger_mid = anchor * (1 - d*loss_pct)``; the
  exit-at-stop leg is recomputed at ``mid = stop_trigger_mid`` with the
  exit leg's spread/slippage/tick/commission; net P&L at stop charges
  the full entry costs plus the exit-at-stop costs.

All arithmetic is exact ``Fraction`` arithmetic parsed directly from the
decimal input strings, so no binary float and no decimal-context
rounding ever enters a reference value.
"""

from __future__ import annotations

from fractions import Fraction

BPS_DENOMINATOR = Fraction(10000)

# Mutation identifiers (IMPLEMENTATION_PLAN section 9.3). A mutation
# perturbs the *oracle* into a deliberately wrong semantics so the test
# suite can prove that the golden/parity checks would catch a main
# implementation carrying the same defect. ``None`` = correct oracle.
MUTATIONS = (
    "M1_quote_width_no_half",      # QUOTE_WIDTH: drop the /2
    "M2_per_fill_halved",          # PER_FILL_ADVERSE: wrongly apply /2
    "M3_entry_only_spread",        # spread charged on entry leg only
    "M4_exit_only_commission",     # commission charged on exit leg only
    "M5_short_sign_inverted",      # SHORT entry/exit order sides flipped
    "M6_entry_fill_uses_mid",      # ENTRY_FILL anchor wrongly uses entry mid
    "M7_favourable_slippage",      # slippage moves the fill in the user's favour
    "M8_tick_rounding_reversed",   # BUY rounds down / SELL rounds up
)


class OracleInvalidInput(ValueError):
    """Raised when an input violates a section-6 range rule.

    Carries the dotted field path so the FL-H rejection case can be
    checked field-for-field against the main validation contract.
    """

    def __init__(self, field: str, reason: str) -> None:
        self.field = field
        self.reason = reason
        super().__init__(f"INVALID_INPUT: {field}: {reason}")


def _frac(value: object, field: str) -> Fraction:
    """Parse an authoritative numeric input exactly from its string form.

    Section 7.2 makes decimal strings the only authoritative numeric
    form, so JSON numbers (float or int) are rejected here just as
    the published schemas type every Decimal field as ``string``.
    """
    if isinstance(value, bool) or isinstance(value, (int, float)):
        raise OracleInvalidInput(field, "JSON number is not an authoritative numeric value")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, str):
        try:
            return Fraction(value.strip())
        except (ValueError, ZeroDivisionError):
            raise OracleInvalidInput(field, f"not a decimal string: {value!r}") from None
    raise OracleInvalidInput(field, f"expected a decimal string, got {type(value).__name__}")


def _ceil_frac(x: Fraction) -> int:
    return -((-x.numerator) // x.denominator)


def _floor_frac(x: Fraction) -> int:
    return x.numerator // x.denominator


def round_half_up(value: Fraction, decimals: int) -> Fraction:
    """ROUND_HALF_UP (half away from zero) to ``decimals`` places, exactly.

    Fees are non-negative in this domain (section 6.4), but the general
    away-from-zero rule is implemented so the helper is unambiguous.
    """
    scale = Fraction(10) ** decimals
    scaled = value * scale
    if scaled >= 0:
        rounded = _floor_frac(scaled + Fraction(1, 2))
    else:
        rounded = _ceil_frac(scaled - Fraction(1, 2))
    return Fraction(rounded) / scale


def _spread_per_fill_bps(spread_bps: Fraction, convention: str, mutation: str | None) -> Fraction:
    if convention == "QUOTE_WIDTH":
        # section 6.1: input is the full quote width; each fill pays half.
        if mutation == "M1_quote_width_no_half":
            return spread_bps
        return spread_bps / 2
    if convention == "PER_FILL_ADVERSE":
        # section 6.1: input is already the adverse cost per fill.
        if mutation == "M2_per_fill_halved":
            return spread_bps / 2
        return spread_bps
    raise OracleInvalidInput("spread_convention", f"unknown convention {convention!r}")


def _tick_round(raw_fill: Fraction, tick: Fraction, u: int, mutation: str | None) -> Fraction:
    if tick == 0:
        return raw_fill
    units = raw_fill / tick
    if mutation == "M8_tick_rounding_reversed":
        # BUY down / SELL up (the defect under test).
        return (_floor_frac(units) if u == 1 else _ceil_frac(units)) * tick
    # section 6.2: BUY (u=+1) up to the tick, SELL (u=-1) down.
    return (_ceil_frac(units) if u == 1 else _floor_frac(units)) * tick


def _leg(
    *,
    mid: Fraction,
    spread_bps: Fraction,
    slippage_bps: Fraction,
    u: int,
    q: Fraction,
    mult: Fraction,
    tick: Fraction,
    convention: str,
    is_entry: bool,
    mutation: str | None,
    field: str = "leg",
) -> dict:
    """One execution leg, sections 6.2-6.3. Commission is added by caller."""
    h = _spread_per_fill_bps(spread_bps, convention, mutation)
    if mutation == "M3_entry_only_spread" and not is_entry:
        h = Fraction(0)
    if mutation == "M7_favourable_slippage":
        adverse = (h - slippage_bps) / BPS_DENOMINATOR
        slippage_cost = -(q * mult * mid * slippage_bps / BPS_DENOMINATOR)
    else:
        adverse = (h + slippage_bps) / BPS_DENOMINATOR
        slippage_cost = q * mult * mid * slippage_bps / BPS_DENOMINATOR
    # Section 6.2 positivity, judged on the formed price itself:
    # raw_fill = mid * (1 + u * a) must be positive, and so must the
    # tick-rounded fill. A BUY (u=+1) with a >= 1 forms mid*(1+a) > 0
    # and is valid; only a non-positive formed price rejects.
    raw_fill = mid * (1 + u * adverse)
    if raw_fill <= 0:
        raise OracleInvalidInput(field, "spread+slippage would drive the fill price non-positive (section 6.2)")
    fill = _tick_round(raw_fill, tick, u, mutation)
    if fill <= 0:
        raise OracleInvalidInput(field, "tick rounding would drive the fill price non-positive (section 6.2)")
    return {
        "order_side": "BUY" if u == 1 else "SELL",
        "mid_price": mid,
        "spread_per_fill_bps": h,
        "spread_cost": q * mult * mid * h / BPS_DENOMINATOR,
        "slippage_cost": slippage_cost,
        "rounding_cost": q * mult * u * (fill - raw_fill),
        "raw_fill_price": raw_fill,
        "fill_price": fill,
    }


def _commission(schedule: dict, field: str, q: Fraction, mult: Fraction,
                fill: Fraction, decimals: int) -> Fraction:
    fixed = _frac(schedule["fixed_per_order"], f"{field}.fixed_per_order")
    per_unit = _frac(schedule["per_unit"], f"{field}.per_unit")
    rate = _frac(schedule["notional_rate"], f"{field}.notional_rate")
    minimum = _frac(schedule["minimum"], f"{field}.minimum")
    for name, amount in (("fixed_per_order", fixed), ("per_unit", per_unit),
                         ("notional_rate", rate), ("minimum", minimum)):
        if amount < 0:
            raise OracleInvalidInput(f"{field}.{name}", "commission fields must be >= 0 (section 6.4)")
    raw_fee = fixed + per_unit * q + rate * (q * mult * fill)
    return round_half_up(max(minimum, raw_fee), decimals)


def _parse_leg(data: dict, field: str) -> tuple[Fraction, Fraction, Fraction]:
    mid = _frac(data["mid_price"], f"{field}.mid_price")
    spread = _frac(data["spread_bps"], f"{field}.spread_bps")
    slippage = _frac(data["slippage_bps"], f"{field}.slippage_bps")
    if mid <= 0:
        raise OracleInvalidInput(f"{field}.mid_price", "mid price must be > 0 (section 6.1)")
    if spread < 0:
        raise OracleInvalidInput(f"{field}.spread_bps", "spread_bps must be >= 0 (section 6.1)")
    if slippage < 0:
        raise OracleInvalidInput(f"{field}.slippage_bps", "slippage_bps must be >= 0 (section 6.1)")
    return mid, spread, slippage


def calculate(data: dict, mutation: str | None = None) -> dict:
    """Compute the full reference ledger for one trade input dict.

    ``data`` is the decoded ``frictionledger.trade/v1`` JSON object
    (decimal strings). Returns a dict whose numeric values are exact
    ``Fraction`` instances, field-named after the frozen TradeLedger /
    LegLedger / StopLedger contract. Raises :class:`OracleInvalidInput`
    for section-6 range violations.
    """
    if mutation is not None and mutation not in MUTATIONS:
        raise ValueError(f"unknown mutation {mutation!r}")

    side = data["side"]
    if side not in ("LONG", "SHORT"):
        raise OracleInvalidInput("side", f"side must be LONG or SHORT, got {side!r}")
    d = 1 if side == "LONG" else -1
    convention = data["spread_convention"]

    q = _frac(data["quantity"], "quantity")
    if q <= 0:
        raise OracleInvalidInput("quantity", "quantity q must be > 0 (section 6.1)")
    mult = _frac(data["multiplier"], "multiplier")
    if mult <= 0:
        raise OracleInvalidInput("multiplier", "multiplier M must be > 0 (section 6.1)")
    tick = _frac(data.get("tick_size", "0"), "tick_size")
    if tick < 0:
        raise OracleInvalidInput("tick_size", "tick_size must be >= 0 (section 6.2)")
    decimals = data.get("currency_decimals", 2)
    if isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= 8:
        raise OracleInvalidInput("currency_decimals", "currency_decimals must be an integer in 0..8 (section 6.4)")

    entry_mid, entry_spread, entry_slip = _parse_leg(data["entry"], "entry")
    exit_mid, exit_spread, exit_slip = _parse_leg(data["exit"], "exit")

    # Section 6.2 positivity is enforced inside _leg on the formed
    # price (raw fill and tick-rounded fill), per leg order side.

    u_entry, u_exit = d, -d
    if mutation == "M5_short_sign_inverted" and side == "SHORT":
        u_entry, u_exit = -d, d

    entry = _leg(mid=entry_mid, spread_bps=entry_spread, slippage_bps=entry_slip,
                 u=u_entry, q=q, mult=mult, tick=tick, convention=convention,
                 is_entry=True, mutation=mutation, field="entry")
    exit_leg = _leg(mid=exit_mid, spread_bps=exit_spread, slippage_bps=exit_slip,
                    u=u_exit, q=q, mult=mult, tick=tick, convention=convention,
                    is_entry=False, mutation=mutation, field="exit")

    entry["commission"] = _commission(data["commission_entry"], "commission_entry",
                                      q, mult, entry["fill_price"], decimals)
    if mutation == "M4_exit_only_commission":
        entry["commission"] = Fraction(0)
    exit_leg["commission"] = _commission(data["commission_exit"], "commission_exit",
                                         q, mult, exit_leg["fill_price"], decimals)

    gross = d * q * mult * (exit_mid - entry_mid)
    total_friction = (
        entry["spread_cost"] + exit_leg["spread_cost"]
        + entry["slippage_cost"] + exit_leg["slippage_cost"]
        + entry["rounding_cost"] + exit_leg["rounding_cost"]
        + entry["commission"] + exit_leg["commission"]
    )
    net = gross - total_friction
    friction_bps = total_friction / (entry_mid * q * mult) * BPS_DENOMINATOR

    result = {
        "trade_id": data["trade_id"],
        "side": side,
        "spread_convention": convention,
        "entry": entry,
        "exit": exit_leg,
        "gross_pnl": gross,
        "total_friction": total_friction,
        "net_pnl": net,
        "friction_bps": friction_bps,
        "stop": None,
    }

    stop_data = data.get("stop")
    if stop_data is not None:
        result["stop"] = _stop(
            stop_data=stop_data, d=d, q=q, mult=mult, tick=tick,
            convention=convention, decimals=decimals,
            entry_mid=entry_mid, entry=entry,
            exit_spread=exit_spread, exit_slip=exit_slip, u_exit=u_exit,
            commission_exit=data["commission_exit"], mutation=mutation,
        )
    return result


def _stop(*, stop_data: dict, d: int, q: Fraction, mult: Fraction, tick: Fraction,
          convention: str, decimals: int, entry_mid: Fraction, entry: dict,
          exit_spread: Fraction, exit_slip: Fraction, u_exit: int,
          commission_exit: dict, mutation: str | None) -> dict:
    """Section 6.6: trigger (mid terms) and exit-at-stop fill stay separate."""
    loss_pct = _frac(stop_data["loss_pct"], "stop.loss_pct")
    if loss_pct < 0 or loss_pct > Fraction(1, 2):
        raise OracleInvalidInput("stop.loss_pct", "stop_loss_pct must be in [0, 0.5] (section 6.6)")
    anchor = stop_data["anchor"]
    if anchor == "ENTRY_MID":
        anchor_price = entry_mid
    elif anchor == "ENTRY_FILL":
        anchor_price = entry_mid if mutation == "M6_entry_fill_uses_mid" else entry["fill_price"]
    else:
        raise OracleInvalidInput("stop.anchor", f"unknown anchor {anchor!r}")

    trigger_mid = anchor_price * (1 - d * loss_pct)

    exit_at_stop = _leg(mid=trigger_mid, spread_bps=exit_spread, slippage_bps=exit_slip,
                        u=u_exit, q=q, mult=mult, tick=tick, convention=convention,
                        is_entry=False, mutation=mutation, field="exit")
    exit_fee = _commission(commission_exit, "commission_exit", q, mult,
                           exit_at_stop["fill_price"], decimals)

    gross_at_stop = d * q * mult * (trigger_mid - entry_mid)
    friction_at_stop = (
        entry["spread_cost"] + entry["slippage_cost"] + entry["rounding_cost"] + entry["commission"]
        + exit_at_stop["spread_cost"] + exit_at_stop["slippage_cost"]
        + exit_at_stop["rounding_cost"] + exit_fee
    )
    return {
        "anchor": anchor,
        "anchor_price": anchor_price,
        "stop_trigger_mid": trigger_mid,
        "exit_fill_price": exit_at_stop["fill_price"],
        "exit_spread_cost": exit_at_stop["spread_cost"],
        "exit_slippage_cost": exit_at_stop["slippage_cost"],
        "exit_rounding_cost": exit_at_stop["rounding_cost"],
        "exit_commission": exit_fee,
        "net_pnl_at_stop": gross_at_stop - friction_at_stop,
    }


def fmt_fraction(value: Fraction) -> str:
    """Exact string form: finite decimal when terminating, else ``p/q``."""
    if value.denominator == 1:
        return str(value.numerator)
    den = value.denominator
    twos = fives = 0
    while den % 2 == 0:
        den //= 2
        twos += 1
    while den % 5 == 0:
        den //= 5
        fives += 1
    if den != 1:
        return f"{value.numerator}/{value.denominator}"
    places = max(twos, fives)
    scaled = value * (10 ** places)
    digits = str(abs(scaled.numerator)).rjust(places + 1, "0")
    text = f"{digits[:-places]}.{digits[-places:]}".rstrip("0").rstrip(".")
    return ("-" if value < 0 else "") + text


def parse_expected(text: str) -> Fraction:
    """Inverse of :func:`fmt_fraction` (also accepts plain decimals)."""
    return Fraction(text.strip())
```

## FILE: tests/oracle/parity_lib.py LINES 1-248 FILE_SHA256 266739f6cb2ec3fd2551dcb5b4acdebe7802a8355b1fa424befe6d702156a35c FILE_BYTES 10992

```text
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
```
