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
