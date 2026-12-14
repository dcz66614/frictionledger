# Offline report — no external network requests (V10)

- Verdict: **PASS**
- Static scan: PASS — 19 product files scanned, offenders: none
- Isolated flow: PASS — method: unshare -rn (no network interfaces except loopback); interfaces in namespace: ['lo']; external connectivity control: unreachable: [Errno 101] Network is unreachable; flow detail: {'core_net_pnl': '-4', 'ui_net_pnl_after_switch': '-6.00 USD', 'ui_net_pnl_after_preset': '-4.00 USD', 'download_buttons': 2}
- Server audit: PASS — HTTP 200 (7863 bytes) on 127.0.0.1:8791; listeners loopback-only: 1; external established: none

## Flow exercised

Core calculate (FL-A net -4), sensitivity matrix, JSON/CSV export serialization, then the Streamlit UI through AppTest: default load, spread-convention switch to PER_FILL_ADVERSE (net -6.00 USD), stop-loss enablement, FL-D-stop preset load (net -4.00 USD), download buttons present. The isolated layer runs this flow with no network namespace connectivity at all (or, if unshare is unavailable, with socket entry points refusing every attempt).

## Method boundaries

- AppTest runs the Streamlit script runtime without the browser websocket transport; the server audit covers the real bind + HTTP path.
- Browser-side asset requests are recorded by scripts/capture_screenshots.py into evidence/screenshots/request_log.json.
- The /proc/net audit is scoped to sockets involving the probe server port; unrelated host traffic is not attributed to the app.

Reproduce with `python scripts/offline_probe.py`. Machine-readable detail: `offline_probe.json`.
