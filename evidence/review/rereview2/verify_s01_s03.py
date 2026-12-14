"""Independent verification of Codex rereview2 findings S01/S02/S03."""
import json, sys, os, tempfile
from fractions import Fraction
from unittest import mock
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger/src")
sys.path.insert(0, "/home/hatch/workspace/p050-establishment/P050-FrictionLedger")

from frictionledger.validation import parse_trade
from frictionledger.core import ledger
from frictionledger.io import json_io

ROOT = "/home/hatch/workspace/p050-establishment/P050-FrictionLedger"

def r01_shape(k):
    t = json.load(open(f"{ROOT}/examples/FL-A.json"))
    e = f"1e{k}"
    t.update(quantity=e, multiplier=e,
             entry={"mid_price":e,"spread_bps":"20","slippage_bps":"5"},
             exit={"mid_price":e,"spread_bps":"20","slippage_bps":"5"},
             commission_entry={"fixed_per_order":"0.01","per_unit":"0","notional_rate":"0","minimum":"0"},
             commission_exit={"fixed_per_order":"0","per_unit":"0","notional_rate":"0","minimum":"0"},
             tick_size="0")
    return t

print("=== S01: forced underprecision (trade_required_precision -> 28) ===")
for k in (15, 40):
    t = r01_shape(k)
    with mock.patch.object(ledger, "trade_required_precision", return_value=28):
        try:
            rep = ledger.calculate_batch([parse_trade(t)])
            r = rep.rows[0]
            comps = [r.entry_ledger.spread_cost, r.entry_ledger.slippage_cost, r.entry_ledger.rounding_cost,
                     r.entry_ledger.commission, r.exit_ledger.spread_cost, r.exit_ledger.slippage_cost,
                     r.exit_ledger.rounding_cost, r.exit_ledger.commission]
            exact_sum = sum((Fraction(c) for c in comps), Fraction(0))
            lost = exact_sum != Fraction(r.total_friction)
            print(f"k={k}: accepted; friction={r.total_friction}; exact component sum differs: {lost} "
                  f"(diff={exact_sum - Fraction(r.total_friction)}); summary claims verified: {'verified exactly' in rep.validation_summary}")
        except RuntimeError as e:
            print(f"k={k}: RuntimeError (guard caught it): {e}")

print()
print("=== S01 counterfactual: guard span derived from components directly ===")
# At k=40 under prec=28, would span_precision(components) catch the loss?
from frictionledger.core.prices import span_precision, precision_context
t = r01_shape(40)
with mock.patch.object(ledger, "trade_required_precision", return_value=28):
    try:
        r = ledger.calculate_trade(parse_trade(t))
        comps = [r.entry_ledger.spread_cost, r.entry_ledger.slippage_cost, r.entry_ledger.rounding_cost,
                 r.entry_ledger.commission, r.exit_ledger.spread_cost, r.exit_ledger.slippage_cost,
                 r.exit_ledger.rounding_cost, r.exit_ledger.commission]
        sp = span_precision(comps)
        with precision_context(sp):
            s = sum(comps[1:], comps[0])
        print(f"component-derived span={sp}; sum==friction at that span: {s == r.total_friction} "
              f"(False means an independent-span guard would catch it)")
    except RuntimeError as e:
        print(f"calculate_trade raised: {e}")

print()
print("=== S02: rollback restoration failure is silent (real fs) ===")
with tempfile.TemporaryDirectory() as td:
    a = os.path.join(td, "a.json"); b = os.path.join(td, "b.csv")
    open(a, "w").write("OLD-A"); open(b, "w").write("OLD-B")
    real_replace = os.replace
    state = {"installs": 0}
    def flaky(src, dst):
        src_s, dst_s = str(src), str(dst)
        if src_s.endswith(".tmp"):
            state["installs"] += 1
            if state["installs"] == 2:
                raise OSError("injected install failure")
        if src_s.endswith(".bak") and dst_s == b:
            raise OSError("injected restore failure")
        return real_replace(src, dst)
    with mock.patch.object(json_io.os, "replace", flaky):
        try:
            json_io.atomic_write_many([(a, "NEW-A"), (b, "NEW-B")])
            print("no exception raised")
        except OSError as e:
            print(f"caller saw: {e}")
    print(f"a={open(a).read() if os.path.exists(a) else 'MISSING'} b={open(b).read() if os.path.exists(b) else 'MISSING'} "
          f"dir={sorted(os.listdir(td))}")

print()
print("=== S03: backup cleanup failure is silent (real fs) ===")
with tempfile.TemporaryDirectory() as td:
    a = os.path.join(td, "a.json"); b = os.path.join(td, "b.csv")
    open(a, "w").write("OLD-A"); open(b, "w").write("OLD-B")
    real_unlink = os.unlink
    real_replace = os.replace
    st = {"installs": 0}
    def counting_replace(src, dst):
        if str(src).endswith(".tmp"):
            st["installs"] += 1
        return real_replace(src, dst)
    def flaky_unlink(path, *args, **kw):
        # fail only the post-install cleanup unlink of b's backup
        if str(path).endswith(".bak") and "b.csv" in str(path) and st["installs"] >= 2:
            raise OSError("injected cleanup failure")
        return real_unlink(path, *args, **kw)
    with mock.patch.object(json_io.os, "replace", counting_replace), \
         mock.patch.object(json_io.os, "unlink", flaky_unlink):
        try:
            json_io.atomic_write_many([(a, "NEW-A"), (b, "NEW-B")])
            print("returned successfully (no warning surfaced)")
        except OSError as e:
            print(f"caller saw: {e}")
    print(f"a={open(a).read()} b={open(b).read()} dir={sorted(os.listdir(td))}")
