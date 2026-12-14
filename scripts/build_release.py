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
