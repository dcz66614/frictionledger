import json, sys
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
from frictionledger.validation import parse_trade
from frictionledger.core.ledger import calculate_trade, calculate_batch as core_batch

def fla(**kw):
    t = json.load(open("/home/hatch/workspace/p050-establishment/P050-FrictionLedger/examples/FL-A.json"))
    t.update(kw); return t

print("--- F01 conservation ---")
t = fla(quantity="1.23456789", multiplier="1.23456789",
        entry={"mid_price":"123.45678901","spread_bps":"1.23456789","slippage_bps":"5"})
r = calculate_trade(parse_trade(t))
print(f"gross={r.gross_pnl} net={r.net_pnl}")
# FIX-T011-1 measurement correction: the original probe subtracted in
# the ambient 28-digit context, so the probe's own subtraction rounded
# the difference and reported False even for exact ledgers. The
# expectation is unchanged (exact equality); it is now measured with
# context-free Fraction arithmetic.
from fractions import Fraction
diff = Fraction(r.gross_pnl) - Fraction(r.net_pnl)
print(f"gross-net={diff} (exact, via Fraction)")
print(f"friction ={r.total_friction}")
print(f"exact equality: {diff == Fraction(r.total_friction)}")
rep = core_batch([parse_trade(t)])
print(f"batch validation_summary: {rep.validation_summary}")

print("--- F02 tick precision ---")
t = fla(entry={"mid_price":"100.00000000000000000000000001","spread_bps":"0","slippage_bps":"0"}, tick_size="0.01")
r = calculate_trade(parse_trade(t))
print(f"entry fill={r.entry_ledger.fill_price} rounding_cost={r.entry_ledger.rounding_cost} (exact expectation: fill 100.01, cost ~0.1)")

print("--- F03 fee HALF_UP boundary ---")
t = fla(commission_entry={"fixed_per_order":"0.0049999999999999999999999999999","per_unit":"0","notional_rate":"0","minimum":"0"})
r = calculate_trade(parse_trade(t))
print(f"entry fee={r.entry_ledger.commission} (exact: 0.004999...9 < 0.005 -> 0.00)")

print("--- F05 validate vs calculate, tick=101 ---")
t = fla(tick_size="101")
try:
    parse_trade(t); print("parse_trade: OK (validation passes)")
except Exception as e: print(f"parse_trade: {e}")
try:
    calculate_trade(parse_trade(t)); print("calculate: OK")
except Exception as e: print(f"calculate: {type(e).__name__}: {e}")

print("--- F06 unselected anchor ---")
base = fla(entry={"mid_price":"1.1","spread_bps":"0","slippage_bps":"0"},
           exit={"mid_price":"1.1","spread_bps":"0","slippage_bps":"0"},
           tick_size="1", stop={"loss_pct":"0.5","anchor":"ENTRY_FILL"})
r = calculate_trade(parse_trade(base))
print(f"selected ENTRY_FILL: anchor={r.stop_ledger.anchor_price} trigger={r.stop_ledger.stop_trigger_mid} exit_fill={r.stop_ledger.exit_fill_price} net={r.stop_ledger.net_pnl_at_stop}")
alt = dict(base); alt["stop"]={"loss_pct":"0.5","anchor":"ENTRY_MID"}
try:
    r2 = calculate_trade(parse_trade(alt)); print(f"unselected ENTRY_MID: trigger={r2.stop_ledger.stop_trigger_mid} exit_fill={r2.stop_ledger.exit_fill_price}")
except Exception as e: print(f"unselected ENTRY_MID raises: {type(e).__name__}: {e}")

print("--- F07 BUY adverse==1 ---")
t = fla(entry={"mid_price":"100","spread_bps":"20","slippage_bps":"9990"})
try:
    parse_trade(t); print("parse: OK")
except Exception as e: print(f"parse: {e}")
from decimal import Decimal
from frictionledger.core.prices import raw_fill_price
from frictionledger.models import OrderSide
print(f"raw_fill BUY a=1: {raw_fill_price(Decimal(100), OrderSide.BUY, Decimal(1))}")

print("--- F08 core batch cap ---")
tr = parse_trade(fla())
rep = core_batch([tr]*10001)
print(f"core calculate_batch 10001 trades -> trade_count={rep.trade_count}")

print("--- F09 schema vs parser ---")
t = fla(); t["quantity"]=10; t["stop"]=None
try:
    r = calculate_trade(parse_trade(t)); print(f"int quantity + stop=null: parsed+calculated, friction={r.total_friction}")
except Exception as e: print(f"rejected: {e}")
sch = json.load(open("/home/hatch/workspace/p050-establishment/P050-FrictionLedger/examples/schema/trade.schema.json"))
print(f"schema quantity type: {sch['properties']['quantity']}")
print(f"schema stop: {sch['properties'].get('stop')}")

print("--- F11 row keys ---")
from frictionledger.io.json_io import calculate_batch as io_batch, report_to_dict
rep = io_batch([parse_trade(fla())])
d = report_to_dict(rep)
print(f"row keys: {list(d['rows'][0].keys())}")
print(f"summary: {d['validation_summary']}")
