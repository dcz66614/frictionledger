"""Deterministic random-case generator for oracle parity (P050-T007).

Cases are plain ``frictionledger.trade/v1`` dicts with decimal strings,
generated from a fixed seed (plan section 9.2: seed 20261129, >= 1,000
cases covering LONG/SHORT, both spread conventions, tick on/off, stop
on/off and commission combinations). The generator only produces
section-6-valid inputs: mids stay well above the largest tick so a
SELL floor can never reach zero, and spread+slippage stays far below
the 10,000 bps positivity bound.
"""

from __future__ import annotations

import random

DEFAULT_SEED = 20261129


def _money(rng: random.Random, lo: int, hi: int, places: int = 2) -> str:
    scale = 10 ** places
    return f"{rng.randint(lo * scale, hi * scale) / scale:.{places}f}"


def _bps(rng: random.Random, hi: int) -> str:
    # Mix integral and half-bps values; sometimes exactly zero.
    roll = rng.random()
    if roll < 0.08:
        return "0"
    value = rng.randint(0, hi * 2) / 2
    return str(int(value)) if value == int(value) else str(value)


def _commission(rng: random.Random) -> dict:
    def pick(options: list[str]) -> str:
        return rng.choice(options)

    return {
        "fixed_per_order": pick(["0", "0", "0.25", "0.50", "1", "1.99", "2.50"]),
        "per_unit": pick(["0", "0", "0.001", "0.01", "0.02", "0.05"]),
        "notional_rate": pick(["0", "0.0001", "0.0003", "0.0005", "0.001", "0.0025"]),
        "minimum": pick(["0", "0", "0.50", "1.00", "1.75", "2.50", "5.00"]),
    }


def generate_case(rng: random.Random, index: int) -> dict:
    side = rng.choice(["LONG", "SHORT"])
    convention = rng.choice(["QUOTE_WIDTH", "PER_FILL_ADVERSE"])
    quantity = rng.choice([
        str(rng.randint(1, 500)),
        str(rng.randint(1, 100)),
        f"{rng.randint(1, 200)}.5",
        f"{rng.randint(1, 50)}.25",
    ])
    multiplier = rng.choice(["1", "1", "1", "10", "100", "0.5", "2.5"])
    tick = rng.choice(["0", "0", "0.01", "0.05", "0.10", "0.25", "0.50", "1"])
    decimals = rng.choice([2, 2, 2, 0, 1, 3, 4, 8])
    case = {
        "schema": "frictionledger.trade/v1",
        "trade_id": f"RND-{index:05d}",
        "currency": "USD",
        "side": side,
        "quantity": quantity,
        "multiplier": multiplier,
        "spread_convention": convention,
        "entry": {
            "mid_price": _money(rng, 10, 2000, rng.choice([2, 2, 3, 4])),
            "spread_bps": _bps(rng, 200),
            "slippage_bps": _bps(rng, 100),
        },
        "exit": {
            "mid_price": _money(rng, 10, 2000, rng.choice([2, 2, 3, 4])),
            "spread_bps": _bps(rng, 200),
            "slippage_bps": _bps(rng, 100),
        },
        "commission_entry": _commission(rng),
        "commission_exit": _commission(rng),
        "tick_size": tick,
        "currency_decimals": decimals,
    }
    if rng.random() < 0.45:
        case["stop"] = {
            "loss_pct": rng.choice(["0", "0.001", "0.005", "0.01", "0.02", "0.05", "0.1", "0.25", "0.5"]),
            "anchor": rng.choice(["ENTRY_MID", "ENTRY_FILL"]),
        }
    return case


def generate_cases(seed: int = DEFAULT_SEED, count: int = 1000) -> list[dict]:
    rng = random.Random(seed)
    return [generate_case(rng, i) for i in range(count)]
