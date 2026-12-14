# P050-T001 Environment Probe

Measured live on the build VM by the T001 agent. Values below are observed
output, not planning targets. Raw probe log: handoff bundle
`handoffs/P050-T001/env_probe.log` (outside the repo).

| Field | Measured value |
|---|---|
| Probe UTC time | 2026-12-14T15:15:17Z |
| Workspace (absolute) | `/home/hatch/workspace/p050-establishment/P050-FrictionLedger` |
| OS | Ubuntu 24.04.5 LTS (Noble Numbat), kernel `Linux 7.0.0-56-generic x86_64` |
| Platform string | `Linux-7.0.0-56-generic-x86_64-with-glibc2.39`, machine `x86_64` |
| Python | 3.12.3 (`/usr/bin/python3`) — satisfies the 3.12.x requirement, no ADR needed |
| pip (system) | 24.0 (python 3.12) |
| pip (venv, after upgrade) | 26.3.1 |
| git | 2.43.0 |
| CPU | 4 logical cores visible (`nproc` = 4), AMD EPYC 9D25 host |
| RAM | 7.8 GiB total; 1.4 GiB available at probe time (MemTotal 8,189,844 kB) |
| Disk (workspace fs) | 150G total, 60G available (60% used) on `/home/hatch` |
| /tmp | 512M tmpfs, 505M free at probe time — pip cache/TMPDIR redirected to `~/workspace/tmp-cache` for installs |
| Browser binary in PATH | none found (`chromium`, `google-chrome`, `msedge`, `chromium-browser` all absent). UI screenshots in T008/T010 will need a browser route outside PATH binaries; flagged as a known limitation, not a T001 blocker |
| `python` alias | not present system-wide (`python: command not found`); present inside `.venv` after activation, which is how the acceptance commands were run |

## Resolved dependency versions (requirements.lock)

Direct dependencies, resolved 2026-12-14 on Python 3.12.3:

- streamlit 1.68.0 (Streamlit 1.x family)
- plotly 6.9.0 (Plotly 6.x family)
- pytest 9.2.0 (dev extra; 8/9 compatible range `>=8,<10`)

Full transitive pin set: see `requirements.lock` in the repo root
(40 pinned distributions). Note: numpy/pandas/pyarrow appear only as
Streamlit transitive dependencies; the FrictionLedger core must not import
them directly (IMPLEMENTATION_PLAN §3.1).

## Acceptance evidence (this environment)

- `python --version` → Python 3.12.3, exit 0
- `python -m pip --version` → pip 26.3.1 (venv), exit 0
- `python -m pip install -e ".[dev]"` → exit 0
- `python -m pytest -q` → 1 passed (skeleton smoke test), exit 0
- Lock rebuild in a fresh venv (`pip install -r requirements.lock` +
  editable install + pytest) → all exit 0

Full logs: handoff bundle `handoffs/P050-T001/` (`env_probe.log`,
`install.log`, `acceptance.log`, `lock_rebuild.log`).
