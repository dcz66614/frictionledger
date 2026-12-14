# UI screenshots (V11)

- Capture mode: **browser**
- Browser: Chromium 160.0.8195.19 (Playwright); viewport 1600x1000; Streamlit on 127.0.0.1 (headless)
- Browser requests recorded: 137; external (non-loopback): 0 (see request_log.json)

| File | State | Bytes | SHA-256 |
|---|---|---|---|
| 01-overview.png | Default FL-A load: sidebar inputs, KPI cards | 111721 | `8236c3dac8d356d12b061484d41524ee05bad4e59b615131aeda58a20a6b7264` |
| 02-spread-conventions.png | PER_FILL_ADVERSE active, spread-convention comparison | 116082 | `04f35f1797863873e03985e464e9372d0c15e6e48cb51d6a8c3d978cded5eeb9` |
| 03-trade-ledger.png | Per-leg ledger and price ladder | 121827 | `9be11e93e26ece1de6b1b9240438bb4c56e8623ab60a860a4974fc4f50eb4445` |
| 04-stop-loss.png | Stop-loss enabled: both anchors, trigger vs simulated exit fill | 109171 | `21e0434962973d0de691aaed3fb51fc08f2de8504ac5b71d3fff884667e2e5af` |
| 05-sensitivity.png | Scenario sensitivity heatmap and grid table | 90221 | `38b49853b0089e6890b47d810d43c0f64042a7cc71e68d537b56536cd2cc4e9e` |

Reproduce with `python scripts/capture_screenshots.py`.
