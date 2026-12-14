#!/usr/bin/env python3
"""Verify T011 review-pack coverage (PLAN §12.1, T011 acceptance).

Checks, fail-closed:
1. The inventory recomputed from disk equals the file set in
   release/REVIEW_INDEX.md (no file silently dropped or added).
2. Every index row's SHA-256 and byte count match the file on disk.
3. Every inventory file appears in the review packs, and the union of its
   pack chunks covers lines 1..N exactly (no gaps, no overlaps beyond the
   declared ranges), with chunk text matching the on-disk lines.
4. Pack FILE_SHA256 headers match the on-disk hash.
5. Read status: every pack is marked READ in the index (review complete).

Exit 0 only if all checks pass; prints a coverage table either way.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
sys.path.insert(0, str(ROOT / "scripts"))
from build_review_packs import INVENTORY  # noqa: E402


def disk_inventory() -> dict[str, dict]:
    seen: dict[str, dict] = {}
    for pattern, _cat, _owner in INVENTORY:
        for path in sorted(ROOT.glob(pattern)):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in seen:
                continue
            data = path.read_bytes()
            text = data.decode("utf-8", errors="replace")
            lines = text.split("\n")
            if lines and lines[-1] == "":
                lines = lines[:-1]
            seen[rel] = {
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "lines": lines,
            }
    return seen


def parse_index() -> tuple[dict[str, dict], dict[str, str]]:
    text = (RELEASE / "REVIEW_INDEX.md").read_text(encoding="utf-8")
    files: dict[str, dict] = {}
    for m in re.finditer(
        r"\| `([^`]+)` \| [^|]+ \| [^|]+ \| (\d+) \| (\d+) \| `([0-9a-f]{64})` \|",
        text,
    ):
        files[m.group(1)] = {
            "bytes": int(m.group(2)),
            "lines": int(m.group(3)),
            "sha256": m.group(4),
        }
    pack_status: dict[str, str] = {}
    for m in re.finditer(r"\| (REVIEW_PACK_\d+\.md) \| (READ|UNREAD) \|", text):
        pack_status[m.group(1)] = m.group(2)
    return files, pack_status


def parse_packs() -> dict[str, list[tuple[int, int, str, str]]]:
    """path -> [(lo, hi, chunk_text, header_sha)]"""
    result: dict[str, list[tuple[int, int, str, str]]] = {}
    header = re.compile(
        r"^## FILE: (\S+) LINES (\d+)-(\d+) FILE_SHA256 ([0-9a-f]{64}) FILE_BYTES (\d+)$",
        re.M,
    )
    for pack_path in sorted(RELEASE.glob("REVIEW_PACK_*.md")):
        text = pack_path.read_text(encoding="utf-8")
        matches = list(header.finditer(text))
        for i, m in enumerate(matches):
            seg_start = m.end()
            seg_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            seg = text[seg_start:seg_end]
            fence = re.search(r"```text\n(.*)\n```", seg, re.S)
            chunk = fence.group(1) if fence else ""
            result.setdefault(m.group(1), []).append(
                (int(m.group(2)), int(m.group(3)), chunk, m.group(4))
            )
    return result


def main() -> int:
    errors: list[str] = []
    disk = disk_inventory()
    index_files, pack_status = parse_index()
    pack_chunks = parse_packs()

    if set(disk) != set(index_files):
        only_disk = sorted(set(disk) - set(index_files))
        only_index = sorted(set(index_files) - set(disk))
        if only_disk:
            errors.append(f"index missing files present on disk: {only_disk}")
        if only_index:
            errors.append(f"index lists files not on disk: {only_index}")

    covered = 0
    for rel, info in sorted(disk.items()):
        row = index_files.get(rel)
        if row is None:
            continue
        if row["sha256"] != info["sha256"]:
            errors.append(f"{rel}: index SHA-256 != disk SHA-256")
            continue
        if row["bytes"] != info["bytes"]:
            errors.append(f"{rel}: index bytes {row['bytes']} != disk {info['bytes']}")
            continue
        chunks = sorted(pack_chunks.get(rel, []))
        if not chunks:
            errors.append(f"{rel}: not present in any review pack")
            continue
        expect_lo = 1
        ok = True
        for lo, hi, chunk, header_sha in chunks:
            if header_sha != info["sha256"]:
                errors.append(f"{rel}: pack header SHA-256 mismatch")
                ok = False
                break
            if lo != expect_lo:
                errors.append(f"{rel}: pack line coverage gap/overlap at line {lo}, expected {expect_lo}")
                ok = False
                break
            expected_text = "\n".join(info["lines"][lo - 1:hi])
            if chunk != expected_text:
                errors.append(f"{rel}: pack chunk text lines {lo}-{hi} != disk text")
                ok = False
                break
            expect_lo = hi + 1
        if ok and expect_lo != len(info["lines"]) + 1:
            errors.append(f"{rel}: pack coverage ends at line {expect_lo - 1}, file has {len(info['lines'])} lines")
            ok = False
        if ok:
            covered += 1

    packs_total = len(pack_status)
    packs_read = sum(1 for s in pack_status.values() if s == "READ")
    if packs_total == 0:
        errors.append("no packs listed in index")
    if packs_read != packs_total:
        errors.append(f"read status incomplete: {packs_read}/{packs_total} packs READ")

    print(f"should-review files : {len(disk)}")
    print(f"files fully covered : {covered}")
    print(f"packs               : {packs_total} (READ {packs_read})")
    pct = (100.0 * covered / len(disk)) if disk else 0.0
    print(f"coverage            : {pct:.1f}%")
    if errors:
        print("\nFAIL:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nPASS: 100% core code and key config covered, hashes consistent, all packs READ.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
