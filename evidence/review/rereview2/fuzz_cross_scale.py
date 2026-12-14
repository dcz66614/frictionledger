"""Second re-review fuzz: random extreme trades biased to cross-scale shapes
(huge products + tiny fixed fees), checked against the Fraction Oracle,
conservation and component reconciliation. Exit 0 iff no failures."""
import json, sys, random
from fractions import Fraction
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/tests")

from frictionledger.validation import parse_trade
from frictionledger.core.ledger import calculate_trade
from tests.oracle import parity_lib

ROOT = "/home/hatch/workspace/p050-establishment/P050-FrictionLedger"
rng = random.Random(20261214)

def num(exp_lo, exp_hi, max_digits=50):
    nd = rng.randint(1, max_digits)
    digits = str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(nd - 1))
    exp = rng.randint(exp_lo, exp_hi)
    return f"{digits}e{exp - (nd - 1)}" if rng.random() < 0.7 else digits

def bps():
    return rng.choice(["0", "5", "20", "123.456", num(-5, 3, 10)])

fails = []
calc = rejected = 0
for i in range(400):
    big = rng.random() < 0.6
    e = rng.randint(20, 50) if big else rng.randint(-50, 50)
    t = {"schema": "frictionledger.trade/v1", "trade_id": f"FZ{i}", "currency": "USD",
         "side": rng.choice(["LONG", "SHORT"]),
         "quantity": f"1e{e}" if big else num(-30, 30),
         "multiplier": f"1e{e}" if big else num(-30, 30),
         "spread_convention": rng.choice(["QUOTE_WIDTH", "HALF_SPREAD"]),
         "entry": {"mid_price": f"1e{e}" if big else num(-60, 60), "spread_bps": bps(), "slippage_bps": bps()},
         "exit": {"mid_price": f"2e{e}" if big else num(-60, 60), "spread_bps": bps(), "slippage_bps": bps()},
         "commission_entry": {"fixed_per_order": rng.choice(["0.01", "1e-30", "0.005", num(-40, 5, 12)]),
                              "per_unit": rng.choice(["0", num(-20, 5, 8)]),
                              "notional_rate": rng.choice(["0", "0.001", num(-15, 0, 8)]),
                              "minimum": rng.choice(["0", "0.01", num(-20, 5, 8)])},
         "commission_exit": {"fixed_per_order": rng.choice(["0", "0.01", "1e-25"]),
                             "per_unit": "0", "notional_rate": rng.choice(["0", "0.002"]), "minimum": "0"},
         "tick_size": rng.choice(["0", f"1e{e-10}", "0.01", num(-60, 20, 6)]),
         "currency_decimals": rng.choice([0, 2, 4])}
    if rng.random() < 0.35:
        t["stop"] = {"loss_pct": rng.choice(["0.5", "0.01", num(-30, -1, 10)]),
                     "anchor": rng.choice(["ENTRY_MID", "ENTRY_FILL"])}
    try:
        tr = parse_trade(t)
    except Exception:
        rejected += 1
        continue
    try:
        r = calculate_trade(tr)
    except Exception as ex:
        fails.append((i, f"parse OK but calculate raised {type(ex).__name__}: {ex}"))
        continue
    calc += 1
    if Fraction(r.gross_pnl) - Fraction(r.net_pnl) != Fraction(r.total_friction):
        fails.append((i, "conservation violated"))
        continue
    comps = [r.entry_ledger.spread_cost, r.entry_ledger.slippage_cost, r.entry_ledger.rounding_cost,
             r.entry_ledger.commission, r.exit_ledger.spread_cost, r.exit_ledger.slippage_cost,
             r.exit_ledger.rounding_cost, r.exit_ledger.commission]
    if sum((Fraction(c) for c in comps), Fraction(0)) != Fraction(r.total_friction):
        fails.append((i, "component reconciliation violated"))
        continue
    errs, worst = parity_lib.compare_case(t)
    if errs:
        fails.append((i, f"oracle mismatch: {errs[:2]}"))

print(f"cases=400 calculated={calc} parse_rejected={rejected} failures={len(fails)}")
for f in fails[:10]:
    print("FAIL", f)
sys.exit(0 if not fails else 1)
