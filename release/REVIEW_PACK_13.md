# REVIEW_PACK_13.md — P050 FrictionLedger T011 review pack 13/22

## FILE: src/frictionledger/validation.py LINES 1-520 FILE_SHA256 2e635476fedc60a151a3bd851808ab8c97aada1b5126dab66424707b07ed08e2 FILE_BYTES 23536

```text
"""Input validation for FrictionLedger (P050-T002).

Anchored to PROJECT_BOOK §6.1/§6.2/§6.4/§6.6/§7.2:
- Decimal inputs arrive as decimal strings; a JSON number (float or int)
  is never accepted as an authoritative numeric value (§7.2), matching
  the published schemas in ``examples/schema/``.
- Numeric bounds (FIX-T011-2 / F12): every Decimal value carries at most
  50 significant digits, an adjusted exponent within ±100 and a decimal
  exponent of at least -150, so serialization and tick integer-ratio
  arithmetic can never amplify a short input into an unbounded output.
- Ranges: q>0, M>0, mid>0, spread_bps>=0, slippage_bps>=0, tick_size>=0,
  currency_decimals in 0..8, stop loss_pct in [0, 0.5], commission fields >=0.
- Final fill must stay positive (§6.2): the exact §6.2 price formation
  is evaluated per leg (and for the selected stop's exit-at-stop leg) —
  the raw fill and the tick-rounded fill must both be > 0. A BUY leg
  with adverse rate >= 1 stays valid because ``mid * (1 + a)`` is
  positive (FIX-T011-5 / F07); only a non-positive formed price rejects.
- Schema must be frictionledger.trade/v1 (batch: frictionledger.batch/v1,
  at most 10,000 trades; the 2 MiB file cap is enforced in io, T006).
- trade_id is preserved verbatim (§7.2).

Every failure raises InvalidInputError carrying the dotted field path and a
reason; its message is prefixed INVALID_INPUT.
"""

from __future__ import annotations

import re
import weakref
from decimal import Decimal, InvalidOperation

from .models import (
    MAX_BATCH_TRADES,
    MAX_SERIALIZED_DECIMAL_LENGTH,
    SCHEMA_BATCH,
    SCHEMA_TRADE,
    CommissionSchedule,
    LegInput,
    Side,
    SpreadConvention,
    StopAnchor,
    StopRule,
    TradeInput,
)

# Decimal-string grammar (§7.2), identical to the published schema
# patterns in examples/schema/*.json (FIX-T011-9 / F09): no surrounding
# whitespace, and the exponent is ``0`` or a 1-3 digit number without a
# leading zero (so "1e0001" and "1e01" are rejected by both). \A/\Z
# anchor the whole string, including against a trailing newline.
_DECIMAL_RE = re.compile(r"\A-?[0-9]+(\.[0-9]+)?([eE][+-]?(?:0|[1-9][0-9]{0,2}))?\Z")

# Numeric bounds (FIX-T011-2 / F12). With at most 50 significant digits
# and |adjusted exponent| <= 100, every §6 intermediate and every
# serialized output stays within a few thousand characters, and the
# tick integer ratio stays within a few hundred digits. The exponent
# floor additionally bounds the fractional expansion of values written
# with many trailing zeros (e.g. "1.000...0").
MAX_SIGNIFICANT_DIGITS = 50
MAX_ADJUSTED_EXPONENT = 100
MIN_DECIMAL_EXPONENT = -150


def check_decimal_bounds(value: Decimal, field: str) -> Decimal:
    """Enforce the §7.2 numeric bounds on one Decimal value (F12).

    Significant digits are the coefficient digits with trailing zeros
    removed (zero counts as one digit); the adjusted exponent is
    ``exponent + len(digits) - 1`` from the value's tuple form, which
    also bounds zero values such as ``0E-999999999`` whose plain
    expansion would otherwise be enormous.
    """
    if not value.is_finite():
        raise InvalidInputError(field, "value must be finite")
    _sign, digits, exponent = value.as_tuple()
    significant = len(digits)
    while significant > 1 and digits[significant - 1] == 0:
        significant -= 1
    if significant > MAX_SIGNIFICANT_DIGITS:
        raise InvalidInputError(
            field,
            f"decimal value exceeds {MAX_SIGNIFICANT_DIGITS} significant digits (§7.2 numeric bounds)",
        )
    adjusted = exponent + len(digits) - 1
    if abs(adjusted) > MAX_ADJUSTED_EXPONENT:
        raise InvalidInputError(
            field,
            f"decimal adjusted exponent {adjusted} exceeds ±{MAX_ADJUSTED_EXPONENT} (§7.2 numeric bounds)",
        )
    if exponent < MIN_DECIMAL_EXPONENT:
        raise InvalidInputError(
            field,
            f"decimal exponent {exponent} is below {MIN_DECIMAL_EXPONENT} (§7.2 numeric bounds)",
        )
    return value


def check_output_decimal_bounds(value: Decimal, field: str) -> Decimal:
    """Bound a Decimal read back from a report (§7.2 outputs).

    Output values are not inputs: a division result such as
    ``friction_bps`` legitimately carries more than 50 significant
    digits at operand-sized precision. What must stay bounded is the
    serialized size, so the check is the expanded plain-format
    length (the same cap the serializers enforce, F12) rather than
    the input digit/exponent limits.
    """
    if not value.is_finite():
        raise InvalidInputError(field, "value must be finite")
    _sign, digits, exponent = value.as_tuple()
    expanded = max(len(digits) + max(exponent, 0), -exponent + 2) + 1
    if expanded > MAX_SERIALIZED_DECIMAL_LENGTH:
        raise InvalidInputError(
            field,
            f"decimal expanded length {expanded} exceeds {MAX_SERIALIZED_DECIMAL_LENGTH} (§7.2 numeric bounds)",
        )
    return value


class InvalidInputError(ValueError):
    """INVALID_INPUT failure with a field path (e.g. ``entry.spread_bps``)."""

    def __init__(self, field: str, reason: str) -> None:
        self.field = field
        self.reason = reason
        super().__init__(f"INVALID_INPUT: {field}: {reason}")


def _parse_decimal(value: object, field: str, *, output: bool) -> Decimal:
    if isinstance(value, bool) or isinstance(value, (int, float)):
        raise InvalidInputError(field, "JSON number is not an authoritative numeric value; use a decimal string")
    bounds = check_output_decimal_bounds if output else check_decimal_bounds
    if isinstance(value, Decimal):
        return bounds(value, field)
    if isinstance(value, str):
        # No stripping (FIX-T011-9): the schema pattern rejects
        # surrounding whitespace, so the parser does too. The grammar
        # bounds the exponent literal to at most 3 digits, so Decimal
        # construction can never be handed an absurd exponent (F12);
        # the numeric bounds below reject out-of-range values.
        if not _DECIMAL_RE.match(value):
            raise InvalidInputError(field, f"not a decimal string: {value!r}")
        try:
            parsed = Decimal(value)
        except InvalidOperation:
            raise InvalidInputError(field, f"not a decimal string: {value!r}") from None
        return bounds(parsed, field)
    raise InvalidInputError(field, f"expected a decimal string, got {type(value).__name__}")


def parse_decimal(value: object, field: str) -> Decimal:
    """Parse an authoritative input Decimal from a decimal string (§7.2).

    JSON numbers — floats and ints alike — and bools are rejected: the
    published schemas type every Decimal field as ``string``, so the
    parser accepts exactly what the schema accepts (FIX-T011-5 / F09).
    Programmatically supplied ``Decimal`` values are accepted after the
    same numeric-bounds check that string values undergo (F12).
    """
    return _parse_decimal(value, field, output=False)


def parse_output_decimal(value: object, field: str) -> Decimal:
    """Parse a Decimal read back from a report document (§7.2 outputs).

    Same string-only rule as :func:`parse_decimal`, but bounded by
    serialized length instead of the input digit/exponent limits, so
    legitimate high-precision outputs (e.g. ``friction_bps``) round-trip.
    """
    return _parse_decimal(value, field, output=True)


def _require_mapping(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise InvalidInputError(field, f"expected an object, got {type(value).__name__}")
    return value


def _check_keys(obj: dict, allowed: set[str], required: set[str], field: str) -> None:
    for key in obj:
        if key not in allowed:
            raise InvalidInputError(f"{field}.{key}" if field else key, "unknown field")
    for key in sorted(required):
        if key not in obj:
            raise InvalidInputError(f"{field}.{key}" if field else key, "missing required field")


def _parse_enum(enum_cls, value: object, field: str):
    if not isinstance(value, str):
        raise InvalidInputError(field, f"expected a string enum value, got {type(value).__name__}")
    try:
        return enum_cls(value)
    except ValueError:
        allowed = " | ".join(member.value for member in enum_cls)
        raise InvalidInputError(field, f"must be one of {allowed}, got {value!r}") from None


def _parse_leg(value: object, field: str) -> LegInput:
    obj = _require_mapping(value, field)
    _check_keys(obj, {"mid_price", "spread_bps", "slippage_bps"}, {"mid_price", "spread_bps", "slippage_bps"}, field)
    mid = parse_decimal(obj["mid_price"], f"{field}.mid_price")
    spread = parse_decimal(obj["spread_bps"], f"{field}.spread_bps")
    slippage = parse_decimal(obj["slippage_bps"], f"{field}.slippage_bps")
    if mid <= 0:
        raise InvalidInputError(f"{field}.mid_price", "mid price must be > 0 (§6.1)")
    if spread < 0:
        raise InvalidInputError(f"{field}.spread_bps", "spread_bps must be >= 0 (§6.1)")
    if slippage < 0:
        raise InvalidInputError(f"{field}.slippage_bps", "slippage_bps must be >= 0 (§6.1)")
    return LegInput(mid_price=mid, spread_bps=spread, slippage_bps=slippage)


def _parse_commission(value: object, field: str) -> CommissionSchedule:
    obj = _require_mapping(value, field)
    keys = {"fixed_per_order", "per_unit", "notional_rate", "minimum"}
    _check_keys(obj, keys, keys, field)
    parsed = {}
    for key in sorted(keys):
        amount = parse_decimal(obj[key], f"{field}.{key}")
        if amount < 0:
            raise InvalidInputError(f"{field}.{key}", "commission fields must be >= 0; negative fees/rebates are not supported (§6.4)")
        parsed[key] = amount
    return CommissionSchedule(**parsed)


def _parse_stop(value: object, field: str) -> StopRule:
    obj = _require_mapping(value, field)
    _check_keys(obj, {"loss_pct", "anchor"}, {"loss_pct", "anchor"}, field)
    loss_pct = parse_decimal(obj["loss_pct"], f"{field}.loss_pct")
    if loss_pct < 0 or loss_pct > Decimal("0.5"):
        raise InvalidInputError(f"{field}.loss_pct", "stop_loss_pct must be in [0, 0.5] (§6.6)")
    anchor = _parse_enum(StopAnchor, obj["anchor"], f"{field}.anchor")
    return StopRule(loss_pct=loss_pct, anchor=anchor)


_TRADE_KEYS = {
    "schema", "trade_id", "currency", "side", "quantity", "multiplier",
    "spread_convention", "entry", "exit", "commission_entry",
    "commission_exit", "tick_size", "currency_decimals", "stop",
}
_TRADE_REQUIRED = _TRADE_KEYS - {"stop", "tick_size", "currency_decimals"}


def parse_trade(data: object, field: str = "") -> TradeInput:
    """Validate a decoded JSON trade object and build a TradeInput."""
    obj = _require_mapping(data, field or "trade")
    _check_keys(obj, _TRADE_KEYS, _TRADE_REQUIRED, field)
    prefix = f"{field}." if field else ""

    if obj["schema"] != SCHEMA_TRADE:
        raise InvalidInputError(f"{prefix}schema", f"schema must be {SCHEMA_TRADE!r}, got {obj['schema']!r}")

    trade_id = obj["trade_id"]
    if not isinstance(trade_id, str) or not trade_id.strip():
        raise InvalidInputError(f"{prefix}trade_id", "trade_id must be a non-empty string and is preserved verbatim (§7.2)")
    currency = obj["currency"]
    if not isinstance(currency, str) or not currency.strip():
        raise InvalidInputError(f"{prefix}currency", "currency must be a non-empty string")

    side = _parse_enum(Side, obj["side"], f"{prefix}side")
    convention = _parse_enum(SpreadConvention, obj["spread_convention"], f"{prefix}spread_convention")

    quantity = parse_decimal(obj["quantity"], f"{prefix}quantity")
    if quantity <= 0:
        raise InvalidInputError(f"{prefix}quantity", "quantity q must be > 0 (§6.1)")
    multiplier = parse_decimal(obj["multiplier"], f"{prefix}multiplier")
    if multiplier <= 0:
        raise InvalidInputError(f"{prefix}multiplier", "multiplier M must be > 0 (§6.1)")

    tick_size = parse_decimal(obj.get("tick_size", "0"), f"{prefix}tick_size")
    if tick_size < 0:
        raise InvalidInputError(f"{prefix}tick_size", "tick_size must be >= 0 (§6.2)")

    decimals_raw = obj.get("currency_decimals", 2)
    if isinstance(decimals_raw, bool) or not isinstance(decimals_raw, int):
        raise InvalidInputError(f"{prefix}currency_decimals", "currency_decimals must be an integer in 0..8 (§6.4)")
    if not 0 <= decimals_raw <= 8:
        raise InvalidInputError(f"{prefix}currency_decimals", "currency_decimals must be in 0..8 (§6.4)")

    entry = _parse_leg(obj["entry"], f"{prefix}entry")
    exit_leg = _parse_leg(obj["exit"], f"{prefix}exit")
    commission_entry = _parse_commission(obj["commission_entry"], f"{prefix}commission_entry")
    commission_exit = _parse_commission(obj["commission_exit"], f"{prefix}commission_exit")
    # The published schema types "stop" as object when present, so an
    # explicit null is rejected like any other non-object (F09); only a
    # missing key means "no stop".
    stop = _parse_stop(obj["stop"], f"{prefix}stop") if "stop" in obj else None

    trade = TradeInput(
        trade_id=trade_id,
        currency=currency,
        side=side,
        quantity=quantity,
        multiplier=multiplier,
        tick_size=tick_size,
        currency_decimals=decimals_raw,
        spread_convention=convention,
        entry=entry,
        exit=exit_leg,
        commission_entry=commission_entry,
        commission_exit=commission_exit,
        stop=stop,
    )
    validate_trade(trade, field)
    return trade


# Exact decimal arithmetic on (coefficient, exponent) integer pairs:
# value = coeff * 10^exp. Every §6.2 quantity (mid, adverse rate, raw
# fill, tick multiple, stop trigger) is a finite decimal — the only
# divisions are by 2 and by 10000 — so integer-pair arithmetic is
# exact and equivalent to the previous Fraction evaluation, without
# Fraction's gcd normalization on every validation (FIX-T011-8). The
# equivalence is covered by a randomized regression test against a
# Fraction reference.
_Pair = tuple[int, int]


def _dec_pair(value: Decimal) -> _Pair:
    sign, digits, exponent = value.as_tuple()
    coeff = 0
    for digit in digits:
        coeff = coeff * 10 + digit
    return (-coeff if sign else coeff, exponent)


def _pair_add(a: _Pair, b: _Pair) -> _Pair:
    exp = min(a[1], b[1])
    return (a[0] * 10 ** (a[1] - exp) + b[0] * 10 ** (b[1] - exp), exp)


def _pair_mul(a: _Pair, b: _Pair) -> _Pair:
    return (a[0] * b[0], a[1] + b[1])


def _check_final_fill_positive(
    *,
    mid: _Pair,
    spread_bps: Decimal,
    slippage_bps: Decimal,
    convention: SpreadConvention,
    u: int,
    tick_size: Decimal,
    field: str,
) -> _Pair:
    """Evaluate the §6.2 price formation exactly and require fill > 0.

    ``raw_fill = mid * (1 + u * a)`` with ``a = (h + l) / 10000``; tick
    rounding moves a BUY up and a SELL down to a tick multiple. The
    rejection test is the formed price itself, not the adverse rate:
    a BUY with ``a >= 1`` forms ``mid * (1 + a) > 0`` and is valid
    (F07), while a SELL whose raw fill is positive but below one tick
    floors to zero and is rejected here, at validation time (F05).
    Exact integer-pair arithmetic keeps the check free of any Decimal
    context rounding. Returns the final fill (the ENTRY_FILL stop
    anchor needs it).
    """
    spread = _dec_pair(spread_bps)
    # h = spread / 2 exactly: coeff * 5 at exp - 1.
    h = (spread[0] * 5, spread[1] - 1) if convention is SpreadConvention.QUOTE_WIDTH else spread
    adverse_sum = _pair_add(h, _dec_pair(slippage_bps))
    adverse = (adverse_sum[0], adverse_sum[1] - 4)
    factor = _pair_add((1, 0), (u * adverse[0], adverse[1]))
    raw_fill = _pair_mul(mid, factor)
    if raw_fill[0] <= 0:
        raise InvalidInputError(
            field,
            "spread+slippage would drive the fill price non-positive (§6.2)",
        )
    fill = raw_fill
    if tick_size > 0:
        tick = _dec_pair(tick_size)
        # count = raw_fill / tick_size as an exact integer ratio.
        diff = raw_fill[1] - tick[1]
        if diff >= 0:
            numerator, denominator = raw_fill[0] * 10**diff, tick[0]
        else:
            numerator, denominator = raw_fill[0], tick[0] * 10 ** (-diff)
        if u == 1:  # BUY: ceiling to the next tick multiple
            count = -((-numerator) // denominator)
        else:  # SELL: floor to the previous tick multiple
            count = numerator // denominator
        fill = (count * tick[0], tick[1])
        if fill[0] <= 0:
            raise InvalidInputError(
                field,
                "tick rounding would drive the fill price non-positive (§6.2)",
            )
    return fill


# Successful-validation cache (FIX-T011-8), keyed by object identity
# (id + weakref). Validation is a pure function of the trade's fields
# *and their Decimal representations* (the exponent-floor bound is
# representation sensitive: Decimal("15" + "0"*58 + "E-159") equals
# Decimal("1.5E-100") but only the latter passes), so a value-equality
# cache would be unsound; identity is exact — the same frozen object
# has the same fields and representations it was validated with, and
# any rebuilt trade (dataclasses.replace, a fresh parse) is a new
# object that misses the cache and is revalidated in full. The
# weakref callback drops the entry when the trade dies, so a recycled
# id can never produce a false hit (the identity check on the
# referent guards it regardless). Only successes are cached, so error
# field paths (which depend on ``field``) are always produced by the
# full check.
_VALIDATED_TRADE_IDS: dict[int, weakref.ref] = {}


def validate_trade(trade: TradeInput, field: str = "") -> None:
    """Range-check an already-constructed TradeInput (also used by parse_trade).

    Beyond field ranges and the §7.2 numeric bounds, this guarantees
    the §6.2 contract that input validation ensures a positive final
    fill price: both legs and, when a stop rule is present, the
    selected anchor's exit-at-stop leg are price-formed exactly and
    must stay positive after tick rounding (F05/F07). A trade that
    passes validation therefore cannot fail calculation on price
    formation.

    A trade object that has already passed (e.g. via ``parse_trade``)
    is not re-checked in full on the calculate path (FIX-T011-8): the
    successful-validation cache above keys on object identity, so
    the skip is sound for the frozen TradeInput contract.
    """
    trade_id = id(trade)
    ref = _VALIDATED_TRADE_IDS.get(trade_id)
    if ref is not None and ref() is trade:
        return
    _validate_trade_full(trade, field)
    try:
        _VALIDATED_TRADE_IDS[trade_id] = weakref.ref(
            trade, lambda _ref, tid=trade_id: _VALIDATED_TRADE_IDS.pop(tid, None)
        )
    except TypeError:
        pass


def _validate_trade_full(trade: TradeInput, field: str = "") -> None:
    prefix = f"{field}." if field else ""
    check_decimal_bounds(trade.quantity, f"{prefix}quantity")
    check_decimal_bounds(trade.multiplier, f"{prefix}multiplier")
    check_decimal_bounds(trade.tick_size, f"{prefix}tick_size")
    if trade.quantity <= 0:
        raise InvalidInputError(f"{prefix}quantity", "quantity q must be > 0 (§6.1)")
    if trade.multiplier <= 0:
        raise InvalidInputError(f"{prefix}multiplier", "multiplier M must be > 0 (§6.1)")
    if trade.tick_size < 0:
        raise InvalidInputError(f"{prefix}tick_size", "tick_size must be >= 0 (§6.2)")
    if not 0 <= trade.currency_decimals <= 8:
        raise InvalidInputError(f"{prefix}currency_decimals", "currency_decimals must be in 0..8 (§6.4)")
    fills: dict[str, _Pair] = {}
    for name, leg, u in (
        ("entry", trade.entry, trade.side.d),
        ("exit", trade.exit, -trade.side.d),
    ):
        check_decimal_bounds(leg.mid_price, f"{prefix}{name}.mid_price")
        check_decimal_bounds(leg.spread_bps, f"{prefix}{name}.spread_bps")
        check_decimal_bounds(leg.slippage_bps, f"{prefix}{name}.slippage_bps")
        if leg.mid_price <= 0:
            raise InvalidInputError(f"{prefix}{name}.mid_price", "mid price must be > 0 (§6.1)")
        if leg.spread_bps < 0:
            raise InvalidInputError(f"{prefix}{name}.spread_bps", "spread_bps must be >= 0 (§6.1)")
        if leg.slippage_bps < 0:
            raise InvalidInputError(f"{prefix}{name}.slippage_bps", "slippage_bps must be >= 0 (§6.1)")
        fills[name] = _check_final_fill_positive(
            mid=_dec_pair(leg.mid_price),
            spread_bps=leg.spread_bps,
            slippage_bps=leg.slippage_bps,
            convention=trade.spread_convention,
            u=u,
            tick_size=trade.tick_size,
            field=f"{prefix}{name}",
        )
    for name, schedule in (("commission_entry", trade.commission_entry), ("commission_exit", trade.commission_exit)):
        for attr in ("fixed_per_order", "per_unit", "notional_rate", "minimum"):
            check_decimal_bounds(getattr(schedule, attr), f"{prefix}{name}.{attr}")
            if getattr(schedule, attr) < 0:
                raise InvalidInputError(f"{prefix}{name}.{attr}", "commission fields must be >= 0 (§6.4)")
    if trade.stop is not None:
        check_decimal_bounds(trade.stop.loss_pct, f"{prefix}stop.loss_pct")
        if not (Decimal(0) <= trade.stop.loss_pct <= Decimal("0.5")):
            raise InvalidInputError(f"{prefix}stop.loss_pct", "stop_loss_pct must be in [0, 0.5] (§6.6)")
        # The selected stop's exit-at-stop fill is a final fill price
        # too (§6.2/§6.6): form it exactly so validation cannot pass a
        # trade whose stop calculation would fail on price formation.
        if trade.stop.anchor is StopAnchor.ENTRY_MID:
            anchor_price = _dec_pair(trade.entry.mid_price)
        else:
            anchor_price = fills["entry"]
        loss = _dec_pair(trade.stop.loss_pct)
        trigger_mid = _pair_mul(
            anchor_price, _pair_add((1, 0), (-trade.side.d * loss[0], loss[1]))
        )
        if trigger_mid[0] <= 0:
            raise InvalidInputError(f"{prefix}stop.loss_pct", "stop trigger price must be > 0 (§6.6)")
        _check_final_fill_positive(
            mid=trigger_mid,
            spread_bps=trade.exit.spread_bps,
            slippage_bps=trade.exit.slippage_bps,
            convention=trade.spread_convention,
            u=-trade.side.d,
            tick_size=trade.tick_size,
            field=f"{prefix}exit",
        )


def parse_batch(data: object) -> list[TradeInput]:
    """Validate a decoded frictionledger.batch/v1 object (<= 10,000 trades)."""
    obj = _require_mapping(data, "batch")
    _check_keys(obj, {"schema", "trades", "seed", "generator"}, {"schema", "trades"}, "")
    if obj["schema"] != SCHEMA_BATCH:
        raise InvalidInputError("schema", f"schema must be {SCHEMA_BATCH!r}, got {obj['schema']!r}")
    trades_raw = obj["trades"]
    if not isinstance(trades_raw, list):
        raise InvalidInputError("trades", "trades must be an array")
    if len(trades_raw) == 0:
        raise InvalidInputError("trades", "batch must contain at least one trade")
    if len(trades_raw) > MAX_BATCH_TRADES:
        raise InvalidInputError("trades", f"batch exceeds the {MAX_BATCH_TRADES}-trade limit (§7.2)")
    return [parse_trade(item, field=f"trades[{index}]") for index, item in enumerate(trades_raw)]
```

