# REVIEW_PACK_08.md — P050 FrictionLedger T011 review pack 8/22

## FILE: scripts/run_mutations.py LINES 1-85 FILE_SHA256 df39cee248bea50a9577cbda7b14906ef110e9be68cea595b3c24d80963e4cf6 FILE_BYTES 3297

```text
"""Mutation self-check (P050-T007, IMPLEMENTATION_PLAN section 9.3).

Each of the 8 semantic mutations is applied to the *oracle* (producing
the output a defective main implementation would give) and then
confronted with two detectors:

1. golden parity -- mutated oracle vs the correct main implementation
   on the 7 valid golden fixtures;
2. generated parity -- the same comparison over generated cases.

A mutation is KILLED when at least one detector reports a mismatch.
Exit code 0 if and only if all 8 mutations are killed. The printed
table is the reproducible log (seed and case count included).

    python scripts/run_mutations.py --seed 20261129 --cases 200
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))
sys.path.insert(0, str(ROOT / "src"))

import casegen  # noqa: E402
import fraction_oracle as fo  # noqa: E402
import parity_lib  # noqa: E402

DESCRIPTIONS = {
    "M1_quote_width_no_half": "QUOTE_WIDTH: /2 deleted",
    "M2_per_fill_halved": "PER_FILL_ADVERSE: wrongly /2",
    "M3_entry_only_spread": "spread charged on entry only",
    "M4_exit_only_commission": "commission charged on exit only",
    "M5_short_sign_inverted": "SHORT entry/exit signs inverted",
    "M6_entry_fill_uses_mid": "ENTRY_FILL anchor uses ENTRY_MID",
    "M7_favourable_slippage": "slippage favours the user",
    "M8_tick_rounding_reversed": "BUY down / SELL up tick rounding",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=casegen.DEFAULT_SEED)
    parser.add_argument("--cases", type=int, default=200)
    args = parser.parse_args()

    golden_dir = ROOT / "tests" / "golden"
    goldens = [
        (gid, json.loads((golden_dir / f"{gid}.json").read_text(encoding="utf-8"))["input"])
        for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]
    ]
    generated = casegen.generate_cases(seed=args.seed, count=args.cases)

    print(f"seed={args.seed} generated_cases={args.cases} golden_cases={len(goldens)}")
    all_killed = True
    for mutation in fo.MUTATIONS:
        golden_witness = None
        for gid, case in goldens:
            errors, _ = parity_lib.compare_case(case, mutation=mutation)
            if errors:
                golden_witness = f"{gid}: {errors[0]}"
                break
        generated_witness = None
        for case in generated:
            errors, _ = parity_lib.compare_case(case, mutation=mutation)
            if errors:
                generated_witness = f"{case['trade_id']}: {errors[0]}"
                break
        killed = golden_witness is not None or generated_witness is not None
        all_killed = all_killed and killed
        print(f"{mutation} [{DESCRIPTIONS[mutation]}]: {'KILLED' if killed else 'SURVIVED'}")
        if golden_witness:
            print(f"  golden witness: {golden_witness}")
        if generated_witness:
            print(f"  generated witness: {generated_witness}")
    print("RESULT:", "all 8 mutations killed" if all_killed else "SURVIVING MUTATIONS PRESENT")
    return 0 if all_killed else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/run_parity.py LINES 1-103 FILE_SHA256 8e57e0d22a2dccb25c7788f73a111b5f5c5cf2237da73d99fe0056a8c9ce98a9 FILE_BYTES 4122

```text
"""Parity report runner (P050-T007 acceptance command).

    python scripts/run_parity.py --seed 20261129 --cases 1000

Runs the 7 valid golden fixtures plus ``--cases`` generated cases
through the Decimal main implementation and the independent Fraction
oracle. Prints a deterministic report (case counts, pass counts,
exact-match counts, max absolute error, seed, and the SHA-256 of the
canonical per-case result lines). Exit code 0 if and only if parity
is 100% and the main implementation reproduces every Golden expected
value exactly (F10: zero tolerance against Golden files).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "oracle"))
sys.path.insert(0, str(ROOT / "src"))

import casegen  # noqa: E402
import parity_lib  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=casegen.DEFAULT_SEED)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--out", type=Path, default=None, help="also write the report JSON here")
    args = parser.parse_args()

    golden_dir = ROOT / "tests" / "golden"
    goldens = []
    for gid in ["FL-A", "FL-B", "FL-C", "FL-D", "FL-E", "FL-F", "FL-G"]:
        goldens.append(json.loads((golden_dir / f"{gid}.json").read_text(encoding="utf-8")))
    generated = casegen.generate_cases(seed=args.seed, count=args.cases)

    lines: list[str] = []
    failures: list[dict] = []
    worst = Fraction(0)
    passed = 0
    exact_match_cases = 0
    golden_exact_match_cases = 0
    golden_exact_failures: list[dict] = []
    for golden in goldens:
        exact_errors = parity_lib.compare_main_to_expected(golden["input"], golden["expected"])
        if not exact_errors:
            golden_exact_match_cases += 1
        else:
            golden_exact_failures.append({"trade_id": golden["input"]["trade_id"], "errors": exact_errors})
    for group, cases in (("golden", [g["input"] for g in goldens]), ("generated", generated)):
        for case in cases:
            errors, case_worst = parity_lib.compare_case(case)
            worst = max(worst, case_worst)
            exact = case_worst == 0
            if exact:
                exact_match_cases += 1
            status = "PASS" if not errors else "FAIL"
            if not errors:
                passed += 1
            else:
                failures.append({"trade_id": case["trade_id"], "errors": errors})
            lines.append(
                f"{group}\t{case['trade_id']}\t{status}\t"
                f"exact={'yes' if exact else 'no'}\t"
                f"max_err={case_worst.numerator}/{case_worst.denominator}\t"
                f"oracle_sha256={parity_lib.canonical_hash(case)}"
            )

    total = len(goldens) + len(generated)
    report_sha = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    report = {
        "seed": args.seed,
        "golden_cases": len(goldens),
        "generated_cases": len(generated),
        "total_cases": total,
        "passed": passed,
        "failed": total - passed,
        "parity_percent": "100" if passed == total else str(round(passed / total * 100, 4)),
        "exact_match_cases": exact_match_cases,
        "golden_exact_match_cases": golden_exact_match_cases,
        "max_abs_error": parity_lib.fraction_to_decimal_string(worst),
        "max_abs_error_fraction": f"{worst.numerator}/{worst.denominator}",
        "tolerance": "1e-12",
        "report_sha256": report_sha,
        "failures": failures[:10],
        "golden_exact_failures": golden_exact_failures[:10],
    }
    print(json.dumps(report, indent=2))
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == total and golden_exact_match_cases == len(goldens) else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

## FILE: scripts/verify_release.py LINES 1-471 FILE_SHA256 bde45838b99175e697874c9534adafcf12b3dab5f3396be73a4c9d242e09a792 FILE_BYTES 21401

```text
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
```

## FILE: scripts/verify_review_coverage.py LINES 1-165 FILE_SHA256 dab85dc4b0495a1ff943e9add230cdb63e94235de6fc3cf1b29c6eb422f98953 FILE_BYTES 6180

```text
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
```

## FILE: src/frictionledger/__init__.py LINES 1-7 FILE_SHA256 058e1ca312e529d4a479b8b69c6d9eae977c9a800987205a688f7a27a306338e FILE_BYTES 197

```text
"""FrictionLedger package (P050).

Skeleton only (P050-T001). Data models land in P050-T002; the Decimal core
lands in P050-T003..T005. No business logic lives here yet.
"""

__version__ = "0.1.0"
```

## FILE: src/frictionledger/__main__.py LINES 1-6 FILE_SHA256 9cf533a268529992abf82ebcccd105e10a32747803d18f71d6d6cf36555904a9 FILE_BYTES 169

```text
"""Module entry point: python -m frictionledger validate|calculate|batch ... (§7.3)."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```
