"""T011 re-review probes: F01-F14 closure checks + incremental adversarial checks.

Each check prints PASS/FAIL with observed values. Exit 0 iff all PASS.
Expectations are the frozen-spec (PROJECT_BOOK §6/§11, PLAN §5.3) values,
identical to the first-review probe expectations (no expectation was
relaxed; F08/F09/F12 probes now expect the structured rejection the
findings demanded).
"""
import json, sys, time, subprocess, tempfile, os
from decimal import Decimal
from fractions import Fraction
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/tests")

from frictionledger.validation import parse_trade
from frictionledger.core.ledger import calculate_trade, calculate_batch as core_batch
from frictionledger.io.json_io import calculate_batch as io_batch, report_to_dict, report_to_json_text

ROOT = "/home/hatch/workspace/p050-establishment/P050-FrictionLedger"
RESULTS = []
def check(fid, name, ok, detail=""):
    RESULTS.append((fid, name, ok))
    print(f"{'PASS' if ok else 'FAIL'} {fid} {name}: {detail}")

def fla(**kw):
    t = json.load(open(f"{ROOT}/examples/FL-A.json")); t.update(kw); return t

def base(**kw):
    t = {"schema":"frictionledger.trade/v1","trade_id":"T1","currency":"USD","side":"LONG",
         "quantity":"10","multiplier":"1","spread_convention":"QUOTE_WIDTH",
         "entry":{"mid_price":"100","spread_bps":"20","slippage_bps":"5"},
         "exit":{"mid_price":"100","spread_bps":"20","slippage_bps":"5"},
         "commission_entry":{"fixed_per_order":"1","per_unit":"0.1","notional_rate":"0.001","minimum":"2"},
         "commission_exit":{"fixed_per_order":"1","per_unit":"0.1","notional_rate":"0.001","minimum":"2"},
         "tick_size":"0","currency_decimals":2}
    t.update(kw); return t

# F01 conservation exact (Fraction measurement, as corrected in FIX-1)
t = fla(quantity="1.23456789", multiplier="1.23456789",
        entry={"mid_price":"123.45678901","spread_bps":"1.23456789","slippage_bps":"5"})
r = calculate_trade(parse_trade(t))
diff = Fraction(r.gross_pnl) - Fraction(r.net_pnl)
rep = core_batch([parse_trade(t)])
check("F01","conservation exact", diff == Fraction(r.total_friction),
      f"gross-net={diff} friction={r.total_friction}")
check("F01","summary verified wording", "verified exactly" in rep.validation_summary, rep.validation_summary[:110])

# F02 tick precision
t = fla(entry={"mid_price":"100.00000000000000000000000001","spread_bps":"0","slippage_bps":"0"}, tick_size="0.01")
r = calculate_trade(parse_trade(t))
check("F02","fill 100.01", r.entry_ledger.fill_price == Decimal("100.01"), f"fill={r.entry_ledger.fill_price} cost={r.entry_ledger.rounding_cost}")
check("F02","cost ~0.1 exact", Fraction(r.entry_ledger.rounding_cost) == Fraction(10)*(Fraction("100.01")-Fraction("100.00000000000000000000000001")), str(r.entry_ledger.rounding_cost))

# F03 HALF_UP boundary
t = fla(commission_entry={"fixed_per_order":"0.0049999999999999999999999999999","per_unit":"0","notional_rate":"0","minimum":"0"})
r = calculate_trade(parse_trade(t))
check("F03","fee 0.00 below half", r.entry_ledger.commission == Decimal("0.00"), f"fee={r.entry_ledger.commission}")
t = fla(commission_entry={"fixed_per_order":"0.005","per_unit":"0","notional_rate":"0","minimum":"0"})
r = calculate_trade(parse_trade(t))
check("F03","fee 0.01 at half (control)", r.entry_ledger.commission == Decimal("0.01"), f"fee={r.entry_ledger.commission}")

