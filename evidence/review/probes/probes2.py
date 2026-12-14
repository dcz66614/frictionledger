import json, sys, time
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
from frictionledger.validation import parse_trade, parse_batch
from frictionledger.core.ledger import calculate_trade
from frictionledger.io.json_io import report_to_json_text, calculate_batch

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

def run(name, d=None, raw=None, fn=None):
    t0=time.time()
    try:
        if fn: out = fn()
        else:
            t = parse_trade(json.loads(raw) if raw is not None else d)
            r = calculate_trade(t)
            out = f"net={r.net_pnl} friction={r.total_friction} e_fill={r.entry.fill_price} x_fill={r.exit.fill_price} e_fee={r.entry.fee} x_fee={r.exit.fee}"
        print(f"{name}: OK {out} [{time.time()-t0:.2f}s]")
    except Exception as e:
        print(f"{name}: {type(e).__name__}: {str(e)[:160]} [{time.time()-t0:.2f}s]")

# non-positive fill via adverse >= 1
run("nonpos_fill", base(spread_convention="PER_FILL_ADVERSE", exit={"mid_price":"100","spread_bps":"15000","slippage_bps":"0"}))
# tick floor to zero: SELL exit raw ~99.85, tick 1000 -> floor 0
run("tick_floor_zero", base(tick_size="1000"))
# tick exact on boundary, zero costs
run("tick_exact", base(entry={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05"))
# BUY just above tick: entry mid 100.01 tick 0.05 zero costs -> ceil 100.05
run("tick_ceil", base(entry={"mid_price":"100.01","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05"))
# HALF_UP exact half cent: fixed 2.005, others 0, minimum 0 -> expect 2.01
run("half_up", base(commission_entry={"fixed_per_order":"2.005","per_unit":"0","notional_rate":"0","minimum":"0"}))
# HALF_UP just below: 2.0049 -> 2.00
run("half_down", base(commission_entry={"fixed_per_order":"2.0049","per_unit":"0","notional_rate":"0","minimum":"0"}))
# JSON float quantity
run("float_qty", raw=json.dumps(base()).replace('"quantity": "10"','"quantity": 1.5'))
# NaN literal in JSON text
run("nan_literal", raw=json.dumps(base()).replace('"mid_price": "100"','"mid_price": NaN',1))
# Infinity string
run("inf_string", base(entry={"mid_price":"Infinity","spread_bps":"20","slippage_bps":"5"}))
# extreme exponent, zero fees: serialization size/time
def huge():
    t = parse_trade(base(entry={"mid_price":"1e100000","spread_bps":"20","slippage_bps":"5"},
                         exit={"mid_price":"1e100000","spread_bps":"20","slippage_bps":"5"},
                         commission_entry={"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"},
                         commission_exit={"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"}))
    rep = calculate_batch([t]); txt = report_to_json_text(rep)
    return f"report_json_bytes={len(txt)}"
run("huge_exp_1e5", fn=huge)
# fee quantize overflow: mid 1e60, notional fee
run("fee_quantize_1e60", base(entry={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"}))
# precision: 40-significant-digit mid, check conservation exactness vs Fraction oracle later; here print net digits
run("prec40", base(entry={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"},
                   exit={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"}))
# batch cap via parse_batch
def batchcap():
    b = {"schema":"frictionledger.batch/v1","trades":[base() for _ in range(10001)]}
    return f"loaded={len(parse_batch(b))}"
run("batch_10001", fn=batchcap)
# stop invariance
for anchor in ("ENTRY_MID","ENTRY_FILL"):
    for s in ("20","500"):
        t = parse_trade(base(entry={"mid_price":"100","spread_bps":s,"slippage_bps":"5"}, stop={"loss_pct":"0.1","anchor":anchor}))
        r = calculate_trade(t)
        print(f"stop {anchor} spread={s}: trigger={r.stop.stop_trigger_mid} exit_fill_at_stop={r.stop.exit_fill_price} net_at_stop={r.stop.net_pnl}")
# SHORT mirror: flat, costs symmetric?
t = parse_trade(base(side="SHORT")); r = calculate_trade(t)
print(f"short_flat: net={r.net_pnl} friction={r.total_friction} e_fill={r.entry.fill_price} x_fill={r.exit.fill_price}")
t = parse_trade(base(side="LONG")); r = calculate_trade(t)
print(f"long_flat: net={r.net_pnl} friction={r.total_friction} e_fill={r.entry.fill_price} x_fill={r.exit.fill_price}")
# stop with tick floor zero at stop exit: trigger 90, tick 1000
run("stop_tick_zero", base(tick_size="1000", stop={"loss_pct":"0.1","anchor":"ENTRY_MID"}))
# currency_decimals 0 and 8
run("ccy0", base(currency_decimals=0))
run("ccy8", base(currency_decimals=8))
# duplicate JSON key
run("dup_key", raw='{"schema":"frictionledger.trade/v1","schema":"frictionledger.trade/v1"}')
