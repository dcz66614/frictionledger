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
