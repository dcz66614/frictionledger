# P050 FrictionLedger — Offline report (V10)

Criterion (PROJECT_BOOK §11 V10, §10): the local UI flow produces zero
external network requests; the product runs without LLM, GPU, paid API,
accounts or remote services, binds only 127.0.0.1, and disables Streamlit
usage statistics.

## Freeze run

Command: `python scripts/offline_probe.py` — **verdict PASS**
(full output `release/logs/offline_probe.log`; earlier T010 record
`evidence/offline/OFFLINE_REPORT.md`).

Three layers, all PASS:

1. **Static scan:** 19 product source files scanned (`src/`, `ui/`, `app.py`);
   zero network imports and zero URL literals. `verify_release.py` check
   `no_network_imports` re-verifies this on every run.
2. **No-network namespace flow:** the full core + UI flow executed under
   `unshare -rn` (loopback only; external connectivity unreachable,
   Errno 101): core FL-A net −4, UI convention switch −6.00 USD, preset
   −4.00 USD, 2 download buttons present, child exit 0. The product
   completes its complete workflow with no network at all.
3. **Streamlit server audit:** local server returned HTTP 200 (7,863 bytes),
   listeners only on 127.0.0.1, zero external established connections.

Configuration: `.streamlit/config.toml` sets `browser.gatherUsageStats=false`
and binds the server to 127.0.0.1 in the documented launch command. No
remote fonts, CDNs, telemetry or cloud storage are referenced anywhere in
the product sources. User input is processed in the local process only;
files are written solely on explicit export/download actions.
