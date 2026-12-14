import json, sys, time
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
from frictionledger.validation import parse_trade
from frictionledger.core.ledger import calculate_trade

def base(**kw):
    t = {
      "schema": "frictionledger.trade/v1", "trade_id": "T1", "currency": "USD",
      "side": "LONG", "quantity": "10", "multiplier": "1",
      "spread_convention": "QUOTE_WIDTH",
      "entry": {"mid_price":"100","spread_bps":"20","slippage_bps":"5"},
      "exit": {"mid_price":"100","spread_bps":"20","slippage_bps":"5"},
      "commission_entry": {"fixed_per_order":"1","per_unit":"0.1","notional_rate":"0.001","minimum":"2"},
      "commission_exit": {"fixed_per_order":"1","per_unit":"0.1","notional_rate":"0.001","minimum":"2"},
      "tick_size": "0", "currency_decimals": 2,
    }
    t.update(kw); return t

def run(name, d):
    try:
        r = calculate_trade(parse_trade(d))
        print(f"{name}: net={r.net_pnl} friction={r.total_friction} e_fill={r.entry_ledger.fill_price} x_fill={r.exit_ledger.fill_price} e_fee={r.entry_ledger.commission} x_fee={r.exit_ledger.commission} e_rnd={r.entry_ledger.rounding_cost} x_rnd={r.exit_ledger.rounding_cost}")
    except Exception as e:
        print(f"{name}: {type(e).__name__}: {str(e)[:160]}")

run("tick_exact", base(entry={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05"))
run("tick_ceil", base(entry={"mid_price":"100.01","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05"))
run("tick_floor_sell", base(exit={"mid_price":"100.01","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05"))
run("half_up", base(commission_entry={"fixed_per_order":"2.005","per_unit":"0","notional_rate":"0","minimum":"0"}))
run("half_down", base(commission_entry={"fixed_per_order":"2.0049","per_unit":"0","notional_rate":"0","minimum":"0"}))
run("prec40", base(entry={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"},
                   exit={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"}))
run("short_flat", base(side="SHORT"))
run("long_flat", base(side="LONG"))
run("ccy0", base(currency_decimals=0))
run("ccy8", base(currency_decimals=8))
run("stop_tick_zero", base(tick_size="1000", stop={"loss_pct":"0.1","anchor":"ENTRY_MID"}))
for anchor in ("ENTRY_MID","ENTRY_FILL"):
    for s in ("20","500"):
        r = calculate_trade(parse_trade(base(entry={"mid_price":"100","spread_bps":s,"slippage_bps":"5"}, stop={"loss_pct":"0.1","anchor":anchor})))
        print(f"stop {anchor} spread={s}: trigger={r.stop_ledger.stop_trigger_mid} anchor_price={r.stop_ledger.anchor_price} exit_fill={r.stop_ledger.exit_fill_price} net_at_stop={r.stop_ledger.net_pnl_at_stop}")
# SHORT stop trigger direction
r = calculate_trade(parse_trade(base(side="SHORT", stop={"loss_pct":"0.1","anchor":"ENTRY_MID"})))
print(f"short_stop: trigger={r.stop_ledger.stop_trigger_mid} exit_fill={r.stop_ledger.exit_fill_price} net_at_stop={r.stop_ledger.net_pnl_at_stop}")
# conservation on prec40 vs exact Fraction
from fractions import Fraction
r = calculate_trade(parse_trade(base(entry={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"},
                   exit={"mid_price":"101.987654321098765432109876543210987654321","spread_bps":"20","slippage_bps":"5"})))
print(f"prec40_move: gross={r.gross_pnl} net={r.net_pnl} friction={r.total_friction} conservation_ok={r.gross_pnl - r.net_pnl == r.total_friction}")
# exact expected friction via Fraction: h=10bps each leg, l=5
q=Fraction(10); me=Fraction("100.123456789012345678901234567890123456789"); mx=Fraction("101.987654321098765432109876543210987654321")
h=Fraction(10); l=Fraction(5)
sc = q*me*h/10000 + q*mx*h/10000; sl = q*me*l/10000 + q*mx*l/10000
print(f"exact spread+slippage (Fraction) = {float(sc+sl):.15f}; code spread+slip = {r.entry_ledger.spread_cost + r.exit_ledger.spread_cost + r.entry_ledger.slippage_cost + r.exit_ledger.slippage_cost}")
diff = abs(Fraction(r.entry_ledger.spread_cost + r.exit_ledger.spread_cost + r.entry_ledger.slippage_cost + r.exit_ledger.slippage_cost) - (sc+sl))
print(f"abs diff vs exact = {float(diff):.3e} (PLAN 5.3 oracle tolerance 1e-12)")
