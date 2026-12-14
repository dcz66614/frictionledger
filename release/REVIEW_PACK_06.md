# REVIEW_PACK_06.md — P050 FrictionLedger T011 review pack 6/22

## FILE: examples/schema/trade.schema.json LINES 1-202 FILE_SHA256 d03bed02a6bb2d3ae8cdd545d133e0ede7a68ded955ed81660f6a26e075cf603 FILE_BYTES 10206

```text
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "frictionledger.trade/v1",
  "title": "FrictionLedger trade input v1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema",
    "trade_id",
    "currency",
    "side",
    "quantity",
    "multiplier",
    "spread_convention",
    "entry",
    "exit",
    "commission_entry",
    "commission_exit"
  ],
  "properties": {
    "schema": {
      "const": "frictionledger.trade/v1"
    },
    "trade_id": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "minLength": 1
    },
    "side": {
      "enum": [
        "LONG",
        "SHORT"
      ]
    },
    "quantity": {
      "type": "string",
      "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
      "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
    },
    "multiplier": {
      "type": "string",
      "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
      "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
    },
    "spread_convention": {
      "enum": [
        "QUOTE_WIDTH",
        "PER_FILL_ADVERSE"
      ]
    },
    "entry": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "mid_price",
        "spread_bps",
        "slippage_bps"
      ],
      "properties": {
        "mid_price": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "spread_bps": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "slippage_bps": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        }
      }
    },
    "exit": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "mid_price",
        "spread_bps",
        "slippage_bps"
      ],
      "properties": {
        "mid_price": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "spread_bps": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "slippage_bps": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        }
      }
    },
    "commission_entry": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "fixed_per_order",
        "per_unit",
        "notional_rate",
        "minimum"
      ],
      "properties": {
        "fixed_per_order": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "per_unit": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "notional_rate": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "minimum": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        }
      }
    },
    "commission_exit": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "fixed_per_order",
        "per_unit",
        "notional_rate",
        "minimum"
      ],
      "properties": {
        "fixed_per_order": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "per_unit": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "notional_rate": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "minimum": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        }
      }
    },
    "tick_size": {
      "type": "string",
      "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
      "description": "Decimal value as a decimal string; JSON numbers are not authoritative (\u00a77.2). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
    },
    "currency_decimals": {
      "type": "integer",
      "minimum": 0,
      "maximum": 8
    },
    "stop": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "loss_pct",
        "anchor"
      ],
      "properties": {
        "loss_pct": {
          "type": "string",
          "pattern": "^-?[0-9]+(\\.[0-9]+)?([eE][+-]?(0|[1-9][0-9]{0,2}))?(?![\\s\\S])",
          "description": "Decimal string in [0, 0.5]; range enforced by validation.py (\u00a76.6). Grammar: optional minus, digits, optional fraction, optional exponent (0 or 1-3 digits without a leading zero); no surrounding whitespace — identical to the application parser (FIX-T011-9)."
        },
        "anchor": {
          "enum": [
            "ENTRY_MID",
            "ENTRY_FILL"
          ]
        }
      }
    }
  }
}
```

## FILE: pyproject.toml LINES 1-26 FILE_SHA256 4fc005c95eb50192cfd9c9d078e84f3f2b4fd26bb926e08a50a4079d35351bf3 FILE_BYTES 600

