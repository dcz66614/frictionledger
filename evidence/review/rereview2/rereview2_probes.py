"""T011 second re-review probes (after FIX-T011-6..9, base ccff16a).

Covers: F01/R01/R02 report inputs verbatim, k=5..50 cross-scale sweep,
F09 lexical parser/schema consistency, F13 rename-phase transaction,
validation identity-cache soundness, friction_bps exactness, SHORT/stop/
batch/sensitivity cross-scale shapes, CLI behaviour, Oracle field equality.
Exit 0 iff all PASS.
"""
import json, sys, time, subprocess, tempfile, os, re
from decimal import Decimal
from fractions import Fraction
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/tests")

from frictionledger.validation import parse_trade
from frictionledger.core.ledger import calculate_trade, calculate_batch as core_batch

ROOT = "/home/hatch/workspace/p050-establishment/P050-FrictionLedger"
RESULTS = []
def check(fid, name, ok, detail=""):
    RESULTS.append((fid, name, ok))
    print(f"{'PASS' if ok else 'FAIL'} {fid} {name}: {detail}")

def fla(**kw):
    t = json.load(open(f"{ROOT}/examples/FL-A.json")); t.update(kw); return t

ZERO_COMM = {"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"}

def reconcile(r):
    comps = [r.entry_ledger.spread_cost, r.entry_ledger.slippage_cost, r.entry_ledger.rounding_cost, r.entry_ledger.commission,
             r.exit_ledger.spread_cost, r.exit_ledger.slippage_cost, r.exit_ledger.rounding_cost, r.exit_ledger.commission]
    return sum((Fraction(c) for c in comps), Fraction(0)) == Fraction(r.total_friction)

def conserves(r):
    return Fraction(r.gross_pnl) - Fraction(r.net_pnl) == Fraction(r.total_friction)

# ---------- F01 report input ----------
t = fla(quantity="1e40", multiplier="1e40",
        entry={"mid_price":"1e40","spread_bps":"0","slippage_bps":"0"},
        exit={"mid_price":"2e40","spread_bps":"0","slippage_bps":"0"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="0")
try:
    r = calculate_trade(parse_trade(t))
    ok = (Fraction(r.gross_pnl) == Fraction(10)**120 and Fraction(r.total_friction) == Fraction(1,100)
          and conserves(r) and reconcile(r))
    check("F01","report input exact (gross 1e120, friction 0.01)", ok,
          f"gross={r.gross_pnl} friction={r.total_friction} net={r.net_pnl} conserve={conserves(r)} reconcile={reconcile(r)}")
except Exception as e:
    check("F01","report input exact", False, f"{type(e).__name__}: {e}")
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td,"f01.json"); json.dump(t, open(p,"w"))
    cp = subprocess.run([f"{ROOT}/.venv/bin/python","-m","frictionledger","calculate",p], cwd=ROOT, capture_output=True, text=True)
    check("F01","CLI exit 0, no traceback", cp.returncode==0 and "Traceback" not in cp.stderr, f"rc={cp.returncode} err={cp.stderr[:120]}")