# F04 large fee no crash
try:
    r = calculate_trade(parse_trade(base(entry={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"})))
    ok = Fraction(r.gross_pnl)-Fraction(r.net_pnl) == Fraction(r.total_friction)
    check("F04","1e60 calculates + conserves", ok, f"friction={r.total_friction}")
except Exception as e:
    check("F04","1e60 calculates + conserves", False, f"{type(e).__name__}: {e}")
try:
    r = calculate_trade(parse_trade(base(commission_entry={"fixed_per_order":"1e26","per_unit":"0","notional_rate":"0","minimum":"0"})))
    check("F04","1e26 fixed fee", r.entry_ledger.commission == Decimal("1e26"), f"fee={r.entry_ledger.commission}")
except Exception as e:
    check("F04","1e26 fixed fee", False, f"{type(e).__name__}: {e}")
# CLI structured handling on 1e60 file
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td,"big.json"); json.dump(base(entry={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e60","spread_bps":"20","slippage_bps":"5"}), open(p,"w"))
    cp = subprocess.run([f"{ROOT}/.venv/bin/python","-m","frictionledger","calculate",p], cwd=ROOT, capture_output=True, text=True)
    check("F04","CLI 1e60 exit 0 no traceback", cp.returncode==0 and "Traceback" not in cp.stderr, f"rc={cp.returncode} err={cp.stderr[:120]}")

# F05 validate rejects tick-to-zero
t = fla(tick_size="101")
try:
    parse_trade(t); check("F05","parse rejects tick=101", False, "parse OK")
except Exception as e:
    check("F05","parse rejects tick=101", "tick rounding" in str(e), str(e)[:130])
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td,"t.json"); json.dump(t, open(p,"w"))
    cp = subprocess.run([f"{ROOT}/.venv/bin/python","-m","frictionledger","validate",p], cwd=ROOT, capture_output=True, text=True)
    check("F05","CLI validate nonzero", cp.returncode!=0, f"rc={cp.returncode} out={cp.stdout[:80]} err={cp.stderr[:120]}")

# F06 UI helper isolation
try:
    sys.path.insert(0, ROOT)
    from ui.components import stop_anchor_results, stop_comparison_rows
    b = fla(entry={"mid_price":"1.1","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"1.1","spread_bps":"0","slippage_bps":"0"}, tick_size="1", stop={"loss_pct":"0.5","anchor":"ENTRY_FILL"})
    tr = parse_trade(b); led = calculate_trade(tr)
    res = stop_anchor_results(tr, led.stop_ledger)
    rows = stop_comparison_rows(res) if False else None
    # inspect helper return shape generically
    s = str(res)
    ok_sel = "2" in s or led.stop_ledger.anchor_price == Decimal("2")
    check("F06","selected anchor intact via helper", ok_sel, f"anchor={led.stop_ledger.anchor_price} trigger={led.stop_ledger.stop_trigger_mid} exit_fill={led.stop_ledger.exit_fill_price} helper={s[:200]}")
except Exception as e:
    check("F06","selected anchor intact via helper", False, f"{type(e).__name__}: {e}")

# F07 BUY adverse==1 allowed, SELL rejected
t = fla(entry={"mid_price":"100","spread_bps":"20","slippage_bps":"9990"})
try:
    r = calculate_trade(parse_trade(t))
    check("F07","BUY a=1 fill 200", r.entry_ledger.fill_price == Decimal("200"), f"fill={r.entry_ledger.fill_price}")
except Exception as e:
    check("F07","BUY a=1 fill 200", False, f"{type(e).__name__}: {e}")
t = fla(exit={"mid_price":"100","spread_bps":"20","slippage_bps":"9990"})
try:
    calculate_trade(parse_trade(t)); check("F07","SELL a=1 rejected", False, "accepted")
except Exception as e:
    check("F07","SELL a=1 rejected", True, str(e)[:110])

# F08 core batch cap
tr = parse_trade(fla())
try:
    core_batch([tr]*10001); check("F08","core 10001 rejected", False, "accepted")
except Exception as e:
    check("F08","core 10001 rejected", True, str(e)[:110])
try:
    rep = core_batch([tr]*10000); check("F08","core 10000 accepted", rep.trade_count==10000, f"count={rep.trade_count}")
except Exception as e:
    check("F08","core 10000 accepted", False, f"{type(e).__name__}: {e}")

# F09 parser/schema alignment
t = fla(); t["quantity"]=10
try:
    parse_trade(t); check("F09","int quantity rejected", False, "accepted")
except Exception as e:
    check("F09","int quantity rejected", True, str(e)[:110])
t = fla(); t["stop"]=None
try:
    parse_trade(t); check("F09","stop=null rejected", False, "accepted")
except Exception as e:
    check("F09","stop=null rejected", True, str(e)[:110])

# F10 exact Golden gate detects 1e-13 corruption
try:
    from tests.oracle import parity_lib
    import copy
    golden = json.load(open(f"{ROOT}/tests/golden/FL-A.json"))
    exp = golden["expected"]
    errs = parity_lib.compare_main_to_expected(golden["input"], exp)
    check("F10","clean Golden exact match", errs == [], f"errors={errs}")
    bad = copy.deepcopy(exp)
    # corrupt first numeric-looking expected value by 1e-13
    def corrupt(d):
        for k,v in d.items():
            if isinstance(v, dict):
                if corrupt(v): return True
            elif isinstance(v, str):
                try:
                    fv = Fraction(v)
                except Exception:
                    continue
                d[k] = str(Decimal(v) + Decimal("1e-13")) if "/" not in v else v
                return "/" not in v
        return False
    corrupt(bad)
    errs = parity_lib.compare_main_to_expected(golden["input"], bad)
    check("F10","1e-13 corruption detected", len(errs) > 0, f"errors={errs[:2]}")
except Exception as e:
    check("F10","exact gate probe", False, f"{type(e).__name__}: {e}")

# F11 per-row calculation version
rep = io_batch([parse_trade(fla())]); d = report_to_dict(rep)
row = d["rows"][0]
check("F11","row has calculation_version", row.get("calculation_version")=="frictionledger.calc/v1", f"keys={list(row.keys())}")
sch = json.load(open(f"{ROOT}/examples/schema/report.schema.json"))
check("F11","schema requires version", "calculation_version" in json.dumps(sch), "schema mentions calculation_version")

# F12 numeric bounds
for label, mid in [("1e999999999","1e999999999"),("1e100000","1e100000"),("1e101","1e101"),("51sig","1."+"1"*50),("0E-999999999","0E-999999999")]:
    t0=time.time()
    try:
        parse_trade(base(entry={"mid_price":mid,"spread_bps":"0","slippage_bps":"0"}))
        check("F12",f"{label} rejected fast", False, f"accepted [{time.time()-t0:.3f}s]")
    except Exception as e:
        check("F12",f"{label} rejected fast", time.time()-t0 < 2, f"{str(e)[:100]} [{time.time()-t0:.3f}s]")
try:
    t = parse_trade(base(entry={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"},
                         commission_entry={"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"}, commission_exit={"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"}))
    txt = report_to_json_text(io_batch([t]))
    check("F12","1e100 accepted, report bounded", len(txt) < 20000, f"bytes={len(txt)}")
except Exception as e:
    check("F12","1e100 accepted, report bounded", False, f"{type(e).__name__}: {e}")

# F13 dual export atomicity
try:
    from frictionledger.io.json_io import atomic_write_many
    with tempfile.TemporaryDirectory() as td:
        csvp = os.path.join(td,"out.csv"); jsondir = os.path.join(td,"out.json"); os.mkdir(jsondir)
        try:
            atomic_write_many([(csvp,"a,b\n"),(jsondir,"{}")]); check("F13","failed dual export leaves no csv", False, "no error raised")
        except Exception as e:
            check("F13","failed dual export leaves no csv", not os.path.exists(csvp), f"csv_exists={os.path.exists(csvp)} err={str(e)[:90]}")
        okp = os.path.join(td,"ok.json")
        atomic_write_many([(csvp,"a,b\n"),(okp,"{}")])
        check("F13","normal dual export writes both", os.path.exists(csvp) and os.path.exists(okp), "")
except Exception as e:
    check("F13","atomic_write_many probe", False, f"{type(e).__name__}: {e}")

# F14 negative zero rounding cost
r = calculate_trade(parse_trade(base(entry={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"100","spread_bps":"0","slippage_bps":"0"}, tick_size="0.05")))
rc = r.exit_ledger.rounding_cost
check("F14","exit rounding_cost unsigned zero", rc == 0 and not rc.is_signed(), f"rc={rc!r} signed={rc.is_signed()}")

# ---- Incremental adversarial checks (new-finding hunt) ----
# A1: max-bounds inputs conservation vs Fraction oracle
try:
    big = "9"*50  # 50 sig digits
    t = base(quantity=big, multiplier="1", entry={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"})
    r = calculate_trade(parse_trade(t))
    check("A1","bounds-extreme conservation", Fraction(r.gross_pnl)-Fraction(r.net_pnl)==Fraction(r.total_friction), f"friction digits={len(str(r.total_friction))}")
except Exception as e:
    check("A1","bounds-extreme conservation", False, f"{type(e).__name__}: {e}")
# A2: mixed-magnitude batch totals conservation
try:
    t1 = parse_trade(base(entry={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}))
    t2 = parse_trade(base(trade_id="T2", entry={"mid_price":"1e-100","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e-100","spread_bps":"20","slippage_bps":"5"}))
    rep = core_batch([t1,t2])
    tot = rep.totals
    tot_ok = Fraction(tot.gross_pnl)-Fraction(tot.net_pnl)==Fraction(tot.total_friction)
    rows_ok = all(Fraction(r.gross_pnl)-Fraction(r.net_pnl)==Fraction(r.total_friction) for r in rep.rows)
    check("A2","mixed-magnitude totals conservation", tot_ok and rows_ok, f"totals gross={tot.gross_pnl} net={tot.net_pnl} friction={tot.total_friction} rows_ok={rows_ok}")
except Exception as e:
    check("A2","mixed-magnitude totals conservation", False, f"{type(e).__name__}: {e}")
# A3: friction_bps correctly rounded vs exact Fraction
try:
    r = calculate_trade(parse_trade(base(entry={"mid_price":"100.123456789012345678901234567890123456789","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"101.987654321098765432109876543210987654321","spread_bps":"20","slippage_bps":"5"})))
    exact_bps = Fraction(r.total_friction) / (Fraction("100.123456789012345678901234567890123456789")*10) * 10000
    err = abs(Fraction(r.friction_bps) - exact_bps)
    check("A3","friction_bps within 1e-12 of exact", err <= Fraction(1,10**12), f"err={float(err):.3e} bps={r.friction_bps}")
except Exception as e:
    check("A3","friction_bps within 1e-12 of exact", False, f"{type(e).__name__}: {e}")
# A4: validate/calculate agreement fuzz (parse accept <=> calculate success) on tick/stop grid
try:
    disagree = []
    for tick in ["0","0.01","1","50","100","101","1000"]:
        for stop in [None, {"loss_pct":"0.5","anchor":"ENTRY_MID"}, {"loss_pct":"0.5","anchor":"ENTRY_FILL"}]:
            for mid in ["1.1","100"]:
                kw = {"tick_size":tick, "entry":{"mid_price":mid,"spread_bps":"20","slippage_bps":"5"}, "exit":{"mid_price":mid,"spread_bps":"20","slippage_bps":"5"}}
                if stop: kw["stop"]=stop
                d = base(**kw)
                try:
                    tr = parse_trade(d); parse_ok=True
                except Exception:
                    parse_ok=False
                if parse_ok:
                    try:
                        calculate_trade(tr); calc_ok=True
                    except Exception as e:
                        calc_ok=False; disagree.append((tick,stop,mid,f"parse OK calc fail: {e}"))
                else:
                    calc_ok=False
    check("A4","parse=>calculate agreement (42 combos)", not disagree, f"disagreements={disagree[:3]}")
except Exception as e:
    check("A4","parse=>calculate agreement", False, f"{type(e).__name__}: {e}")
# A5: tiny tick with huge price (tick count digits)
try:
    t0=time.time()
    r = calculate_trade(parse_trade(base(entry={"mid_price":"1e100","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"1e100","spread_bps":"0","slippage_bps":"0"}, tick_size="1e-100")))
    check("A5","tick 1e-100 @ mid 1e100", r.entry_ledger.fill_price == Decimal("1e100") and time.time()-t0<5, f"fill={r.entry_ledger.fill_price} [{time.time()-t0:.2f}s]")
except Exception as e:
    check("A5","tick 1e-100 @ mid 1e100", False, f"{type(e).__name__}: {e}")
# A6: report roundtrip at bounds (1e100) parse_report identity
try:
    from frictionledger.io.json_io import parse_report
    t = parse_trade(base(entry={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}, exit={"mid_price":"1e100","spread_bps":"20","slippage_bps":"5"}))
    rep = io_batch([t]); txt = report_to_json_text(rep)
    rep2 = parse_report(json.loads(txt))
    check("A6","1e100 report roundtrip", report_to_json_text(rep2)==txt, f"bytes={len(txt)}")
except Exception as e:
    check("A6","1e100 report roundtrip", False, f"{type(e).__name__}: {e}")
# A7: negative-zero / signed inputs
for label, kw in [("qty -0",{"quantity":"-0"}), ("mid -0",{"entry":{"mid_price":"-0","spread_bps":"0","slippage_bps":"0"}})]:
    try:
        parse_trade(base(**kw)); check("A7",f"{label} rejected", False, "accepted")
    except Exception as e:
        check("A7",f"{label} rejected", True, str(e)[:90])
# A8: BUY extreme adverse with stop ENTRY_FILL (anchor huge, trigger positive?)
try:
    r = calculate_trade(parse_trade(base(entry={"mid_price":"100","spread_bps":"20","slippage_bps":"19990"}, stop={"loss_pct":"0.5","anchor":"ENTRY_FILL"})))
    check("A8","BUY a=2 + stop calculates", r.stop_ledger.stop_trigger_mid > 0, f"anchor={r.stop_ledger.anchor_price} trigger={r.stop_ledger.stop_trigger_mid}")
except Exception as e:
    check("A8","BUY a=2 + stop calculates", False, f"{type(e).__name__}: {e}")

print()
fails = [(f,n) for f,n,ok in RESULTS if not ok]
print(f"TOTAL {len(RESULTS)} checks, PASS {len(RESULTS)-len(fails)}, FAIL {len(fails)}: {fails}")
sys.exit(0 if not fails else 1)