```text
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "frictionledger"
version = "0.1.0"
description = "FrictionLedger: per-trade, per-leg transaction-cost ledger with explicit spread-convention semantics (P050 skeleton; business logic lands in later tasks)."
readme = "README.md"
requires-python = ">=3.12"
license = "MIT"
dependencies = [
    "streamlit>=1.37,<2",
    "plotly>=6,<7",
]

[project.optional-dependencies]
dev = [
    "pytest>=8,<10",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

## FILE: requirements.lock LINES 1-43 FILE_SHA256 10acb79eef02048bf6593a82433e3f549b0dcabf802638f3ce769a744cb5611d FILE_BYTES 978

```text
# FrictionLedger dependency lock (P050-T001)
# Resolved 2026-12-14T15:17:13Z on Python 3.12.3 via: python -m pip install -e ".[dev]"
# Direct: streamlit (1.x), plotly (6.x), pytest (dev). Rest are transitive.
# Reproduce: python -m pip install -r requirements.lock && python -m pip install -e . --no-deps
altair==6.4.0
anyio==4.16.0
attrs==26.1.0
certifi==2026.11.20
charset-normalizer==3.5.3
click==8.5.1
h11==0.16.0
idna==3.22
iniconfig==2.3.1
itsdangerous==2.2.0
Jinja2==3.1.6
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
MarkupSafe==3.0.4
narwhals==2.31.0
numpy==2.5.5
packaging==26.4
pandas==3.1.2
pillow==13.0.0
plotly==6.9.0
pluggy==1.7.0
protobuf==7.37.0
pyarrow==26.0.1
pydeck==0.9.4
Pygments==2.21.0
pytest==9.2.0
python-dateutil==4.0.0
python-multipart==0.0.34
referencing==0.37.0
requests==2.34.2
rpds-py==2026.9.1
starlette==1.10.0
streamlit==1.68.0
typing_extensions==4.16.0
tzdata==2026.6
urllib3==2.8.0
uvicorn==0.57.0
watchdog==7.1.1
websockets==17.4
```

## FILE: scripts/benchmark_10k.py LINES 1-208 FILE_SHA256 c8ea28859d14f7d8d1906f9154ba280553e025c771096a8278f298965f7e2dd7 FILE_BYTES 7467

```text
"""10,000-trade core benchmark (P050-T010, V09).

    python scripts/benchmark_10k.py

Generates 10,000 deterministic synthetic trades (seed 20261129,
integer-only generation, decimal-string inputs), parses them once,
then times the core ``calculate_batch`` three times and reports the
median against the frozen threshold of 3 seconds. The VM
environment (CPU, RAM, Python) is recorded with the result. The
threshold is never adjusted here: a median above 3 s writes FAIL
and exits non-zero for the coordinator to route into a FIX task.

Outputs: ``evidence/performance/BENCHMARK.md`` and
``evidence/performance/benchmark_10k.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from frictionledger.core.ledger import calculate_batch  # noqa: E402
from frictionledger.io import decimal_str  # noqa: E402
from frictionledger.validation import parse_trade  # noqa: E402

SEED = 20261129
TRADE_COUNT = 10_000
RUNS = 3
THRESHOLD_SECONDS = 3.0


def _money(rng: random.Random, lo_cents: int, hi_cents: int) -> str:
    cents = rng.randint(lo_cents, hi_cents)
    return f"{cents // 100}.{cents % 100:02d}"


def _bps(rng: random.Random, hi: int) -> str:
    if rng.random() < 0.08:
        return "0"
    value = rng.randint(0, hi * 2)
    return str(value // 2) if value % 2 == 0 else f"{value // 2}.5"


def _commission(rng: random.Random) -> dict:
    return {
        "fixed_per_order": rng.choice(["0", "0", "0.25", "0.50", "1", "1.99"]),
        "per_unit": rng.choice(["0", "0", "0.001", "0.01", "0.02"]),
        "notional_rate": rng.choice(["0", "0.0001", "0.0005", "0.001", "0.0025"]),
        "minimum": rng.choice(["0", "0", "0.50", "1.00", "2.50"]),
    }


def generate_trade_dicts(seed: int = SEED, count: int = TRADE_COUNT) -> list[dict]:
    rng = random.Random(seed)
    dicts: list[dict] = []
    for index in range(count):
        case = {
            "schema": "frictionledger.trade/v1",
            "trade_id": f"BENCH-{index:05d}",
            "currency": "USD",
            "side": rng.choice(["LONG", "SHORT"]),
            "quantity": str(rng.randint(1, 500)),
            "multiplier": rng.choice(["1", "1", "1", "10", "100", "0.5", "2.5"]),
            "spread_convention": rng.choice(["QUOTE_WIDTH", "PER_FILL_ADVERSE"]),
            "entry": {
                "mid_price": _money(rng, 1000, 200000),
                "spread_bps": _bps(rng, 200),
                "slippage_bps": _bps(rng, 100),
            },
            "exit": {
                "mid_price": _money(rng, 1000, 200000),
                "spread_bps": _bps(rng, 200),
                "slippage_bps": _bps(rng, 100),
            },
            "commission_entry": _commission(rng),
            "commission_exit": _commission(rng),
            "tick_size": rng.choice(["0", "0", "0.01", "0.05", "0.10", "0.25"]),
            "currency_decimals": rng.choice([2, 2, 2, 0, 3, 4]),
        }
        if rng.random() < 0.3:
            case["stop"] = {
                "loss_pct": rng.choice(["0.005", "0.01", "0.02", "0.05", "0.1"]),
                "anchor": rng.choice(["ENTRY_MID", "ENTRY_FILL"]),
            }
        dicts.append(case)
    return dicts


def environment() -> dict:
    cpu_model = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    ram_total = "unknown"
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                ram_total = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "platform": platform.platform(),
        "cpu_model": cpu_model,
        "cpu_count": os.cpu_count(),
        "ram_total": ram_total,
        "python": platform.python_version(),
        "python_executable": sys.executable,
    }


def main() -> int:
    env = environment()
    trade_dicts = generate_trade_dicts()

    parse_start = time.perf_counter()
    trades = [parse_trade(data) for data in trade_dicts]
    parse_seconds = time.perf_counter() - parse_start

    timings: list[float] = []
    checksums: list[str] = []
    for _ in range(RUNS):
        start = time.perf_counter()
        report = calculate_batch(trades)
        timings.append(time.perf_counter() - start)
        assert report.trade_count == TRADE_COUNT
        for row in report.rows:
            assert row.gross_pnl - row.net_pnl == row.total_friction, row.trade_id
        checksum_source = "|".join(
            decimal_str(value)
            for value in (
                report.totals.gross_pnl,
                report.totals.total_friction,
                report.totals.net_pnl,
            )
        )
        checksums.append(hashlib.sha256(checksum_source.encode("utf-8")).hexdigest())

    median = statistics.median(timings)
    passed = median <= THRESHOLD_SECONDS and len(set(checksums)) == 1
    result = {
        "seed": SEED,
        "trades": TRADE_COUNT,
        "runs": RUNS,
        "threshold_seconds": THRESHOLD_SECONDS,
        "parse_seconds": round(parse_seconds, 4),
        "calculate_seconds": [round(value, 4) for value in timings],
        "median_seconds": round(median, 4),
        "totals_checksum_sha256": checksums[0],
        "checksums_identical": len(set(checksums)) == 1,
        "conservation_rows_checked": TRADE_COUNT,
        "environment": env,
        "verdict": "PASS" if passed else "FAIL",
    }

    out_dir = ROOT / "evidence" / "performance"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_10k.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Benchmark — 10,000-trade core calculation (V09)",
        "",
        f"- Verdict: **{result['verdict']}** (median {result['median_seconds']}s "
        f"vs threshold {THRESHOLD_SECONDS}s)",
        f"- Seed: {SEED}; trades: {TRADE_COUNT}; runs: {RUNS} (median reported)",
        f"- Parse time (excluded from gate): {result['parse_seconds']}s",
        "- Calculate times: " + ", ".join(f"{value}s" for value in result["calculate_seconds"]),
        f"- Totals checksum (SHA-256, identical across runs): `{checksums[0]}`",
        f"- Conservation checked on all {TRADE_COUNT} rows per run: "
        "`gross_pnl - net_pnl == total_friction`",
        "",
        "## VM environment",
        "",
        f"- Platform: {env['platform']}",
        f"- CPU: {env['cpu_model']} ({env['cpu_count']} logical cores)",
        f"- RAM total: {env['ram_total']}",
        f"- Python: {env['python']} ({env['python_executable']})",
        "",
        "Generation is deterministic (seed 20261129, integer-only); "
        "inputs mix LONG/SHORT, both spread conventions, tick on/off, "
        "stop on/off and varied commissions. Reproduce with "
        "`python scripts/benchmark_10k.py`.",
        "",
    ]
    (out_dir / "BENCHMARK.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/build_release.py LINES 1-165 FILE_SHA256 9455a012477b790c7fb31fcd3efd4800687561a97925394bb2483415b2fdb8e8 FILE_BYTES 5316

```text
"""Deterministic release packaging (P050-T012).

    python scripts/build_release.py