# ---------- R01 report input ----------
t = fla(quantity="1e40", multiplier="1e40",
        entry={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="0")
try:
    r = calculate_trade(parse_trade(t))
    expect = Fraction(3)*10**117 + Fraction(1,100)
    rep = core_batch([parse_trade(t)])
    ok = Fraction(r.total_friction) == expect and reconcile(r) and conserves(r)
    check("R01","report input friction=3e117+0.01, components reconcile", ok,
          f"friction={r.total_friction} commission={r.entry_ledger.commission} reconcile={reconcile(r)}")
    check("R01","summary claims component verification", "component sum == total_friction" in rep.validation_summary, rep.validation_summary[:160])
except Exception as e:
    check("R01","report input", False, f"{type(e).__name__}: {e}")

# ---------- k=5..50 cross-scale sweep (both shapes) ----------
bad = []
for k in range(5, 51):
    e = f"1e{k}"
    t1 = fla(quantity=e, multiplier=e,
             entry={"mid_price":e,"spread_bps":"0","slippage_bps":"0"},
             exit={"mid_price":f"2e{k}","spread_bps":"0","slippage_bps":"0"},
             commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
             commission_exit=ZERO_COMM, tick_size="0")
    t2 = fla(quantity=e, multiplier=e,
             entry={"mid_price":e,"spread_bps":"20","slippage_bps":"5"},
             exit={"mid_price":e,"spread_bps":"20","slippage_bps":"5"},
             commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
             commission_exit=ZERO_COMM, tick_size="0")
    try:
        r1 = calculate_trade(parse_trade(t1)); r2 = calculate_trade(parse_trade(t2))
        if not (Fraction(r1.gross_pnl) == Fraction(10)**(3*k) and Fraction(r1.total_friction) == Fraction(1,100) and conserves(r1) and reconcile(r1)):
            bad.append((k,"F01shape", str(r1.gross_pnl)[:30], str(r1.total_friction)[:30]))
        if not (conserves(r2) and reconcile(r2)):
            bad.append((k,"R01shape", str(r2.total_friction)[:30]))
    except Exception as ex:
        bad.append((k, f"{type(ex).__name__}: {ex}"))
check("SWEEP","k=5..50 both shapes exact", not bad, f"bad={bad[:4]}")

# ---------- R02 UI percent conversion ----------
try:
    from ui.components import percent_to_fraction_str, fraction_to_percent_str
    pct = "1.00000000000000000000000000001"
    frac = percent_to_fraction_str(pct)
    check("R02","29-digit percent -> fraction exact", frac == "0.0100000000000000000000000000001", f"frac={frac}")
    back = fraction_to_percent_str(Decimal(frac))
    check("R02","roundtrip exact", back == pct, f"back={back}")
    rt_bad = []
    for s in ["0.000000000000000000000000000001", "99.999999999999999999999999999999999999999999999999",
              "3.1415926535897932384626433832795028841971693993751", "1e-30", "12.5", "0.1"]:
        f = percent_to_fraction_str(s); b = fraction_to_percent_str(Decimal(f))
        if Fraction(Decimal(b)) != Fraction(Decimal(s)) or Fraction(Decimal(f)) != Fraction(Decimal(s))/100:
            rt_bad.append((s, f, b))
    check("R02","multi-shape roundtrips exact", not rt_bad, f"bad={rt_bad}")
except Exception as e:
    check("R02","UI conversion probe", False, f"{type(e).__name__}: {e}")

# R02 end-to-end: UI-converted stop vs direct core
try:
    from ui.components import percent_to_fraction_str
    pct = "1.00000000000000000000000000001"
    frac_ui = percent_to_fraction_str(pct)
    common = dict(entry={"mid_price":"100","spread_bps":"0","slippage_bps":"0"},
                  exit={"mid_price":"100","spread_bps":"0","slippage_bps":"0"},
                  commission_entry=ZERO_COMM, commission_exit=ZERO_COMM, tick_size="1")
    r_ui = calculate_trade(parse_trade(fla(stop={"loss_pct":frac_ui,"anchor":"ENTRY_MID"}, **common)))
    r_direct = calculate_trade(parse_trade(fla(stop={"loss_pct":"0.0100000000000000000000000000001","anchor":"ENTRY_MID"}, **common)))
    su, sd = r_ui.stop_ledger, r_direct.stop_ledger
    ok = (su.stop_trigger_mid == sd.stop_trigger_mid and su.exit_fill_price == sd.exit_fill_price and su.net_pnl_at_stop == sd.net_pnl_at_stop)
    check("R02","UI path == direct core (trigger/fill/net)", ok,
          f"trigger={sd.stop_trigger_mid} fill={sd.exit_fill_price} net={sd.net_pnl_at_stop}")
    check("R02","direct values match rereview report (98.999..9900/98/-20.99)",
          str(sd.stop_trigger_mid).startswith("98.999") and sd.exit_fill_price == Decimal("98"),
          f"trigger={sd.stop_trigger_mid} fill={sd.exit_fill_price} net={sd.net_pnl_at_stop}")
except Exception as e:
    check("R02","end-to-end probe", False, f"{type(e).__name__}: {e}")

# ---------- F09 lexical consistency: parser vs all 3 schemas ----------
try:
    def walk_patterns(o, acc):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "pattern" and isinstance(v, str): acc.add(v)
                else: walk_patterns(v, acc)
        elif isinstance(o, list):
            for v in o: walk_patterns(v, acc)
    pats = {}
    for name in ["trade","batch","report"]:
        sch = json.load(open(f"{ROOT}/examples/schema/{name}.schema.json"))
        acc = set(); walk_patterns(sch, acc); pats[name] = acc
    allp = set()
    for v in pats.values(): allp |= v
    dec_pats = [p for p in allp if "0-9" in p and "eE" in p]
    check("F09","schemas share one decimal pattern", len(dec_pats)==1, f"patterns={dec_pats}")
    pat = dec_pats[0]
    samples = ["10"," 10 ","1e0001","1e001","1e01","1e0","1e10","007","+10","10\n","-0","0","0.5","-1.5e-3",
               "1e100","1e999","1e1000","1E5","1e+5","1e-5",".5","5.","1_000","١٠","1e","e5","--1","1.5.2",""]
    mism = []
    for s in samples:
        schema_ok = re.search(pat, s) is not None
        t = fla(); t["quantity"] = s
        try:
            parse_trade(t); parser_ok = True
        except Exception as e:
            parser_ok = False
            # parser may reject on bounds/value grounds beyond lexicon; classify lexical accept separately
            parser_ok = "not a decimal string" not in str(e) and "must be" not in str(e) and "§" not in str(e) and False
            # simpler: lexical accept iff error is not the lexical one
            parser_ok = "not a decimal string" not in str(e)
        if schema_ok != parser_ok:
            mism.append((s, schema_ok, parser_ok))
    check("F09","parser/schema lexical agreement on samples", not mism, f"mismatches={mism}")
    # specific report cases
    for s, want in [(" 10 ", False), ("1e0001", False), ("10\n", False), ("10", True), ("1e0", True)]:
        t = fla(); t["quantity"] = s
        try:
            parse_trade(t); got = True
        except Exception:
            got = False
        check("F09", f"quantity {s!r} -> {'accept' if want else 'reject'}", got == want, f"got={got}")
except Exception as e:
    check("F09","lexical probe", False, f"{type(e).__name__}: {e}")

# ---------- F13 rename-phase transaction ----------
try:
    from frictionledger.io import json_io
    import unittest.mock as mock
    with tempfile.TemporaryDirectory() as td:
        a = os.path.join(td,"a.json"); b = os.path.join(td,"b.csv")
        open(a,"w").write("OLD-A"); open(b,"w").write("OLD-B")
        real_replace = os.replace
        calls = {"n":0}
        def flaky(src, dst):
            calls["n"] += 1
            # fail on the second install rename (temps are .tmp-suffixed sources)
            if str(src).endswith(".tmp") and calls.get("installs",0) >= 1:
                raise OSError("injected rename failure")
            if str(src).endswith(".tmp"):
                calls["installs"] = calls.get("installs",0)+1
            return real_replace(src, dst)
        with mock.patch.object(json_io.os, "replace", flaky):
            try:
                json_io.atomic_write_many([(a,"NEW-A"),(b,"NEW-B")]); raised=False
            except OSError:
                raised=True
        leftovers = [f for f in os.listdir(td) if f not in ("a.json","b.csv")]
        ok = raised and open(a).read()=="OLD-A" and open(b).read()=="OLD-B" and not leftovers
        check("F13","rename failure rolls back old generation", ok,
              f"raised={raised} a={open(a).read()} b={open(b).read()} leftovers={leftovers}")
        # no pre-existing targets: failure leaves neither file
        c = os.path.join(td,"c.json"); d = os.path.join(td,"d.csv")
        calls.clear(); calls["n"] = 0
        with mock.patch.object(json_io.os, "replace", flaky):
            try:
                json_io.atomic_write_many([(c,"NEW-C"),(d,"NEW-D")]); raised=False
            except OSError:
                raised=True
        leftovers = [f for f in os.listdir(td) if f not in ("a.json","b.csv","c.json","d.csv")]
        ok = raised and not os.path.exists(c) and not os.path.exists(d) and not leftovers
        check("F13","rename failure with no prior targets leaves nothing", ok,
              f"raised={raised} c={os.path.exists(c)} d={os.path.exists(d)} leftovers={leftovers}")
except Exception as e:
    check("F13","rename probe", False, f"{type(e).__name__}: {e}")

# ---------- Validation identity-cache soundness ----------
try:
    import dataclasses
    tr = parse_trade(fla())
    calculate_trade(tr)  # warm cache
    bad = dataclasses.replace(tr, tick_size=Decimal("101"))
    try:
        calculate_trade(bad); check("CACHE","replaced trade revalidates (tick 101 rejected)", False, "accepted")
    except Exception as e:
        check("CACHE","replaced trade revalidates (tick 101 rejected)", True, str(e)[:100])
    # representation sensitivity: equal value, exponent below floor must reject
    t = fla(entry={"mid_price":"15"+"0"*58+"E-159","spread_bps":"0","slippage_bps":"0"})
    try:
        parse_trade(t); check("CACHE","exponent-floor representation rejected", False, "accepted")
    except Exception as e:
        check("CACHE","exponent-floor representation rejected", True, str(e)[:100])
    t = fla(entry={"mid_price":"1.5E-100","spread_bps":"0","slippage_bps":"0"}, exit={"mid_price":"1.5E-100","spread_bps":"0","slippage_bps":"0"})
    try:
        parse_trade(t); check("CACHE","equal value 1.5E-100 accepted", True, "")
    except Exception as e:
        check("CACHE","equal value 1.5E-100 accepted", False, str(e)[:100])
except Exception as e:
    check("CACHE","cache probe", False, f"{type(e).__name__}: {e}")

# ---------- friction_bps exactness ----------
try:
    r = calculate_trade(parse_trade(fla()))  # FL-A bps = 40 exactly
    check("BPS","FL-A bps exactly 40", Fraction(r.friction_bps) == 40, f"bps={r.friction_bps}")
    # non-terminating: friction 4.4 / (10003 * ...) shape -> use FL-E golden
    golden = json.load(open(f"{ROOT}/tests/golden/FL-E.json"))
    r = calculate_trade(parse_trade(golden["input"]))
    exact = Fraction(440000, 10003)
    err = abs(Fraction(r.friction_bps) - exact)
    check("BPS","FL-E bps correctly rounded (err<=1e-12)", err <= Fraction(1,10**12), f"bps={r.friction_bps} err={float(err):.2e}")
    # cross-scale bps: friction 3e117+0.01 over notional 1e120 -> bps = 30.000...e-? compute exact
    t = fla(quantity="1e40", multiplier="1e40",
            entry={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
            exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
            commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
            commission_exit=ZERO_COMM, tick_size="0")
    r = calculate_trade(parse_trade(t))
    exact = Fraction(r.total_friction) / (Fraction(10)**120) * 10000
    err = abs(Fraction(r.friction_bps) - exact)
    check("BPS","cross-scale bps within 1e-12", err <= Fraction(1,10**12), f"bps={r.friction_bps} err={float(err):.2e}")
except Exception as e:
    check("BPS","bps probe", False, f"{type(e).__name__}: {e}")

# ---------- Cross-scale: SHORT, stop, batch totals, sensitivity ----------
try:
    t = fla(side="SHORT", quantity="1e40", multiplier="1e40",
            entry={"mid_price":"2e40","spread_bps":"20","slippage_bps":"5"},
            exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
            commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
            commission_exit=ZERO_COMM, tick_size="1e30")
    r = calculate_trade(parse_trade(t))
    check("X1","SHORT cross-scale + tick conserves+reconciles", conserves(r) and reconcile(r),
          f"gross={r.gross_pnl} friction={r.total_friction}")
except Exception as e:
    check("X1","SHORT cross-scale", False, f"{type(e).__name__}: {e}")
try:
    t = fla(quantity="1e40", multiplier="1e40",
            entry={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
            exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
            commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
            commission_exit=ZERO_COMM, tick_size="1e30",
            stop={"loss_pct":"0.0000000000000000000000000000001","anchor":"ENTRY_FILL"})
    r = calculate_trade(parse_trade(t)); s = r.stop_ledger
    # stop net identity (§6.6): gross_at_stop = d*q*M*(trigger_mid - entry_mid);
    # net_at_stop = gross_at_stop - entry friction - stop exit friction. Fractions.
    qm = Fraction(10)**80
    gross_stop = qm * (Fraction(s.stop_trigger_mid) - Fraction(10)**40)
    entry_fric = sum((Fraction(c) for c in [r.entry_ledger.spread_cost, r.entry_ledger.slippage_cost,
                      r.entry_ledger.rounding_cost, r.entry_ledger.commission]), Fraction(0))
    exit_fric = sum((Fraction(c) for c in [s.exit_spread_cost, s.exit_slippage_cost,
                     s.exit_rounding_cost, s.exit_commission]), Fraction(0))
    stop_ok = Fraction(s.net_pnl_at_stop) == gross_stop - entry_fric - exit_fric
    check("X2","stop cross-scale net identity exact", stop_ok and reconcile(r),
          f"anchor={s.anchor_price} trigger={s.stop_trigger_mid} net_at_stop={s.net_pnl_at_stop}")
except Exception as e:
    check("X2","stop cross-scale", False, f"{type(e).__name__}: {e}")
try:
    big = parse_trade(fla(trade_id="BIG", quantity="1e40", multiplier="1e40",
        entry={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="0"))
    small = parse_trade(fla(trade_id="SMALL"))
    rep = core_batch([big, small])
    tot = rep.totals
    rows_fric = sum((Fraction(r.total_friction) for r in rep.rows), Fraction(0))
    ok = (Fraction(tot.total_friction) == rows_fric
          and Fraction(tot.gross_pnl) - Fraction(tot.net_pnl) == Fraction(tot.total_friction))
    check("X3","batch totals cross-scale exact", ok, f"totals_friction={tot.total_friction} rows_sum={rows_fric}")
except Exception as e:
    check("X3","batch totals", False, f"{type(e).__name__}: {e}")
try:
    from frictionledger.core.sensitivity import sensitivity_matrix
    tr = parse_trade(fla(quantity="1e40", multiplier="1e40",
        entry={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        exit={"mid_price":"1e40","spread_bps":"20","slippage_bps":"5"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="0"))
    m = sensitivity_matrix(tr, ["20","30"], ["5"])
    ok = all(Fraction(c.gross_pnl) - Fraction(c.net_pnl) == Fraction(c.total_friction) for c in m.cells)
    # cell (20,5) must equal the direct trade friction 3e117+0.01
    c0 = m.cell_at(Decimal("20"), Decimal("5"))
    ok = ok and Fraction(c0.total_friction) == Fraction(3)*10**117 + Fraction(1,100)
    check("X4","sensitivity cross-scale conserves, cell exact", ok, f"cells={len(m.cells)} cell20_5={c0.total_friction}")
except Exception as e:
    check("X4","sensitivity cross-scale", False, f"{type(e).__name__}: {e}")

# ---------- Oracle field equality on extreme shapes ----------
try:
    from tests.oracle import parity_lib
    shapes = []
    shapes.append(fla(quantity="1e40", multiplier="1e40",
        entry={"mid_price":"1e40","spread_bps":"0","slippage_bps":"0"},
        exit={"mid_price":"2e40","spread_bps":"0","slippage_bps":"0"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="0"))
    shapes.append(fla(quantity="1e50", multiplier="1e50",
        entry={"mid_price":"1e50","spread_bps":"20","slippage_bps":"5"},
        exit={"mid_price":"1e50","spread_bps":"20","slippage_bps":"5"},
        commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="1e40", side="SHORT",
        stop={"loss_pct":"0.5","anchor":"ENTRY_FILL"}))
    shapes.append(fla(quantity="1e-50", multiplier="1e-50",
        entry={"mid_price":"1e-50","spread_bps":"20","slippage_bps":"5"},
        exit={"mid_price":"2e-50","spread_bps":"20","slippage_bps":"5"},
        commission_entry={"fixed_per_order":"1e-30","per_unit":"0","notional_rate":"0","minimum":"0"},
        commission_exit=ZERO_COMM, tick_size="1e-60"))
    allok = True; details = []
    for i, s in enumerate(shapes):
        errs, worst = parity_lib.compare_case(s)
        details.append(f"shape{i}: {errs[:2] if errs else 'exact'} worst={worst}")
        if errs: allok = False
    check("ORACLE","extreme shapes match Fraction Oracle", allok, "; ".join(details))
except Exception as e:
    check("ORACLE","oracle probe", False, f"{type(e).__name__}: {e}")

# ---------- CLI internal-error structured (monkeypatched) ----------
try:
    from frictionledger import cli
    import unittest.mock as mock
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td,"t.json"); json.dump(fla(), open(p,"w"))
        out = []
        with mock.patch("frictionledger.cli.calculate_batch", side_effect=RuntimeError("boom-internal")):
            rc = cli.main(["calculate", p])
        check("CLI","internal error structured exit 2", rc == 2, f"rc={rc}")
except Exception as e:
    check("CLI","internal error probe", False, f"{type(e).__name__}: {e}")

print()
fails = [(f,n) for f,n,ok in RESULTS if not ok]
print(f"TOTAL {len(RESULTS)} checks, PASS {len(RESULTS)-len(fails)}, FAIL {len(fails)}: {fails}")
sys.exit(0 if not fails else 1)