## FILE: tests/golden/FL-A.json LINES 1-62 FILE_SHA256 dbfd1b80a412831d090fe3bb7429ab644b98afa1c15c514e4f6274d8c300c788 FILE_BYTES 1712

```text
{
  "id": "FL-A",
  "description": "平盘 LONG + QUOTE_WIDTH (§9.1 FL-A)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-A",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.15",
    "exit_fill": "99.85",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.00",
    "exit_spread_cost": "1.00",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.50",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "2.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "0.00",
    "total_friction": "4.00",
    "net_pnl": "-4.00",
    "friction_bps": "40.00"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-B.json LINES 1-62 FILE_SHA256 c007effac8fc800539e164dd9a61e1a0af6597ba5093cc8538b9fc5fc1001630 FILE_BYTES 1714

```text
{
  "id": "FL-B",
  "description": "平盘 SHORT + QUOTE_WIDTH (§9.1 FL-B)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-B",
    "currency": "USD",
    "side": "SHORT",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2
  },
  "expected": {
    "entry_order_side": "SELL",
    "exit_order_side": "BUY",
    "entry_fill": "99.85",
    "exit_fill": "100.15",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.00",
    "exit_spread_cost": "1.00",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.50",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "2.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "0.00",
    "total_friction": "4.00",
    "net_pnl": "-4.00",
    "friction_bps": "40.00"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-C.json LINES 1-62 FILE_SHA256 7471b23ec65a5674d313545d0ad1129e325084ad30e2555cf90f5e97d8c5c585 FILE_BYTES 1734

```text
{
  "id": "FL-C",
  "description": "LONG + PER_FILL_ADVERSE,每边完整计入 (§9.1 FL-C)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-C",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "PER_FILL_ADVERSE",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.25",
    "exit_fill": "99.75",
    "entry_spread_per_fill_bps": "20.00",
    "exit_spread_per_fill_bps": "20.00",
    "spread_per_fill_bps": "20.00",
    "entry_spread_cost": "2.00",
    "exit_spread_cost": "2.00",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.50",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "4.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "0.00",
    "total_friction": "6.00",
    "net_pnl": "-6.00",
    "friction_bps": "60.00"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-D.json LINES 1-62 FILE_SHA256 618236ecf6961db7be3acd0335bc96c230450afcd7f9904ee025146aea904a45 FILE_BYTES 1747

```text
{
  "id": "FL-D",
  "description": "Entry/Exit 不同费率与最低佣金 (§9.1 FL-D)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-D",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "101",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "1",
      "per_unit": "0.01",
      "notional_rate": "0.0005",
      "minimum": "2.50"
    },
    "commission_exit": {
      "fixed_per_order": "0.50",
      "per_unit": "0.02",
      "notional_rate": "0.0003",
      "minimum": "1.75"
    },
    "tick_size": "0",
    "currency_decimals": 2
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.15",
    "exit_fill": "100.8485",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.00",
    "exit_spread_cost": "1.01",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.505",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "2.50",
    "exit_commission": "1.75",
    "round_trip_spread_cost": "2.01",
    "round_trip_slippage_cost": "1.005",
    "round_trip_commission": "4.25",
    "gross_pnl": "10.00",
    "total_friction": "7.265",
    "net_pnl": "2.735",
    "friction_bps": "72.65"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-E.json LINES 1-62 FILE_SHA256 db0920c8de78fbd7f3d9f36346e0de27b78c9a521783a67a8016f4c9b96fbf71 FILE_BYTES 1755

```text
{
  "id": "FL-E",
  "description": "tick size + BUY ceiling / SELL floor (§9.1 FL-E)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-E",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100.03",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "99.97",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0.05",
    "currency_decimals": 2
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.20",
    "exit_fill": "99.80",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.0003",
    "exit_spread_cost": "0.9997",
    "entry_slippage_cost": "0.50015",
    "exit_slippage_cost": "0.49985",
    "entry_rounding_cost": "0.19955",
    "exit_rounding_cost": "0.20045",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "2.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "-0.60",
    "total_friction": "4.40",
    "net_pnl": "-5.00",
    "friction_bps": "440000/10003"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-F.json LINES 1-75 FILE_SHA256 08aa5eae5502cd6fd29a355ec803698aab7fc7a85931f4b880dbaf3126bd85ef FILE_BYTES 2102

```text
{
  "id": "FL-F",
  "description": "ENTRY_MID stop anchor (§9.1 FL-F)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-F",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2,
    "stop": {
      "loss_pct": "0.01",
      "anchor": "ENTRY_MID"
    }
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.15",
    "exit_fill": "99.85",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.00",
    "exit_spread_cost": "1.00",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.50",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "2.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "0.00",
    "total_friction": "4.00",
    "net_pnl": "-4.00",
    "friction_bps": "40.00",
    "stop_anchor": "ENTRY_MID",
    "stop_anchor_price": "100.00",
    "stop_trigger_mid": "99.00",
    "stop_exit_fill": "98.8515",
    "stop_exit_spread_cost": "0.99",
    "stop_exit_slippage_cost": "0.495",
    "stop_exit_rounding_cost": "0.00",
    "stop_exit_commission": "0.49",
    "net_pnl_at_stop": "-13.975"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-G.json LINES 1-75 FILE_SHA256 cfb9b2c21866cba205a8cfe357a88e6d6f240f2035b9106d96a1587d32cc87f4 FILE_BYTES 2123

```text
{
  "id": "FL-G",
  "description": "ENTRY_FILL stop anchor (§9.1 FL-G)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-G",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2,
    "stop": {
      "loss_pct": "0.01",
      "anchor": "ENTRY_FILL"
    }
  },
  "expected": {
    "entry_order_side": "BUY",
    "exit_order_side": "SELL",
    "entry_fill": "100.15",
    "exit_fill": "99.85",
    "entry_spread_per_fill_bps": "10.00",
    "exit_spread_per_fill_bps": "10.00",
    "spread_per_fill_bps": "10.00",
    "entry_spread_cost": "1.00",
    "exit_spread_cost": "1.00",
    "entry_slippage_cost": "0.50",
    "exit_slippage_cost": "0.50",
    "entry_rounding_cost": "0.00",
    "exit_rounding_cost": "0.00",
    "entry_commission": "0.50",
    "exit_commission": "0.50",
    "round_trip_spread_cost": "2.00",
    "round_trip_slippage_cost": "1.00",
    "round_trip_commission": "1.00",
    "gross_pnl": "0.00",
    "total_friction": "4.00",
    "net_pnl": "-4.00",
    "friction_bps": "40.00",
    "stop_anchor": "ENTRY_FILL",
    "stop_anchor_price": "100.15",
    "stop_trigger_mid": "99.1485",
    "stop_exit_fill": "98.99977725",
    "stop_exit_spread_cost": "0.991485",
    "stop_exit_slippage_cost": "0.4957425",
    "stop_exit_rounding_cost": "0.00",
    "stop_exit_commission": "0.49",
    "net_pnl_at_stop": "-12.4922275"
  },
  "expected_source": "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); section-8 book values verified item-for-item by scripts/gen_golden.py"
}
```

## FILE: tests/golden/FL-H.json LINES 1-42 FILE_SHA256 184f8a76f9a98263dde50d66fa1bc500b6d84d7bdbf84f622c34e02aa18c1ea1 FILE_BYTES 966

```text
{
  "id": "FL-H",
  "description": "成本参数边界/拒绝输入 (§9.1 FL-H)",
  "input": {
    "schema": "frictionledger.trade/v1",
    "trade_id": "FL-H",
    "currency": "USD",
    "side": "LONG",
    "quantity": "10",
    "multiplier": "1",
    "spread_convention": "QUOTE_WIDTH",
    "entry": {
      "mid_price": "100",
      "spread_bps": "-5",
      "slippage_bps": "5"
    },
    "exit": {
      "mid_price": "100",
      "spread_bps": "20",
      "slippage_bps": "5"
    },
    "commission_entry": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "commission_exit": {
      "fixed_per_order": "0",
      "per_unit": "0",
      "notional_rate": "0.0005",
      "minimum": "0"
    },
    "tick_size": "0",
    "currency_decimals": 2
  },
  "expected": {
    "error": "INVALID_INPUT",
    "field": "entry.spread_bps"
  },
  "expected_source": "PROJECT_BOOK §6.1 (spread_bps >= 0)"
}
```