Builds the frozen release package:

- ``release/source.zip`` — deterministic zip (sorted entries, fixed
  1980-01-01 timestamps, fixed permissions, deflate level 9) of the
  tracked file set minus the three package outputs themselves
  (``release/source.zip``, ``release/RELEASE_MANIFEST.json``,
  ``release/SHA256SUMS``). The zip is packed twice and the two
  byte streams must be identical.
- ``release/RELEASE_MANIFEST.json`` — per-file SHA-256/bytes for
  every zip entry, the zip's own SHA-256/bytes/file count, the
  source commit the tree was packed from, and the four frozen
  specification hashes.
- ``release/SHA256SUMS`` — SHA-256 lines for ``source.zip`` and
  ``RELEASE_MANIFEST.json``.

The working tree must be clean apart from those three outputs, so
the packed bytes are exactly the committed tree. The freeze commit
that adds the three outputs therefore changes nothing inside the
zip: the zipped tree equals the ``source_commit`` tree minus the
three output paths.
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"
OUTPUTS = {
    "release/source.zip",
    "release/RELEASE_MANIFEST.json",
    "release/SHA256SUMS",
}
SPEC_FILES = (
    "PROJECT_BOOK.md",
    "PROJECT_BOOK.docx",
    "IMPLEMENTATION_PLAN.md",
    "IMPLEMENTATION_PLAN.docx",
)
FIXED_DATE_TIME = (1980, 1, 1, 0, 0, 0)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(*args: str) -> str:
    out = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def tracked_files() -> list[tuple[str, str]]:
    """(path, git mode) for every tracked file, sorted by path."""
    entries: list[tuple[str, str]] = []
    for line in git("ls-files", "-s").splitlines():
        meta, path = line.split("\t", 1)
        mode = meta.split()[0]
        entries.append((path, mode))
    return sorted(entries)


