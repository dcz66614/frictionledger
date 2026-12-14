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
