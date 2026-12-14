"""Release verifier (P050-T010 structural layer + P050-T012 package layer).

    python scripts/verify_release.py

Checks the repository's structural integrity and prints one
``[PASS]`` / ``[FAIL]`` line per item; exit code is 0 only when
every item passes. Structural scope (T010): specification-file
hashes, dependency declarations, Decimal-only core (no ``float(``
calls in ``src/``), zero network imports in product sources,
examples validate, the 8 golden fixtures, schemas, required
structure, and an export round-trip smoke.

Package scope (T012, active when ``release/RELEASE_MANIFEST.json``
exists): manifest per-file SHA-256 against disk and against the
zip entries, zip entry set equals the manifest set, zip SHA-256
against the manifest and ``SHA256SUMS``, specification hashes
bound in the manifest, review-pack coverage integrity (inventory
hashes and full line coverage; READ status is reported as INFO
because the final packs are read by the final reviewer), and
release test-log/report/screenshot presence. In an extracted
source tree without the package artifacts the package layer is
reported as INFO, not FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

SPEC_FILES = (
    "PROJECT_BOOK.md",
    "PROJECT_BOOK.docx",
    "IMPLEMENTATION_PLAN.md",
    "IMPLEMENTATION_PLAN.docx",
)
# Frozen specification hashes (00_specification/SHA256SUMS.txt,
# verified identical to the copies in this repository at T010).
# Used only when no SHA256SUMS.txt is reachable from the repo layout.
FROZEN_SPEC_SHA256 = {
    "PROJECT_BOOK.md": "52e0487b8131458ef67b7818105386005494a06fbf9f4d10e8133fdded2388e5",
    "PROJECT_BOOK.docx": "8248b469651c043dc9eaeaca79fec973140ec78b47f82dcb42c74fe772eaf466",
    "IMPLEMENTATION_PLAN.md": "4bfa02809ef75777ce1998babf4e32c6469b7361366f98f4e5b59357ac4591a7",
    "IMPLEMENTATION_PLAN.docx": "98df749821c218a712fabdee78284ba2ca4eb515a84f994a8bb32c038d87505b",
}

FLOAT_CALL = re.compile(r"\bfloat\s*\(")
NETWORK_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(requests|urllib|socket|http\.client|http\.server|"
    r"ftplib|smtplib|telnetlib|websocket|websockets)\b",
    re.MULTILINE,
)

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def product_sources() -> list[Path]:
    sources = sorted((ROOT / "src").rglob("*.py"))
    sources += sorted((ROOT / "ui").rglob("*.py"))
    sources.append(ROOT / "app.py")
    return sources


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-json", type=Path, default=None,
                        help="also write the itemized result JSON here")
    args = parser.parse_args()

    # 1. Specification files exist.
    missing = [name for name in SPEC_FILES if not (ROOT / name).is_file()]
    check("spec_files_exist", not missing,
          "all 4 specification files present" if not missing else f"missing: {missing}")

    # 2. Specification hashes match SHA256SUMS.
    sums_candidates = [
        ROOT / "SHA256SUMS.txt",
        ROOT.parent / "00_specification" / "SHA256SUMS.txt",
    ]
    sums_path = next((p for p in sums_candidates if p.is_file()), None)
    expected: dict[str, str] = {}
    source_note = ""
    if sums_path is not None:
        for line in sums_path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2:
                expected[parts[1].lstrip("*")] = parts[0]
        source_note = f"SHA256SUMS at {sums_path.relative_to(ROOT.parent)}"
    else:
        expected = dict(FROZEN_SPEC_SHA256)
        source_note = "embedded frozen hashes (no SHA256SUMS.txt reachable)"
    mismatches = []
    for name in SPEC_FILES:
        path = ROOT / name
        if not path.is_file():
            mismatches.append(f"{name}: missing")
        elif expected.get(name) != sha256_of(path):
            mismatches.append(f"{name}: sha256 mismatch")
    check("spec_hashes_match_sha256sums", not mismatches,
          f"4/4 match ({source_note})" if not mismatches else "; ".join(mismatches))

    # 3. pyproject declares the runtime/test dependencies.
    pyproject = ROOT / "pyproject.toml"
    pyproject_text = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
    declared = all(token in pyproject_text for token in ("streamlit", "plotly", "pytest"))
    check("pyproject_declares_dependencies", pyproject.is_file() and declared,
          "streamlit/plotly/pytest declared" if declared else "pyproject missing a dependency")

    # 4. Dependency lock exists and pins direct dependencies.
    lock = ROOT / "requirements.lock"
    lock_text = lock.read_text(encoding="utf-8") if lock.is_file() else ""
    pinned = all(f"{pkg}==" in lock_text for pkg in ("streamlit", "plotly", "pytest"))
    check("requirements_lock_pins", lock.is_file() and pinned,
          "streamlit/plotly/pytest pinned" if pinned else "lock missing or unpinned")

    # 5. Core has no float( computation (Decimal-only, §6).
    float_hits: list[str] = []
    for path in sorted((ROOT / "src").rglob("*.py")):
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if FLOAT_CALL.search(line):
                float_hits.append(f"{path.relative_to(ROOT)}:{lineno}")
    check("core_no_float_calls", not float_hits,
          "zero float( calls under src/" if not float_hits else f"hits: {float_hits}")
    print("[INFO] ui/charts.py converts Decimal to float only as Plotly "
          "display coordinates; exact values ride in labels/downloads (T009).")

    # 6. No network imports in product sources (V10 static layer).
    network_hits: list[str] = []
    for path in product_sources():
        text = path.read_text(encoding="utf-8")
        for match in NETWORK_IMPORT.finditer(text):
            network_hits.append(f"{path.relative_to(ROOT)}: {match.group(0).strip()}")
        if "http://" in text or "https://" in text:
            network_hits.append(f"{path.relative_to(ROOT)}: URL literal")
    check("no_network_imports", not network_hits,
          "zero network imports / URL literals in src/, ui/, app.py"
          if not network_hits else f"hits: {network_hits}")

    # 7. Examples validate through the public loaders.
    try:
        from frictionledger.io import load_batch_json, load_trade_json

        for name in ("FL-A.json", "FL-B.json", "FL-C.json", "FL-D-stop.json"):
            load_trade_json(ROOT / "examples" / name)
        batch = load_batch_json(ROOT / "examples" / "batch-100.json")
        examples_ok = len(batch) == 100
        examples_detail = "FL-A/B/C/D-stop parse; batch-100 loads 100 trades"
    except Exception as exc:  # noqa: BLE001 - verifier must report, not crash
        examples_ok = False
        examples_detail = f"{type(exc).__name__}: {exc}"
    check("examples_validate", examples_ok, examples_detail)

    # 8. Golden fixtures: 8 samples FL-A..FL-H with input + expected.
    golden_problems: list[str] = []
    for suffix in "ABCDEFGH":
        path = ROOT / "tests" / "golden" / f"FL-{suffix}.json"
        if not path.is_file():
            golden_problems.append(f"FL-{suffix} missing")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("id") != f"FL-{suffix}" or "input" not in data or "expected" not in data:
            golden_problems.append(f"FL-{suffix} malformed")
    check("golden_eight_fixtures", not golden_problems,
          "FL-A..FL-H present with input/expected" if not golden_problems
          else "; ".join(golden_problems))

    # 9. JSON schemas present and parseable.
    schema_problems: list[str] = []
    for name in ("trade.schema.json", "batch.schema.json", "report.schema.json"):
        path = ROOT / "examples" / "schema" / name
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            schema_problems.append(f"{name}: {exc}")
    check("schemas_present", not schema_problems,
          "trade/batch/report schemas parse" if not schema_problems
          else "; ".join(schema_problems))

    # 10. Required structure (T010 outputs included).
    required = [
        "app.py", "LICENSE", "README.md", "THIRD_PARTY_NOTICES.md",
        "scripts/run_parity.py", "scripts/run_mutations.py",
        "scripts/verify_release.py", "scripts/benchmark_10k.py",
        "scripts/offline_probe.py", "scripts/hash_stability.py",
        "docs/FR_EVIDENCE_MAP.md",
        "evidence/tests", "evidence/offline",
        "evidence/performance", "evidence/screenshots",
    ]
    missing_required = [item for item in required if not (ROOT / item).exists()]
    integration_tests = sorted((ROOT / "tests" / "integration").glob("test_*.py"))
    if not integration_tests:
        missing_required.append("tests/integration/test_*.py")
    check("required_structure", not missing_required,
          f"{len(required)} paths + {len(integration_tests)} integration test files"
          if not missing_required else f"missing: {missing_required}")

    # 11. All product sources compile.
    compile_problems: list[str] = []
    for path in product_sources():
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            compile_problems.append(f"{path.relative_to(ROOT)}: {exc}")
    check("sources_compile", not compile_problems,
          f"{len(product_sources())} files compile" if not compile_problems
          else "; ".join(compile_problems))

    # 12. Export round-trip smoke (report text -> parse -> equal).
    try:
        from frictionledger.io import (
            calculate_batch,
            decimal_str,
            load_trade_json,
            parse_report,
            report_to_json_text,
        )

        report = calculate_batch([load_trade_json(ROOT / "examples" / "FL-A.json")])
        round_tripped = parse_report(json.loads(report_to_json_text(report)))
        smoke_ok = round_tripped == report and decimal_str(report.rows[0].net_pnl) == "-4"
        smoke_detail = "FL-A report round-trips; net_pnl=-4"
    except Exception as exc:  # noqa: BLE001
        smoke_ok = False
        smoke_detail = f"{type(exc).__name__}: {exc}"
    check("export_roundtrip_smoke", smoke_ok, smoke_detail)

    # --- T012 package layer -------------------------------------------------
    release_dir = ROOT / "release"
    manifest_path = release_dir / "RELEASE_MANIFEST.json"
    zip_path = release_dir / "source.zip"
    sums_path = release_dir / "SHA256SUMS"
    if not manifest_path.is_file() and not zip_path.is_file():
        print("[INFO] release package artifacts absent (extracted source "
              "tree); package checks run in the release tree.")
    else:
        manifest: dict = {}
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_ok = (
                isinstance(manifest.get("files"), list)
                and isinstance(manifest.get("zip"), dict)
                and bool(manifest.get("source_commit"))
            )
            manifest_detail = (
                f"{len(manifest.get('files', []))} file entries; "
                f"source_commit={str(manifest.get('source_commit'))[:12]}"
            )
        except Exception as exc:  # noqa: BLE001
            manifest_ok = False
            manifest_detail = f"{type(exc).__name__}: {exc}"
        check("manifest_parses", manifest_ok, manifest_detail)

        entries = {e["path"]: e for e in manifest.get("files", [])}

        # 13. Manifest per-file hashes match the files on disk, and
        # the manifest set equals the release file set on disk.
        hash_problems: list[str] = []
        for path, entry in entries.items():
            disk = ROOT / path
            if not disk.is_file():
                hash_problems.append(f"{path}: missing on disk")
            elif disk.stat().st_size != entry["bytes"] or sha256_of(disk) != entry["sha256"]:
                hash_problems.append(f"{path}: sha256/bytes mismatch")
        excluded_dirs = {".git", ".venv", "__pycache__", "build", ".pytest_cache"}
        excluded_files = {
            "release/source.zip",
            "release/RELEASE_MANIFEST.json",
            "release/SHA256SUMS",
            # Post-freeze sidecar: added after packing, binds the zip
            # hash; not part of the frozen file set by design.
            "evidence/tests/clean_copy_transcript.txt",
        }
        disk_set: set[str] = set()
        for disk in ROOT.rglob("*"):
            if not disk.is_file():
                continue
            rel = disk.relative_to(ROOT).as_posix()
            parts = rel.split("/")
            if any(part in excluded_dirs or part.endswith(".egg-info") for part in parts):
                continue
            if rel in excluded_files or rel.endswith(".pyc"):
                continue
            disk_set.add(rel)
        if disk_set != set(entries):
            only_disk = sorted(disk_set - set(entries))[:5]
            only_manifest = sorted(set(entries) - disk_set)[:5]
            hash_problems.append(
                f"file set mismatch (disk-only={only_disk}, "
                f"manifest-only={only_manifest})"
            )
        check("manifest_file_hashes", not hash_problems,
              f"{len(entries)}/{len(entries)} files hash-match disk; sets equal"
              if not hash_problems else "; ".join(hash_problems[:6]))

        # 14. Zip entries equal the manifest set and hash-match it.
        zip_problems: list[str] = []
        try:
            with zipfile.ZipFile(zip_path) as archive:
                names = archive.namelist()
                if sorted(names) != sorted(entries):
                    zip_problems.append("zip entry set != manifest set")
                for name in names:
                    entry = entries.get(name)
                    if entry is None:
                        continue
                    data = archive.read(name)
                    if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                        zip_problems.append(f"{name}: zip bytes hash mismatch")
            zip_detail = f"{len(names)} entries match manifest"
        except Exception as exc:  # noqa: BLE001
            zip_problems.append(f"{type(exc).__name__}: {exc}")
            zip_detail = "zip unreadable"
        check("zip_entries_match_manifest", not zip_problems,
              zip_detail if not zip_problems else "; ".join(zip_problems[:6]))

        # 15. Zip SHA-256 binds manifest + SHA256SUMS; manifest binds sums.
        sums: dict[str, str] = {}
        if sums_path.is_file():
            for line in sums_path.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) == 2:
                    sums[parts[1].lstrip("*")] = parts[0]
        zip_sha = sha256_of(zip_path) if zip_path.is_file() else ""
        manifest_sha = sha256_of(manifest_path) if manifest_path.is_file() else ""
        binding_ok = (
            zip_sha == manifest.get("zip", {}).get("sha256")
            and zip_sha == sums.get("source.zip")
            and manifest_sha == sums.get("RELEASE_MANIFEST.json")
            and manifest.get("zip", {}).get("file_count") == len(entries)
        )
        check("zip_hash_binding", binding_ok,
              f"source.zip sha256={zip_sha[:16]}… bound in manifest + SHA256SUMS"
              if binding_ok else "zip/manifest/SHA256SUMS binding mismatch")

        # 16. Specification hashes bound in the manifest.
        spec_in_manifest = manifest.get("spec_files", {})
        spec_ok = all(
            spec_in_manifest.get(name) == sha256_of(ROOT / name)
            for name in SPEC_FILES
        )
        check("spec_hashes_in_manifest", spec_ok,
              "4/4 specification hashes bound in manifest" if spec_ok
              else "manifest specification hashes mismatch")

        # 17. Review-pack coverage integrity: inventory hashes match
        # disk and packs cover every inventory line exactly.
        pack_problems: list[str] = []
        read_count = 0
        pack_total = 0
        try:
            index_text = (release_dir / "REVIEW_INDEX.md").read_text(encoding="utf-8")
            inventory: dict[str, tuple[int, str]] = {}
            for match in re.finditer(
                r"\| `([^`]+)` \| [^|]+ \| [^|]+ \| (\d+) \| (\d+) \| `([0-9a-f]{64})` \|",
                index_text,
            ):
                inventory[match.group(1)] = (int(match.group(3)), match.group(4))
            coverage: dict[str, list[tuple[int, int]]] = {}
            pack_files = sorted(release_dir.glob("REVIEW_PACK_*.md"))
            pack_total = len(pack_files)
            for pack_file in pack_files:
                text = pack_file.read_text(encoding="utf-8")
                for match in re.finditer(
                    r"## FILE: (\S+) LINES (\d+)-(\d+) FILE_SHA256 ([0-9a-f]{64})",
                    text,
                ):
                    path, lo, hi, digest = (
                        match.group(1), int(match.group(2)),
                        int(match.group(3)), match.group(4),
                    )
                    coverage.setdefault(path, []).append((lo, hi))
                    if path in inventory and inventory[path][1] != digest:
                        pack_problems.append(f"{path}: pack hash != index hash")
            for path, (lines, digest) in inventory.items():
                disk = ROOT / path
                if not disk.is_file() or sha256_of(disk) != digest:
                    pack_problems.append(f"{path}: index hash != disk")
                    continue
                spans = sorted(coverage.get(path, []))
                expect = 1
                for lo, hi in spans:
                    if lo != expect:
                        pack_problems.append(f"{path}: line coverage gap at {expect}")
                        break
                    expect = hi + 1
                else:
                    if expect != lines + 1:
                        pack_problems.append(f"{path}: coverage ends {expect - 1} != {lines}")
            read_count = len(re.findall(r"\| REVIEW_PACK_\d+\.md \| READ \|", index_text))
            pack_detail = (
                f"{len(inventory)} inventory files, {pack_total} packs, "
                "hashes + full line coverage exact"
            )
        except Exception as exc:  # noqa: BLE001
            pack_problems.append(f"{type(exc).__name__}: {exc}")
            pack_detail = "pack coverage unreadable"
        check("review_pack_coverage", not pack_problems,
              pack_detail if not pack_problems else "; ".join(pack_problems[:6]))
        print(f"[INFO] review packs READ {read_count}/{pack_total} "
              "(final packs are read by the final reviewer; coverage "
              "integrity above is machine-checked).")

        # 18. Release reports, logs and screenshots present.
        required_release = [
            "release/TEST_REPORT.md",
            "release/PERFORMANCE_REPORT.md",
            "release/OFFLINE_REPORT.md",
            "release/logs/pytest.log",
            "release/logs/parity.log",
            "release/logs/verify_release.log",
            "release/logs/offline_probe.log",
            "release/logs/benchmark.log",
            "release/screenshots/01-overview.png",
            "release/screenshots/02-spread-conventions.png",
            "release/screenshots/03-trade-ledger.png",
            "release/screenshots/04-stop-loss.png",
            "release/screenshots/05-sensitivity.png",
        ]
        missing_release = [
            item for item in required_release
            if not (ROOT / item).is_file() or (ROOT / item).stat().st_size == 0
        ]
        check("release_evidence_present", not missing_release,
              f"{len(required_release)}/{len(required_release)} reports/logs/screenshots present"
              if not missing_release else f"missing/empty: {missing_release}")

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"RESULT: {passed}/{len(results)} checks passed")
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(
            json.dumps(
                {
                    "checks": [
                        {"name": name, "passed": ok, "detail": detail}
                        for name, ok, detail in results
                    ],
                    "passed": passed,
                    "total": len(results),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