def require_clean_tree() -> None:
    dirty = []
    for line in git("status", "--porcelain").splitlines():
        path = line[3:].strip().strip('"')
        if path not in OUTPUTS:
            dirty.append(line)
    if dirty:
        raise RuntimeError(
            "working tree is not clean apart from release outputs:\n"
            + "\n".join(dirty)
        )


def pack(entries: list[tuple[str, str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(
        buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path, mode, data in entries:
            info = zipfile.ZipInfo(path, date_time=FIXED_DATE_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if mode == "100755" else 0o644) << 16
            info.create_system = 3
            archive.writestr(info, data)
    return buffer.getvalue()


def main() -> int:
    require_clean_tree()
    source_commit = git("rev-parse", "HEAD").strip()
    files = [(p, m) for p, m in tracked_files() if p not in OUTPUTS]
    entries: list[tuple[str, str, bytes]] = []
    manifest_files = []
    for path, mode in files:
        data = (ROOT / path).read_bytes()
        entries.append((path, mode, data))
        manifest_files.append(
            {"path": path, "sha256": sha256_bytes(data), "bytes": len(data)}
        )

    first = pack(entries)
    second = pack(entries)
    if first != second:
        print("FAIL: double-pack byte streams differ", file=sys.stderr)
        return 1
    zip_sha = sha256_bytes(first)

    RELEASE.mkdir(exist_ok=True)
    (RELEASE / "source.zip").write_bytes(first)

    manifest = {
        "project": "P050 FrictionLedger",
        "spec_version": "1.0.0",
        "source_commit": source_commit,
        "freeze_note": (
            "The freeze commit adds only release/source.zip, "
            "release/RELEASE_MANIFEST.json and release/SHA256SUMS; "
            "the zipped tree equals the source_commit tree minus "
            "those three paths."
        ),
        "zip": {
            "path": "release/source.zip",
            "sha256": zip_sha,
            "bytes": len(first),
            "file_count": len(entries),
            "double_pack_identical": True,
        },
        "spec_files": {
            name: sha256_bytes((ROOT / name).read_bytes()) for name in SPEC_FILES
        },
        "files": manifest_files,
    }
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    (RELEASE / "RELEASE_MANIFEST.json").write_text(manifest_text, encoding="utf-8")

    sums = (
        f"{zip_sha}  source.zip\n"
        f"{sha256_bytes(manifest_text.encode('utf-8'))}  RELEASE_MANIFEST.json\n"
    )
    (RELEASE / "SHA256SUMS").write_text(sums, encoding="utf-8")

    print(f"source_commit={source_commit}")
    print(f"files={len(entries)} zip_bytes={len(first)}")
    print(f"source.zip sha256={zip_sha}")
    print("double-pack: identical")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/build_review_packs.py LINES 1-232 FILE_SHA256 b9c7235cb9da1a8bf4a061e10c30c565e8cd23208b2d0aae5af4970bb7e2b054 FILE_BYTES 10068

```text
#!/usr/bin/env python3
"""Build T011 independent-review packs and index (PLAN §12.1).

Generates:
  release/REVIEW_INDEX.md      - full inventory: path, bytes, SHA-256, owner task
  release/REVIEW_PACK_NN.md    - source text chunks (<= ~40 KB each) with
                                 path + line-range headers

Inventory = all business source + key config + key test files + tooling
scripts. Read status is taken from evidence/review/read_status.json when
present ({"packs_read": [...], "reviewer": "...", "date": "..."}); otherwise
every pack is marked UNREAD. Re-running after a review updates the index
without changing pack contents (deterministic chunking).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
PACK_LIMIT = 40_000  # bytes of source text per pack, approx

# (glob, category, owner task) per PLAN §4.1 file ownership
INVENTORY = [
    ("pyproject.toml", "key-config", "P050-T001"),
    ("requirements.lock", "dependency-lock", "P050-T001"),
    (".streamlit/config.toml", "key-config", "P050-T008"),
    ("src/frictionledger/models.py", "business-source", "P050-T002"),
    ("src/frictionledger/validation.py", "business-source", "P050-T002"),
    ("examples/schema/*.json", "schema", "P050-T002"),
    ("src/frictionledger/core/prices.py", "business-source", "P050-T003"),
    ("src/frictionledger/core/ledger.py", "business-source", "P050-T003"),
    ("src/frictionledger/core/fees.py", "business-source", "P050-T004"),
    ("src/frictionledger/core/rounding.py", "business-source", "P050-T004"),
    ("src/frictionledger/core/stops.py", "business-source", "P050-T005"),
    ("src/frictionledger/io/*.py", "business-source", "P050-T006"),
    ("src/frictionledger/cli.py", "business-source", "P050-T006"),
    ("src/frictionledger/__main__.py", "business-source", "P050-T006"),
    ("src/frictionledger/__init__.py", "business-source", "P050-T001"),
    ("src/frictionledger/core/__init__.py", "business-source", "P050-T003"),
    ("src/frictionledger/io/__init__.py", "business-source", "P050-T006"),
    ("tests/oracle/*.py", "oracle", "P050-T007"),
    ("tests/golden/*.json", "golden", "P050-T007"),
    ("app.py", "business-source", "P050-T008"),
    ("ui/components.py", "business-source", "P050-T008"),
    ("ui/__init__.py", "business-source", "P050-T008"),
    ("src/frictionledger/core/sensitivity.py", "business-source", "P050-T009"),
    ("ui/charts.py", "business-source", "P050-T009"),
    ("tests/unit/*.py", "test", "P050-T003..T009"),
    ("tests/test_smoke.py", "test", "P050-T001"),
    ("tests/integration/*.py", "test", "P050-T010"),
    ("scripts/*.py", "tooling", "P050-T007/T010/T011"),
    ("examples/*.json", "example-input", "P050-T002/T006"),
    ("README.md", "documentation", "P050-T012"),
    ("LICENSE", "documentation", "P050-T012"),
    ("THIRD_PARTY_NOTICES.md", "documentation", "P050-T012"),
    ("FINAL_REVIEW_BRIEF.md", "documentation", "P050-T012"),
    ("docs/ADR/*.md", "documentation", "P050-T002"),
    ("docs/DEDUPE_NOTE.md", "documentation", "P050-T002"),
    ("docs/FR_EVIDENCE_MAP.md", "documentation", "P050-T010"),
]

# review scripts themselves are part of the deliverable, listed in the index
# but excluded from packs to avoid self-reference churn; verify script checks
# them separately. They ARE included below via scripts/*.py glob.


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def collect() -> list[dict]:
    seen: dict[str, dict] = {}
    for pattern, category, owner in INVENTORY:
        for path in sorted(ROOT.glob(pattern)):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in seen:
                continue
            data = path.read_bytes()
            text = data.decode("utf-8", errors="replace")
            seen[rel] = {
                "path": rel,
                "category": category,
                "owner": owner,
                "bytes": len(data),
                "sha256": sha256(data),
                "lines": text.count("\n") + (0 if text.endswith("\n") or not text else 1),
                "text": text,
            }
    return [seen[k] for k in sorted(seen)]


def chunk_file(entry: dict) -> list[tuple[int, int, str]]:
    """Split file text into (start_line, end_line, text) chunks <= PACK_LIMIT."""
    lines = entry["text"].split("\n")
    # split("\n") yields a trailing "" when text ends with newline; drop it
    if lines and lines[-1] == "":
        lines = lines[:-1]
    chunks: list[tuple[int, int, str]] = []
    start = 0
    size = 0
    for i, line in enumerate(lines):
        add = len(line.encode("utf-8")) + 1
        if size + add > PACK_LIMIT and i > start:
            chunks.append((start + 1, i, "\n".join(lines[start:i])))
            start, size = i, 0
        size += add
    chunks.append((start + 1, len(lines), "\n".join(lines[start:])))
    return chunks


def build() -> None:
    RELEASE.mkdir(exist_ok=True)
    files = collect()
    # Pack assignment: greedy fill, chunks of one file may span packs.
    packs: list[list[dict]] = []
    current: list[dict] = []
    current_size = 0
    for entry in files:
        for (lo, hi, text) in chunk_file(entry):
            size = len(text.encode("utf-8"))
            if current and current_size + size > PACK_LIMIT:
                packs.append(current)
                current, current_size = [], 0
            current.append(
                {"path": entry["path"], "lo": lo, "hi": hi, "text": text,
                 "sha256": entry["sha256"], "bytes": entry["bytes"]}
            )
            current_size += size
    if current:
        packs.append(current)

    pack_names = []
    for idx, pack in enumerate(packs, 1):
        name = f"REVIEW_PACK_{idx:02d}.md"
        pack_names.append(name)
        out = [f"# {name} — P050 FrictionLedger T011 review pack {idx}/{len(packs)}", ""]
        for item in pack:
            out.append(
                f"## FILE: {item['path']} LINES {item['lo']}-{item['hi']} "
                f"FILE_SHA256 {item['sha256']} FILE_BYTES {item['bytes']}"
            )
            out.append("")
            out.append("```text")
            out.append(item["text"])
            out.append("```")
            out.append("")
        (RELEASE / name).write_text("\n".join(out), encoding="utf-8")

    # read status
    status_path = ROOT / "evidence" / "review" / "read_status.json"
    read_info = {"packs_read": [], "reviewer": "", "date": ""}
    if status_path.exists():
        read_info = json.loads(status_path.read_text(encoding="utf-8"))
    packs_read = set(read_info.get("packs_read", []))

    # file -> packs mapping
    file_packs: dict[str, list[str]] = {}
    for idx, pack in enumerate(packs, 1):
        for item in pack:
            file_packs.setdefault(item["path"], []).append(f"REVIEW_PACK_{idx:02d}.md")

    total_bytes = sum(f["bytes"] for f in files)
    lines_out = [
        "# REVIEW_INDEX — P050 FrictionLedger T011 independent review",
        "",
        f"- Git commit (base under review): `{git_commit()}`",
        f"- Inventory files: {len(files)}; total bytes: {total_bytes}",
        f"- Review packs: {len(packs)} ({', '.join(pack_names)})",
        f"- Reviewer: {read_info.get('reviewer') or '(pending)'}",
        f"- Review date: {read_info.get('date') or '(pending)'}",
        "- Coverage rule: every inventory file must appear in packs with full",
        "  line coverage; `scripts/verify_review_coverage.py` enforces it.",
        "- Read status: a pack counts as READ only when listed in",
        "  `evidence/review/read_status.json` after the reviewer confirms",
        "  reading it; filename presence alone is not read evidence (PLAN §12.1).",
        "",
        "## Pack read status",
        "",
        "| Pack | Status | Files (chunks) |",
        "|---|---|---|",
    ]
    for idx, pack in enumerate(packs, 1):
        name = f"REVIEW_PACK_{idx:02d}.md"
        status = "READ" if name in packs_read else "UNREAD"
        chunk_list = ", ".join(f"{i['path']}:{i['lo']}-{i['hi']}" for i in pack)
        lines_out.append(f"| {name} | {status} | {chunk_list} |")

    lines_out += ["", "## Inventory (all files under review)", "",
                  "| Path | Category | Owner task | Bytes | Lines | SHA-256 | Packs |",
                  "|---|---|---|---:|---:|---|---|"]
    for f in files:
        lines_out.append(
            f"| `{f['path']}` | {f['category']} | {f['owner']} | {f['bytes']} | "
            f"{f['lines']} | `{f['sha256']}` | {', '.join(sorted(set(file_packs[f['path']])))} |"
        )

    key_cats = {"key-config", "dependency-lock", "schema", "golden", "oracle"}
    lines_out += ["", "## Key config / dependency lock / schema / Golden / Oracle", "",
                  "| Path | Category | Bytes | SHA-256 |", "|---|---|---:|---|"]
    for f in files:
        if f["category"] in key_cats:
            lines_out.append(f"| `{f['path']}` | {f['category']} | {f['bytes']} | `{f['sha256']}` |")

    lines_out += ["", "## Coverage summary", "",
                  f"- Should-review files: {len(files)}",
                  f"- Files present in packs: {len(file_packs)}",
                  f"- Packs read: {len(packs_read)}/{len(packs)}",
                  "- Hash consistency and full line coverage are machine-checked by",
                  "  `python scripts/verify_review_coverage.py` (exit 0 = 100%).",
                  ""]
    (RELEASE / "REVIEW_INDEX.md").write_text("\n".join(lines_out), encoding="utf-8")
    print(f"inventory={len(files)} packs={len(packs)} total_bytes={total_bytes}")


if __name__ == "__main__":
    build()
```
