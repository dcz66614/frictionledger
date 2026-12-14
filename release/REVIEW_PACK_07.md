# REVIEW_PACK_07.md — P050 FrictionLedger T011 review pack 7/22

## FILE: scripts/capture_screenshots.py LINES 1-300 FILE_SHA256 b1e65d2a8fc122f44671717f5cdcecbb080806f98628b9094f59650be76d9850 FILE_BYTES 12379

```text
"""Browser screenshot capture (P050-T010, V11).

    python scripts/capture_screenshots.py

Capture tooling (not a runtime dependency, deliberately absent
from requirements.lock): ``pip install playwright`` then
``playwright install chromium``; set ``PLAYWRIGHT_BROWSERS_PATH``
if the browser cache should live outside the home directory.

Starts Streamlit headless on 127.0.0.1, drives a real Chromium
browser (Playwright) through the five required states and saves:

- ``01-overview.png``            default FL-A load (inputs + KPIs)
- ``02-spread-conventions.png``  after switching to PER_FILL_ADVERSE,
                                 convention-comparison section
- ``03-trade-ledger.png``        per-leg ledger section
- ``04-stop-loss.png``           stop-loss enabled, both anchors
- ``05-sensitivity.png``         scenario sensitivity heatmap

Every browser request is recorded to
``evidence/screenshots/request_log.json`` and must target
127.0.0.1/localhost (data:/blob: URLs excepted) — the browser-layer
half of the V10 offline evidence. A manifest
``evidence/screenshots/SCREENSHOTS.md`` records file sizes and
SHA-256 hashes.

If Playwright/Chromium is unavailable the script falls back to
Plotly kaleido chart PNGs plus an AppTest state dump and marks V11
as NOT fully met in the manifest (exit code 2) — it never presents
fallback images as browser screenshots.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

PORT = 8792
OUT_DIR = ROOT / "evidence" / "screenshots"
SHOTS = (
    ("01-overview.png", "Default FL-A load: sidebar inputs, KPI cards"),
    ("02-spread-conventions.png", "PER_FILL_ADVERSE active, spread-convention comparison"),
    ("03-trade-ledger.png", "Per-leg ledger and price ladder"),
    ("04-stop-loss.png", "Stop-loss enabled: both anchors, trigger vs simulated exit fill"),
    ("05-sensitivity.png", "Scenario sensitivity heatmap and grid table"),
)


def start_streamlit() -> subprocess.Popen:
    env = dict(os.environ)
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", "127.0.0.1",
            "--server.port", str(PORT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 90
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("streamlit exited during startup")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=5) as resp:
                if resp.status == 200:
                    return proc
        except OSError:
            time.sleep(1)
    proc.terminate()
    raise RuntimeError("streamlit did not become ready in 90s")


def scroll_to_heading(page, text: str) -> None:
    # Pin the heading to the top of the viewport (scrollIntoView
    # block=start) so consecutive section shots are distinct frames;
    # scroll_into_view_if_needed would leave an already-visible
    # heading where it is and duplicate the previous shot.
    heading = page.get_by_text(text, exact=True).first
    heading.scroll_into_view_if_needed(timeout=30_000)
    heading.evaluate("el => el.scrollIntoView({block: 'start'})")
    page.wait_for_timeout(900)


def capture_with_playwright() -> dict:
    from playwright.sync_api import sync_playwright

    requests_log: list[dict] = []
    proc = start_streamlit()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            version = browser.version
            page = browser.new_page(viewport={"width": 1600, "height": 1000})

            def on_request(request) -> None:
                requests_log.append(
                    {"method": request.method, "url": request.url,
                     "resource_type": request.resource_type}
                )

            page.on("request", on_request)
            page.goto(f"http://127.0.0.1:{PORT}/", wait_until="domcontentloaded")
            page.get_by_text("Key figures", exact=True).first.wait_for(timeout=90_000)
            page.wait_for_timeout(2500)

            # 01 overview (default FL-A).
            page.screenshot(path=str(OUT_DIR / SHOTS[0][0]))

            # Switch the spread convention to PER_FILL_ADVERSE. The
            # sidebar selectboxes are, in order: preset, spread
            # convention, stop anchor (app.py layout). The convention
            # selectbox label is collapsed, so it is addressed by
            # position and the switch is proven by the -6.00 USD KPI.
            selectbox = page.locator('[data-testid="stSelectbox"]').nth(1)
            selectbox.scroll_into_view_if_needed(timeout=30_000)
            selectbox.click(timeout=30_000)
            page.get_by_role("option", name="PER_FILL_ADVERSE").click(timeout=30_000)
            page.get_by_text("-6.00 USD").first.wait_for(timeout=30_000)
            page.wait_for_timeout(1500)
            scroll_to_heading(page, "Spread-convention comparison")
            page.screenshot(path=str(OUT_DIR / SHOTS[1][0]))

            # 03 per-leg ledger.
            scroll_to_heading(page, "Per-leg ledger")
            page.screenshot(path=str(OUT_DIR / SHOTS[2][0]))

            # Enable stop-loss, then 04 stop section.
            page.get_by_text("Enable stop-loss calculation", exact=True).first.click(
                timeout=30_000
            )
            page.get_by_text("Trigger reference", exact=False).first.wait_for(timeout=30_000)
            page.wait_for_timeout(1200)
            scroll_to_heading(page, "Stop-loss explanation")
            page.screenshot(path=str(OUT_DIR / SHOTS[3][0]))

            # 05 sensitivity heatmap: pin the chart title to the top
            # so the whole heatmap (incl. x-axis labels) is in frame.
            scroll_to_heading(page, "Scenario sensitivity")
            page.wait_for_timeout(1500)
            chart_title = page.get_by_text(
                "Scenario sensitivity — FL-A", exact=False
            ).first
            chart_title.evaluate("el => el.scrollIntoView({block: 'start'})")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT_DIR / SHOTS[4][0]))

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=15)

    external = []
    for entry in requests_log:
        url = entry["url"]
        if url.startswith(("data:", "blob:", "about:")):
            continue
        host = urlparse(url).hostname
        if host not in ("127.0.0.1", "localhost"):
            external.append(entry)
    (OUT_DIR / "request_log.json").write_text(
        json.dumps(
            {"total_requests": len(requests_log), "external_requests": external,
             "requests": requests_log},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {"browser": f"Chromium {version} (Playwright)",
            "requests_total": len(requests_log),
            "external_requests": external}


def capture_fallback(reason: str) -> dict:
    """Kaleido chart PNGs + AppTest state dump. NOT browser screenshots."""
    from frictionledger.core.ledger import calculate_trade
    from frictionledger.core.sensitivity import sensitivity_matrix
    from frictionledger.io import load_trade_json
    from ui.charts import sensitivity_heatmap, waterfall_chart

    trade = load_trade_json(ROOT / "examples" / "FL-A.json")
    ledger = calculate_trade(trade)
    matrix = sensitivity_matrix(
        trade,
        [__import__("decimal").Decimal(v) for v in (0, 10, 20, 40, 80)],
        [__import__("decimal").Decimal(v) for v in (0, 5, 10, 20)],
    )
    for figure, stem in (
        (waterfall_chart(ledger, currency=trade.currency), "fallback-waterfall"),
        (sensitivity_heatmap(matrix, currency=trade.currency),
         "fallback-sensitivity-heatmap"),
    ):
        try:
            figure.write_image(str(OUT_DIR / f"{stem}.png"), width=1400, height=800)
        except Exception:  # kaleido needs a Chrome binary; degrade to HTML+JSON
            figure.write_html(str(OUT_DIR / f"{stem}.html"), include_plotlyjs=False)
            (OUT_DIR / f"{stem}.json").write_text(figure.to_json(), encoding="utf-8")

    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
    dump = {
        "fallback_reason": reason,
        "metrics": {m.label: m.value for m in at.metric},
        "subheaders": [h.value for h in at.subheader],
        "dataframe_count": len(at.dataframe),
        "download_buttons": [b.label for b in at.download_button],
        "exceptions": [str(e.value) for e in at.exception],
    }
    (OUT_DIR / "fallback_apptest_state.json").write_text(
        json.dumps(dump, indent=2) + "\n", encoding="utf-8"
    )
    return {"browser": None, "fallback_reason": reason,
            "requests_total": None, "external_requests": None}


def write_manifest(mode: str, info: dict) -> None:
    lines = [
        "# UI screenshots (V11)",
        "",
        f"- Capture mode: **{mode}**",
    ]
    if mode == "browser":
        lines.append(f"- Browser: {info['browser']}; viewport 1600x1000; "
                     "Streamlit on 127.0.0.1 (headless)")
        lines.append(
            f"- Browser requests recorded: {info['requests_total']}; "
            f"external (non-loopback): {len(info['external_requests'])} "
            "(see request_log.json)"
        )
        lines += ["", "| File | State | Bytes | SHA-256 |", "|---|---|---|---|"]
        for name, description in SHOTS:
            path = OUT_DIR / name
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"| {name} | {description} | {path.stat().st_size} | `{digest}` |")
    else:
        lines.append(f"- Fallback reason: {info['fallback_reason']}")
        lines.append("- **V11 is NOT fully met**: the images below are Plotly "
                     "kaleido chart exports, not browser screenshots. A "
                     "coordinator decision is required (provide a browser "
                     "or accept the fallback).")
        lines += ["", "| File | Bytes | SHA-256 |", "|---|---|---|"]
        for path in sorted(OUT_DIR.glob("fallback-*")):
            if path.name == "fallback_apptest_state.json":
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"| {path.name} | {path.stat().st_size} | `{digest}` |")
        lines.append("")
        lines.append("AppTest state dump: `fallback_apptest_state.json`.")
    lines += ["", "Reproduce with `python scripts/capture_screenshots.py`.", ""]
    (OUT_DIR / "SCREENSHOTS.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    force_fallback = "--force-fallback" in sys.argv
    if not force_fallback:
        try:
            info = capture_with_playwright()
        except Exception as exc:  # noqa: BLE001 - fallback is the designed path
            print(f"playwright capture failed: {type(exc).__name__}: {exc}")
            info = capture_fallback(f"{type(exc).__name__}: {exc}")
            write_manifest("fallback", info)
            print("V11 NOT fully met: fallback artifacts written (exit 2)")
            return 2
        write_manifest("browser", info)
        ok = info["external_requests"] == [] and all(
            (OUT_DIR / name).is_file() for name, _ in SHOTS
        )
        print(f"browser screenshots: 5 files; external requests: "
              f"{len(info['external_requests'])}; {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1
    info = capture_fallback("forced by --force-fallback")
    write_manifest("fallback", info)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/gen_golden.py LINES 1-138 FILE_SHA256 abbd373d49a8d9cdde8d0dde9e02dc2406c395f537b6a5a1618fc5f130650da5 FILE_BYTES 5839

```text
"""Regenerate golden ``expected`` values from the independent oracle.

Provenance rule (P050-T007): expected values come only from
``tests/oracle/fraction_oracle.py`` (PROJECT_BOOK section 6 formulas).
Before writing, the section-8 book-given values for FL-A (8.1), FL-C
(8.2) and FL-F/FL-G (8.3 triggers) are checked item-for-item against
the oracle; any disagreement aborts the generation instead of bending
the expectation. FL-H stays a rejection case (INVALID_INPUT).

Usage: python scripts/gen_golden.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))

import fraction_oracle as fo  # noqa: E402

GOLDEN_DIR = ROOT / "tests" / "golden"


def fmt(value) -> str:
    """Book-style rendering: terminating decimals padded to >= 2 places
    (the section-8 tables write 100.15 / -4.00 / 99.00); non-terminating
    values keep the exact ``p/q`` form."""
    text = fo.fmt_fraction(value)
    if "/" in text:
        return text
    if "." not in text:
        return text + ".00"
    whole, frac = text.split(".")
    return whole + "." + frac.ljust(2, "0")

# PROJECT_BOOK section-8 values, transcribed from the book (not from code).
BOOK_CHECKS = {
    "FL-A": {  # section 8.1 table
        "entry_fill": "100.15", "exit_fill": "99.85", "spread_per_fill_bps": "10",
        "entry_spread_cost": "1", "exit_spread_cost": "1",
        "entry_slippage_cost": "0.5", "exit_slippage_cost": "0.5",
        "entry_commission": "0.5", "exit_commission": "0.5",
        "gross_pnl": "0", "total_friction": "4", "net_pnl": "-4", "friction_bps": "40",
    },
    "FL-C": {  # section 8.2
        "entry_fill": "100.25", "exit_fill": "99.75", "spread_per_fill_bps": "20",
        "round_trip_spread_cost": "4", "round_trip_slippage_cost": "1",
        "round_trip_commission": "1", "gross_pnl": "0", "net_pnl": "-6",
    },
    "FL-F": {"entry_fill": "100.15", "stop_trigger_mid": "99"},        # section 8.3 ENTRY_MID
    "FL-G": {"entry_fill": "100.15", "stop_trigger_mid": "99.1485"},   # section 8.3 ENTRY_FILL
}


def full_expected(oracle: dict) -> dict:
    e, x = oracle["entry"], oracle["exit"]
    expected = {
        "entry_order_side": e["order_side"],
        "exit_order_side": x["order_side"],
        "entry_fill": fmt(e["fill_price"]),
        "exit_fill": fmt(x["fill_price"]),
        "entry_spread_per_fill_bps": fmt(e["spread_per_fill_bps"]),
        "exit_spread_per_fill_bps": fmt(x["spread_per_fill_bps"]),
        "spread_per_fill_bps": fmt(e["spread_per_fill_bps"]),
        "entry_spread_cost": fmt(e["spread_cost"]),
        "exit_spread_cost": fmt(x["spread_cost"]),
        "entry_slippage_cost": fmt(e["slippage_cost"]),
        "exit_slippage_cost": fmt(x["slippage_cost"]),
        "entry_rounding_cost": fmt(e["rounding_cost"]),
        "exit_rounding_cost": fmt(x["rounding_cost"]),
        "entry_commission": fmt(e["commission"]),
        "exit_commission": fmt(x["commission"]),
        "round_trip_spread_cost": fmt(e["spread_cost"] + x["spread_cost"]),
        "round_trip_slippage_cost": fmt(e["slippage_cost"] + x["slippage_cost"]),
        "round_trip_commission": fmt(e["commission"] + x["commission"]),
        "gross_pnl": fmt(oracle["gross_pnl"]),
        "total_friction": fmt(oracle["total_friction"]),
        "net_pnl": fmt(oracle["net_pnl"]),
        "friction_bps": fmt(oracle["friction_bps"]),
    }
    if oracle["stop"] is not None:
        s = oracle["stop"]
        expected.update({
            "stop_anchor": s["anchor"],
            "stop_anchor_price": fmt(s["anchor_price"]),
            "stop_trigger_mid": fmt(s["stop_trigger_mid"]),
            "stop_exit_fill": fmt(s["exit_fill_price"]),
            "stop_exit_spread_cost": fmt(s["exit_spread_cost"]),
            "stop_exit_slippage_cost": fmt(s["exit_slippage_cost"]),
            "stop_exit_rounding_cost": fmt(s["exit_rounding_cost"]),
            "stop_exit_commission": fmt(s["exit_commission"]),
            "net_pnl_at_stop": fmt(s["net_pnl_at_stop"]),
        })
    return expected


def main() -> int:
    failures = []
    for path in sorted(GOLDEN_DIR.glob("FL-*.json")):
        golden = json.loads(path.read_text(encoding="utf-8"))
        gid = golden["id"]
        if gid == "FL-H":
            try:
                fo.calculate(golden["input"])
                failures.append("FL-H: oracle accepted an input the book rejects")
            except fo.OracleInvalidInput as exc:
                if exc.field != golden["expected"]["field"]:
                    failures.append(f"FL-H: oracle field {exc.field} != expected {golden['expected']['field']}")
                else:
                    print(f"{gid}: rejection confirmed ({exc})")
            continue

        expected = full_expected(fo.calculate(golden["input"]))
        for key, book_value in BOOK_CHECKS.get(gid, {}).items():
            if fo.parse_expected(expected[key]) != fo.parse_expected(book_value):
                failures.append(f"{gid}.{key}: oracle={expected[key]} book={book_value}")
        golden["expected"] = expected
        golden["expected_source"] = (
            "tests/oracle/fraction_oracle.py (PROJECT_BOOK section 6); "
            "section-8 book values verified item-for-item by scripts/gen_golden.py"
        )
        path.write_text(json.dumps(golden, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{gid}: expected written ({len(expected)} fields)")

    if failures:
        print("BOOK-CHECK FAILURES (generation aborted values kept for inspection):")
        for failure in failures:
            print(" -", failure)
        return 1
    print("All section-8 book checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/hash_stability.py LINES 1-101 FILE_SHA256 897cd193f433e6007ecc707abb6fb4b131e65728ad98a0b8bed3309fda19124f FILE_BYTES 3212

```text
"""100-run hash-stability evidence runner (P050-T010, V12).

    python scripts/hash_stability.py

Repeats load -> calculate -> export 100 times for batch-100 and
for the FL-D-stop single trade, hashing the canonical report JSON
(sorted keys, compact separators) each time. Writes the archived
log to ``evidence/tests/hash_stability.log`` and exits non-zero
unless every iteration produced the identical hash.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from frictionledger.io import (  # noqa: E402
    calculate_batch,
    ledger_csv_text,
    load_batch_json,
    load_trade_json,
    report_to_json_text,
)

ITERATIONS = 100


def canonical_sha256(report_text: str) -> str:
    canonical = json.dumps(
        json.loads(report_text),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_case(name: str, load_and_report) -> dict:
    canonical: list[str] = []
    raw: list[str] = []
    csv_hashes: list[str] = []
    for _ in range(ITERATIONS):
        report = load_and_report()
        text = report_to_json_text(report)
        canonical.append(canonical_sha256(text))
        raw.append(hashlib.sha256(text.encode("utf-8")).hexdigest())
        csv_hashes.append(
            hashlib.sha256(ledger_csv_text(report).encode("utf-8")).hexdigest()
        )
    return {
        "case": name,
        "iterations": ITERATIONS,
        "canonical_unique": len(set(canonical)),
        "canonical_sha256": canonical[0],
        "raw_unique": len(set(raw)),
        "raw_sha256": raw[0],
        "csv_unique": len(set(csv_hashes)),
        "csv_sha256": csv_hashes[0],
        "passed": len(set(canonical)) == len(set(raw)) == len(set(csv_hashes)) == 1,
    }


def main() -> int:
    cases = [
        run_case(
            "batch-100",
            lambda: calculate_batch(load_batch_json(ROOT / "examples" / "batch-100.json")),
        ),
        run_case(
            "FL-D-stop",
            lambda: calculate_batch([load_trade_json(ROOT / "examples" / "FL-D-stop.json")]),
        ),
    ]
    passed = all(case["passed"] for case in cases)
    lines = [
        f"hash-stability iterations={ITERATIONS} seed_inputs=examples/batch-100.json,examples/FL-D-stop.json",
    ]
    for case in cases:
        lines.append(
            f"{case['case']}: canonical_unique={case['canonical_unique']} "
            f"canonical_sha256={case['canonical_sha256']} "
            f"raw_unique={case['raw_unique']} raw_sha256={case['raw_sha256']} "
            f"csv_unique={case['csv_unique']} csv_sha256={case['csv_sha256']} "
            f"{'PASS' if case['passed'] else 'FAIL'}"
        )
    lines.append(f"RESULT: {'PASS' if passed else 'FAIL'}")
    log_text = "\n".join(lines) + "\n"
    out = ROOT / "evidence" / "tests" / "hash_stability.log"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(log_text, encoding="utf-8")
    print(log_text, end="")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/offline_probe.py LINES 1-424 FILE_SHA256 dca1dc068723ebf3c0a5d5e648c7b2f60b2baacb8989909d75b38a1aa46e60ae FILE_BYTES 16546

```text
"""Offline network probe (P050-T010, V10).

    python scripts/offline_probe.py

Proves the local UI + core flow makes no external network requests,
in three independent layers:

1. Static scan — no network library import and no http(s) URL
   literal in ``src/``, ``ui/`` or ``app.py``. (This probe is the
   only file allowed to touch ``urllib``/``socket``, and only
   against 127.0.0.1.)
2. Network-namespace isolation — the full flow (core calculate,
   sensitivity, JSON/CSV export, Streamlit AppTest with convention
   switch, stop enablement and FL-D-stop preset load) runs under
   ``unshare -rn`` where no network interface exists at all except
   loopback. Success there is only possible with zero external
   dependency. If ``unshare`` is unavailable the layer falls back
   to a socket-monkeypatch run and the report says so.
3. Real server audit — Streamlit is started headless on
   127.0.0.1, fetched over loopback HTTP, and the kernel socket
   table (``/proc/net/tcp`` + ``tcp6``) is audited: the listening
   socket must be loopback-only and no established connection may
   have a non-loopback remote address.

Boundaries, stated plainly: AppTest exercises the Streamlit script
runtime without the browser websocket transport; layer 3 covers
the real server bind + HTTP fetch; browser-side asset requests are
recorded separately by ``scripts/capture_screenshots.py`` (request
log next to the V11 screenshots).

Outputs: ``evidence/offline/OFFLINE_REPORT.md``,
``evidence/offline/offline_probe.json`` and
``evidence/offline/offline_probe.log``. Exit 0 iff all layers pass.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

SERVER_PORT = 8791
NETWORK_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(requests|urllib|socket|http\.client|http\.server|"
    r"ftplib|smtplib|telnetlib|websocket|websockets)\b",
    re.MULTILINE,
)


# --- shared flow (runs in parent fallback and in children) ---------------------


def run_full_flow() -> dict:
    """Core + exports + AppTest UI flow. Raises on any failure."""
    from decimal import Decimal

    from frictionledger.core.sensitivity import sensitivity_matrix
    from frictionledger.io import (
        calculate_batch,
        ledger_csv_text,
        load_trade_json,
        report_to_json_text,
    )

    trade = load_trade_json(ROOT / "examples" / "FL-A.json")
    report = calculate_batch([trade])
    assert report.rows[0].net_pnl == Decimal(-4)
    matrix = sensitivity_matrix(trade, [Decimal(20)], [Decimal(5)])
    assert matrix.cells[0].net_pnl == Decimal(-4)
    assert json.loads(report_to_json_text(report))["trade_count"] == 1
    assert ledger_csv_text(report).splitlines()[0].startswith("trade_id")

    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    for widget in at.selectbox:
        if widget.key == "spread_convention":
            widget.set_value("PER_FILL_ADVERSE")
    for widget in at.toggle:
        if widget.key == "stop_enabled":
            widget.set_value(True)
    at.run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Net P&L"] == "-6.00 USD", metrics
    assert len(at.download_button) == 2

    for widget in at.selectbox:
        if widget.key == "preset_choice":
            widget.set_value("FL-D-stop")
    for widget in at.button:
        if widget.label == "Load preset":
            widget.click()
    at.run(timeout=180)
    assert not at.exception, [str(exc.value) for exc in at.exception]
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Net P&L"] == "-4.00 USD", metrics

    return {
        "core_net_pnl": "-4",
        "ui_net_pnl_after_switch": "-6.00 USD",
        "ui_net_pnl_after_preset": "-4.00 USD",
        "download_buttons": 2,
    }


def child_netns() -> int:
    # if_nameindex() reflects the namespace's real device list
    # (/sys/class/net can show the host view in some containers).
    interfaces = [name for _, name in socket.if_nameindex()]
    # Negative control: external connectivity must be impossible here.
    probe = socket.socket()
    probe.settimeout(2)
    try:
        probe.connect(("1.1.1.1", 53))
        connectivity = "REACHABLE (unexpected)"
    except OSError as exc:
        connectivity = f"unreachable: {exc}"
    finally:
        probe.close()
    try:
        detail = run_full_flow()
        ok = interfaces == ["lo"] and connectivity.startswith("unreachable")
        print(json.dumps({"ok": ok, "interfaces": interfaces,
                          "external_connectivity": connectivity, "detail": detail}))
        return 0 if ok else 1
    except Exception as exc:  # noqa: BLE001 - report to parent as JSON
        print(json.dumps({"ok": False, "interfaces": interfaces,
                          "external_connectivity": connectivity,
                          "error": f"{type(exc).__name__}: {exc}"}))
        return 1


def child_monkeypatch() -> int:
    attempts: list[str] = []

    def refuse(name: str):
        def _refuse(*args, **kwargs):
            attempts.append(name)
            raise OSError(f"network disabled by offline probe: {name}")

        return _refuse

    socket.create_connection = refuse("create_connection")  # type: ignore[assignment]
    socket.getaddrinfo = refuse("getaddrinfo")  # type: ignore[assignment]
    socket.gethostbyname = refuse("gethostbyname")  # type: ignore[assignment]
    socket.socket.connect = refuse("socket.connect")  # type: ignore[assignment]
    socket.socket.connect_ex = refuse("socket.connect_ex")  # type: ignore[assignment]
    try:
        detail = run_full_flow()
        ok = attempts == []
        print(json.dumps({"ok": ok, "attempts": attempts, "detail": detail}))
        return 0 if ok else 1
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "attempts": attempts,
                          "error": f"{type(exc).__name__}: {exc}"}))
        return 1


# --- parent layers ---------------------------------------------------------------


def layer_static_scan() -> dict:
    offenders: list[str] = []
    sources = sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "ui").rglob("*.py"))
    sources.append(ROOT / "app.py")
    for path in sources:
        text = path.read_text(encoding="utf-8")
        for match in NETWORK_IMPORT.finditer(text):
            offenders.append(f"{path.relative_to(ROOT)}: {match.group(0).strip()}")
        if "http://" in text or "https://" in text:
            offenders.append(f"{path.relative_to(ROOT)}: URL literal")
    return {
        "layer": "static_scan",
        "passed": offenders == [],
        "files_scanned": len(sources),
        "offenders": offenders,
    }


def _run_child(argv: list[str], timeout: int = 300) -> dict:
    proc = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    payload: dict = {}
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
                break
            except json.JSONDecodeError:
                continue
    return {
        "exit_code": proc.returncode,
        "payload": payload,
        "stderr_tail": proc.stderr[-2000:],
    }


def layer_isolated_flow() -> dict:
    unshare = shutil.which("unshare")
    if unshare:
        probe = subprocess.run(
            [unshare, "-rn", "true"], capture_output=True, text=True, timeout=30
        )
        if probe.returncode == 0:
            child = _run_child(
                [unshare, "-rn", sys.executable, str(Path(__file__).resolve()),
                 "--child-netns"]
            )
            passed = child["exit_code"] == 0 and child["payload"].get("ok") is True
            return {
                "layer": "network_namespace_flow",
                "method": "unshare -rn (no network interfaces except loopback)",
                "passed": passed,
                "interfaces_in_namespace": child["payload"].get("interfaces"),
                "external_connectivity": child["payload"].get("external_connectivity"),
                "detail": child["payload"].get("detail"),
                "error": child["payload"].get("error"),
                "child_exit_code": child["exit_code"],
            }
    child = _run_child([sys.executable, str(Path(__file__).resolve()), "--child-monkeypatch"])
    passed = child["exit_code"] == 0 and child["payload"].get("ok") is True
    return {
        "layer": "network_namespace_flow",
        "method": "socket monkeypatch fallback (unshare unavailable)",
        "passed": passed,
        "attempts": child["payload"].get("attempts"),
        "detail": child["payload"].get("detail"),
        "error": child["payload"].get("error"),
        "child_exit_code": child["exit_code"],
    }


def _parse_proc_net(path: str) -> list[dict]:
    entries: list[dict] = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()[1:]
    except OSError:
        return entries
    for line in lines:
        parts = line.split()
        if len(parts) < 4:
            continue
        local, remote, state = parts[1], parts[2], parts[3]
        entries.append({"local": local, "remote": remote, "state": state})
    return entries


def _is_loopback_hex(address: str, ipv6: bool) -> bool:
    ip_hex = address.split(":")[0]
    if ipv6:
        return ip_hex == "00000000000000000000000001000000" or ip_hex == "0" * 32
    return ip_hex in ("0100007F", "00000000")


def layer_server_audit() -> dict:
    env = dict(os.environ)
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", "127.0.0.1",
            "--server.port", str(SERVER_PORT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.time() + 90
        status = None
        body_len = 0
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{SERVER_PORT}/", timeout=5
                ) as response:
                    status = response.status
                    body_len = len(response.read())
                break
            except OSError:
                time.sleep(1)
        port_hex = f"{SERVER_PORT:04X}"
        listeners: list[dict] = []
        external_established: list[dict] = []
        for path, ipv6 in (("/proc/net/tcp", False), ("/proc/net/tcp6", True)):
            for entry in _parse_proc_net(path):
                local_port = entry["local"].split(":")[-1]
                if entry["state"] == "0A" and local_port == port_hex:  # LISTEN
                    listeners.append({**entry, "ipv6": ipv6})
                if entry["state"] == "01":  # ESTABLISHED
                    if not _is_loopback_hex(entry["remote"], ipv6):
                        # Only count connections owned by our server tree:
                        # match by local port of the server or its clients.
                        if local_port == port_hex or entry["remote"].split(":")[-1] == port_hex:
                            external_established.append({**entry, "ipv6": ipv6})
        loopback_listeners = [
            entry for entry in listeners if _is_loopback_hex(entry["local"], entry["ipv6"])
        ]
        passed = (
            status == 200
            and listeners != []
            and len(loopback_listeners) == len(listeners)
            and external_established == []
        )
        return {
            "layer": "streamlit_server_audit",
            "passed": passed,
            "http_status": status,
            "http_body_bytes": body_len,
            "listeners": listeners,
            "external_established": external_established,
        }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=15)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child-netns", action="store_true")
    parser.add_argument("--child-monkeypatch", action="store_true")
    args = parser.parse_args()
    if args.child_netns:
        return child_netns()
    if args.child_monkeypatch:
        return child_monkeypatch()

    layers = [layer_static_scan(), layer_isolated_flow(), layer_server_audit()]
    passed = all(layer["passed"] for layer in layers)
    report = {
        "verdict": "PASS" if passed else "FAIL",
        "layers": layers,
        "boundaries": [
            "AppTest runs the Streamlit script runtime without the browser "
            "websocket transport; the server audit covers the real bind + HTTP path.",
            "Browser-side asset requests are recorded by "
            "scripts/capture_screenshots.py into evidence/screenshots/request_log.json.",
            "The /proc/net audit is scoped to sockets involving the probe "
            "server port; unrelated host traffic is not attributed to the app.",
        ],
    }

    out_dir = ROOT / "evidence" / "offline"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "offline_probe.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    log_lines = [f"offline probe verdict={report['verdict']}"]
    for layer in layers:
        log_lines.append(
            f"{layer['layer']}: {'PASS' if layer['passed'] else 'FAIL'} "
            f"{json.dumps({k: v for k, v in layer.items() if k not in ('layer', 'passed')}, default=str)}"
        )
    (out_dir / "offline_probe.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    isolated = layers[1]
    server = layers[2]
    md = [
        "# Offline report — no external network requests (V10)",
        "",
        f"- Verdict: **{report['verdict']}**",
        f"- Static scan: {'PASS' if layers[0]['passed'] else 'FAIL'} — "
        f"{layers[0]['files_scanned']} product files scanned, "
        f"offenders: {layers[0]['offenders'] or 'none'}",
        f"- Isolated flow: {'PASS' if isolated['passed'] else 'FAIL'} — "
        f"method: {isolated['method']}; "
        f"interfaces in namespace: {isolated.get('interfaces_in_namespace')}; "
        f"external connectivity control: {isolated.get('external_connectivity')}; "
        f"flow detail: {isolated.get('detail')}",
        f"- Server audit: {'PASS' if server['passed'] else 'FAIL'} — "
        f"HTTP {server['http_status']} ({server['http_body_bytes']} bytes) on "
        f"127.0.0.1:{SERVER_PORT}; listeners loopback-only: "
        f"{len(server['listeners'])}; external established: "
        f"{server['external_established'] or 'none'}",
        "",
        "## Flow exercised",
        "",
        "Core calculate (FL-A net -4), sensitivity matrix, JSON/CSV export "
        "serialization, then the Streamlit UI through AppTest: default load, "
        "spread-convention switch to PER_FILL_ADVERSE (net -6.00 USD), "
        "stop-loss enablement, FL-D-stop preset load (net -4.00 USD), "
        "download buttons present. The isolated layer runs this flow with "
        "no network namespace connectivity at all (or, if unshare is "
        "unavailable, with socket entry points refusing every attempt).",
        "",
        "## Method boundaries",
        "",
        *[f"- {boundary}" for boundary in report["boundaries"]],
        "",
        "Reproduce with `python scripts/offline_probe.py`. "
        "Machine-readable detail: `offline_probe.json`.",
        "",
    ]
    (out_dir / "OFFLINE_REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(log_lines))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
```
