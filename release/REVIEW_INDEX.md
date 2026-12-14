# REVIEW_INDEX — P050 FrictionLedger T011 independent review

- Git commit (base under review): `ab936260acee3a9894543d432bbacc76e0dfa01d`
- Inventory files: 83; total bytes: 706998
- Review packs: 22 (REVIEW_PACK_01.md, REVIEW_PACK_02.md, REVIEW_PACK_03.md, REVIEW_PACK_04.md, REVIEW_PACK_05.md, REVIEW_PACK_06.md, REVIEW_PACK_07.md, REVIEW_PACK_08.md, REVIEW_PACK_09.md, REVIEW_PACK_10.md, REVIEW_PACK_11.md, REVIEW_PACK_12.md, REVIEW_PACK_13.md, REVIEW_PACK_14.md, REVIEW_PACK_15.md, REVIEW_PACK_16.md, REVIEW_PACK_17.md, REVIEW_PACK_18.md, REVIEW_PACK_19.md, REVIEW_PACK_20.md, REVIEW_PACK_21.md, REVIEW_PACK_22.md)
- Reviewer: T012 freeze rebuild (final source incl. FIX-S01-S03 ab93626): packs rebuilt for GPT final review R1, read pending. Prior T011 second re-review read 20/20 packs of the ccff16a build (REVIEW_REPORT_REREVIEW2.md); that read does not transfer to rebuilt packs.
- Review date: 2026-12-14
- Coverage rule: every inventory file must appear in packs with full
  line coverage; `scripts/verify_review_coverage.py` enforces it.
- Read status: a pack counts as READ only when listed in
  `evidence/review/read_status.json` after the reviewer confirms
  reading it; filename presence alone is not read evidence (PLAN §12.1).

## Pack read status

| Pack | Status | Files (chunks) |
|---|---|---|
| REVIEW_PACK_01.md | UNREAD | .streamlit/config.toml:1-9, FINAL_REVIEW_BRIEF.md:1-171, LICENSE:1-21, README.md:1-185, THIRD_PARTY_NOTICES.md:1-76 |
| REVIEW_PACK_02.md | UNREAD | app.py:1-495, docs/ADR/ADR-001-spread-conventions.md:1-43, docs/DEDUPE_NOTE.md:1-41, docs/FR_EVIDENCE_MAP.md:1-42, examples/FL-A.json:1-33, examples/FL-B.json:1-33, examples/FL-C.json:1-33, examples/FL-D-stop.json:1-37 |
| REVIEW_PACK_03.md | UNREAD | examples/batch-100.json:1-1638 |
| REVIEW_PACK_04.md | UNREAD | examples/batch-100.json:1639-3278 |
| REVIEW_PACK_05.md | UNREAD | examples/batch-100.json:3279-3307, examples/schema/batch.schema.json:1-229, examples/schema/report.schema.json:1-282 |
| REVIEW_PACK_06.md | UNREAD | examples/schema/trade.schema.json:1-202, pyproject.toml:1-26, requirements.lock:1-43, scripts/benchmark_10k.py:1-208, scripts/build_release.py:1-165, scripts/build_review_packs.py:1-232 |
| REVIEW_PACK_07.md | UNREAD | scripts/capture_screenshots.py:1-300, scripts/gen_golden.py:1-138, scripts/hash_stability.py:1-101, scripts/offline_probe.py:1-424 |
| REVIEW_PACK_08.md | UNREAD | scripts/run_mutations.py:1-85, scripts/run_parity.py:1-103, scripts/verify_release.py:1-471, scripts/verify_review_coverage.py:1-165, src/frictionledger/__init__.py:1-7, src/frictionledger/__main__.py:1-6 |
| REVIEW_PACK_09.md | UNREAD | src/frictionledger/cli.py:1-164, src/frictionledger/core/__init__.py:1-1, src/frictionledger/core/fees.py:1-164, src/frictionledger/core/ledger.py:1-426 |
| REVIEW_PACK_10.md | UNREAD | src/frictionledger/core/prices.py:1-789, src/frictionledger/core/rounding.py:1-132 |
| REVIEW_PACK_11.md | UNREAD | src/frictionledger/core/sensitivity.py:1-400, src/frictionledger/core/stops.py:1-215, src/frictionledger/io/__init__.py:1-35, src/frictionledger/io/csv_export.py:1-73 |
| REVIEW_PACK_12.md | UNREAD | src/frictionledger/io/json_io.py:1-586, src/frictionledger/models.py:1-198 |
| REVIEW_PACK_13.md | UNREAD | src/frictionledger/validation.py:1-520, tests/golden/FL-A.json:1-62, tests/golden/FL-B.json:1-62, tests/golden/FL-C.json:1-62, tests/golden/FL-D.json:1-62, tests/golden/FL-E.json:1-62, tests/golden/FL-F.json:1-75, tests/golden/FL-G.json:1-75, tests/golden/FL-H.json:1-42 |
| REVIEW_PACK_14.md | UNREAD | tests/integration/test_batch_pipeline_e2e.py:1-164, tests/integration/test_cli_subprocess_e2e.py:1-118, tests/integration/test_fr_coverage_e2e.py:1-305, tests/integration/test_hash_stability_e2e.py:1-67, tests/integration/test_offline_guard_e2e.py:1-114, tests/integration/test_ui_flow_e2e.py:1-158, tests/oracle/casegen.py:1-90 |
| REVIEW_PACK_15.md | UNREAD | tests/oracle/fraction_oracle.py:1-373, tests/oracle/parity_lib.py:1-248 |
| REVIEW_PACK_16.md | UNREAD | tests/oracle/test_parity.py:1-305, tests/test_smoke.py:1-12, tests/unit/test_charts.py:1-155, tests/unit/test_cli.py:1-183, tests/unit/test_fees.py:1-218 |
| REVIEW_PACK_17.md | UNREAD | tests/unit/test_fix_s01_s03.py:1-203, tests/unit/test_fix_t011_235.py:1-445 |
| REVIEW_PACK_18.md | UNREAD | tests/unit/test_fix_t011_6789.py:1-531, tests/unit/test_fla_full.py:1-108, tests/unit/test_io.py:1-375 |
| REVIEW_PACK_19.md | UNREAD | tests/unit/test_ledger.py:1-238, tests/unit/test_precision.py:1-290, tests/unit/test_prices.py:1-191, tests/unit/test_rounding.py:1-209 |
| REVIEW_PACK_20.md | UNREAD | tests/unit/test_sensitivity.py:1-277, tests/unit/test_stops.py:1-400 |
| REVIEW_PACK_21.md | UNREAD | tests/unit/test_ui_helpers.py:1-439, tests/unit/test_validation.py:1-202, ui/__init__.py:1-1, ui/charts.py:1-173 |
| REVIEW_PACK_22.md | UNREAD | ui/components.py:1-679 |

## Inventory (all files under review)

| Path | Category | Owner task | Bytes | Lines | SHA-256 | Packs |
|---|---|---|---:|---:|---|---|
| `.streamlit/config.toml` | key-config | P050-T008 | 242 | 9 | `0e4d491ea08e6975f83616772111d1c068af6489662a19cd7717d360ce1693ca` | REVIEW_PACK_01.md |
| `FINAL_REVIEW_BRIEF.md` | documentation | P050-T012 | 10860 | 171 | `74559b54633b9ef11d61cd7eb2ce4271da14a21f1685c6a33af8ea49ec82dd05` | REVIEW_PACK_01.md |
| `LICENSE` | documentation | P050-T012 | 1084 | 21 | `242dbb862efd68948d76b262f04497b3a6f30c51f224c4452d2013c35d8fe4e3` | REVIEW_PACK_01.md |
| `README.md` | documentation | P050-T012 | 8786 | 185 | `093f9f1b3591fcc4179239ca86ec7f38a2c94a14483b25088f55b72304036442` | REVIEW_PACK_01.md |
| `THIRD_PARTY_NOTICES.md` | documentation | P050-T012 | 4335 | 76 | `9c209fd4ade7cb30c357bf6924f8bfce3ae5cb50196afe66a9064f58c67f261a` | REVIEW_PACK_01.md |
| `app.py` | business-source | P050-T008 | 17725 | 495 | `6a475532e432e5c06c0afc86bebc10292eb5ea9344ae85a341f78e376577feb9` | REVIEW_PACK_02.md |
| `docs/ADR/ADR-001-spread-conventions.md` | documentation | P050-T002 | 2191 | 43 | `0d3fbf4f15e081ab2d71d9b819cabbf328daa4b763486097fa76ae318ab3cd24` | REVIEW_PACK_02.md |
| `docs/DEDUPE_NOTE.md` | documentation | P050-T002 | 2591 | 41 | `dbcdde436123872194f4ffdd3efb5b9969a7d8ef0c9f0a7233526a6351938c84` | REVIEW_PACK_02.md |
| `docs/FR_EVIDENCE_MAP.md` | documentation | P050-T010 | 6540 | 42 | `a75b6e8ef1ba1142ebb058efbc22e16539bf82fc25e491cf8be459e72fe767b4` | REVIEW_PACK_02.md |
| `examples/FL-A.json` | example-input | P050-T002/T006 | 662 | 33 | `71ff4651f584b4317e726d6dcb3a1886eb23c52a8393dab1f14a4a35551128a0` | REVIEW_PACK_02.md |
| `examples/FL-B.json` | example-input | P050-T002/T006 | 663 | 33 | `d5cd9aae8562d9bc941f7a71517fe8445afd01450be6fbba32199189b4dc33f9` | REVIEW_PACK_02.md |
| `examples/FL-C.json` | example-input | P050-T002/T006 | 667 | 33 | `4b7a044245d74d7b5cbc6d5d580eedc1f21284dcd3c058c3fae78c56a891ff88` | REVIEW_PACK_02.md |
| `examples/FL-D-stop.json` | example-input | P050-T002/T006 | 734 | 37 | `e7608a017d2a46a5e8545b6efd2a16e864206b33c71454b22ff27d599b468ce3` | REVIEW_PACK_02.md |
| `examples/batch-100.json` | example-input | P050-T002/T006 | 80653 | 3307 | `395042c3d404ca9342f75eac5551cc1c2ce150380c2ca2469a3c1b4ff07ae84b` | REVIEW_PACK_03.md, REVIEW_PACK_04.md, REVIEW_PACK_05.md |
| `examples/schema/batch.schema.json` | schema | P050-T002 | 11944 | 229 | `b4f1e3f0b12a80e05cc11f674c385fbadde46202fdb11cbb973e147621d5d3ef` | REVIEW_PACK_05.md |
| `examples/schema/report.schema.json` | schema | P050-T002 | 17285 | 282 | `c15f635eca43ab29ab2f238616478149a7db0ff3bf9f085103c3331885ee8465` | REVIEW_PACK_05.md |
| `examples/schema/trade.schema.json` | schema | P050-T002 | 10206 | 202 | `d03bed02a6bb2d3ae8cdd545d133e0ede7a68ded955ed81660f6a26e075cf603` | REVIEW_PACK_06.md |
| `pyproject.toml` | key-config | P050-T001 | 600 | 26 | `4fc005c95eb50192cfd9c9d078e84f3f2b4fd26bb926e08a50a4079d35351bf3` | REVIEW_PACK_06.md |
| `requirements.lock` | dependency-lock | P050-T001 | 978 | 43 | `10acb79eef02048bf6593a82433e3f549b0dcabf802638f3ce769a744cb5611d` | REVIEW_PACK_06.md |
| `scripts/benchmark_10k.py` | tooling | P050-T007/T010/T011 | 7467 | 208 | `c8ea28859d14f7d8d1906f9154ba280553e025c771096a8278f298965f7e2dd7` | REVIEW_PACK_06.md |
| `scripts/build_release.py` | tooling | P050-T007/T010/T011 | 5316 | 165 | `9455a012477b790c7fb31fcd3efd4800687561a97925394bb2483415b2fdb8e8` | REVIEW_PACK_06.md |
| `scripts/build_review_packs.py` | tooling | P050-T007/T010/T011 | 10068 | 232 | `b9c7235cb9da1a8bf4a061e10c30c565e8cd23208b2d0aae5af4970bb7e2b054` | REVIEW_PACK_06.md |
| `scripts/capture_screenshots.py` | tooling | P050-T007/T010/T011 | 12379 | 300 | `b1e65d2a8fc122f44671717f5cdcecbb080806f98628b9094f59650be76d9850` | REVIEW_PACK_07.md |
| `scripts/gen_golden.py` | tooling | P050-T007/T010/T011 | 5839 | 138 | `abbd373d49a8d9cdde8d0dde9e02dc2406c395f537b6a5a1618fc5f130650da5` | REVIEW_PACK_07.md |
| `scripts/hash_stability.py` | tooling | P050-T007/T010/T011 | 3212 | 101 | `897cd193f433e6007ecc707abb6fb4b131e65728ad98a0b8bed3309fda19124f` | REVIEW_PACK_07.md |
| `scripts/offline_probe.py` | tooling | P050-T007/T010/T011 | 16546 | 424 | `dca1dc068723ebf3c0a5d5e648c7b2f60b2baacb8989909d75b38a1aa46e60ae` | REVIEW_PACK_07.md |
| `scripts/run_mutations.py` | tooling | P050-T007/T010/T011 | 3297 | 85 | `df39cee248bea50a9577cbda7b14906ef110e9be68cea595b3c24d80963e4cf6` | REVIEW_PACK_08.md |
| `scripts/run_parity.py` | tooling | P050-T007/T010/T011 | 4122 | 103 | `8e57e0d22a2dccb25c7788f73a111b5f5c5cf2237da73d99fe0056a8c9ce98a9` | REVIEW_PACK_08.md |
| `scripts/verify_release.py` | tooling | P050-T007/T010/T011 | 21401 | 471 | `bde45838b99175e697874c9534adafcf12b3dab5f3396be73a4c9d242e09a792` | REVIEW_PACK_08.md |
| `scripts/verify_review_coverage.py` | tooling | P050-T007/T010/T011 | 6180 | 165 | `dab85dc4b0495a1ff943e9add230cdb63e94235de6fc3cf1b29c6eb422f98953` | REVIEW_PACK_08.md |
| `src/frictionledger/__init__.py` | business-source | P050-T001 | 197 | 7 | `058e1ca312e529d4a479b8b69c6d9eae977c9a800987205a688f7a27a306338e` | REVIEW_PACK_08.md |
| `src/frictionledger/__main__.py` | business-source | P050-T006 | 169 | 6 | `9cf533a268529992abf82ebcccd105e10a32747803d18f71d6d6cf36555904a9` | REVIEW_PACK_08.md |
| `src/frictionledger/cli.py` | business-source | P050-T006 | 6176 | 164 | `438b3c916d6dff1b77bb36ddbdf49cec6c5f2b22b48df9fc6995f10ceae41924` | REVIEW_PACK_09.md |
| `src/frictionledger/core/__init__.py` | business-source | P050-T003 | 82 | 1 | `e3e54e5889b466307ce599b5660383a0b5ea7888dfc3e74801a49716e8ac6250` | REVIEW_PACK_09.md |
| `src/frictionledger/core/fees.py` | business-source | P050-T004 | 6734 | 164 | `3bc4b649de6034fa5a66abc7ec3dcf8798b952b6d53daec1b830de02d7ced0f5` | REVIEW_PACK_09.md |
| `src/frictionledger/core/ledger.py` | business-source | P050-T003 | 15472 | 426 | `282c74428ad92920dd20382d129acc656910cab0d7f07c82314136ca367849ed` | REVIEW_PACK_09.md |
| `src/frictionledger/core/prices.py` | business-source | P050-T003 | 28581 | 789 | `9b394ff7c0950d6b6d97f339ba5f07af201af8b703503b295604a3e4e6e643ca` | REVIEW_PACK_10.md |
| `src/frictionledger/core/rounding.py` | business-source | P050-T004 | 5237 | 132 | `75377f11295e4be8aba9d3ba22945c7d8d52ea42629024e80cba8b68310f2ade` | REVIEW_PACK_10.md |
| `src/frictionledger/core/sensitivity.py` | business-source | P050-T009 | 14013 | 400 | `d687db5bc9d4b4824dd61d945bd9d8ab14c3d28a3d041b0316a8cd29b30464a8` | REVIEW_PACK_11.md |
| `src/frictionledger/core/stops.py` | business-source | P050-T005 | 8110 | 215 | `a42ee9fed2d8c10acecad14bca59b1801e726e5809c0f5abe1614f4ae76a749e` | REVIEW_PACK_11.md |
| `src/frictionledger/io/__init__.py` | business-source | P050-T006 | 790 | 35 | `3884aed35a8f5a339deb896494970df5562534a9ed6709db0a766c5a56ddd293` | REVIEW_PACK_11.md |
| `src/frictionledger/io/csv_export.py` | business-source | P050-T006 | 2243 | 73 | `0a9254349d16889a4eba5bfaa2fe993dbc0f6f787498ae8f68ec6a0401a5df0e` | REVIEW_PACK_11.md |
| `src/frictionledger/io/json_io.py` | business-source | P050-T006 | 24432 | 586 | `ddfae30e58469ebafdb954e6b270c9b63cffb94c8e898e63e19a5422d20cade8` | REVIEW_PACK_12.md |
| `src/frictionledger/models.py` | business-source | P050-T002 | 5545 | 198 | `5ce973aada17883670775825ddde5235e9a034ab6fe70664d3a0ba614148f5ed` | REVIEW_PACK_12.md |
| `src/frictionledger/validation.py` | business-source | P050-T002 | 23536 | 520 | `2e635476fedc60a151a3bd851808ab8c97aada1b5126dab66424707b07ed08e2` | REVIEW_PACK_13.md |
| `tests/golden/FL-A.json` | golden | P050-T007 | 1712 | 62 | `dbfd1b80a412831d090fe3bb7429ab644b98afa1c15c514e4f6274d8c300c788` | REVIEW_PACK_13.md |
| `tests/golden/FL-B.json` | golden | P050-T007 | 1714 | 62 | `c007effac8fc800539e164dd9a61e1a0af6597ba5093cc8538b9fc5fc1001630` | REVIEW_PACK_13.md |
| `tests/golden/FL-C.json` | golden | P050-T007 | 1734 | 62 | `7471b23ec65a5674d313545d0ad1129e325084ad30e2555cf90f5e97d8c5c585` | REVIEW_PACK_13.md |
| `tests/golden/FL-D.json` | golden | P050-T007 | 1747 | 62 | `618236ecf6961db7be3acd0335bc96c230450afcd7f9904ee025146aea904a45` | REVIEW_PACK_13.md |
| `tests/golden/FL-E.json` | golden | P050-T007 | 1755 | 62 | `db0920c8de78fbd7f3d9f36346e0de27b78c9a521783a67a8016f4c9b96fbf71` | REVIEW_PACK_13.md |
| `tests/golden/FL-F.json` | golden | P050-T007 | 2102 | 75 | `08aa5eae5502cd6fd29a355ec803698aab7fc7a85931f4b880dbaf3126bd85ef` | REVIEW_PACK_13.md |
| `tests/golden/FL-G.json` | golden | P050-T007 | 2123 | 75 | `cfb9b2c21866cba205a8cfe357a88e6d6f240f2035b9106d96a1587d32cc87f4` | REVIEW_PACK_13.md |
| `tests/golden/FL-H.json` | golden | P050-T007 | 966 | 42 | `184f8a76f9a98263dde50d66fa1bc500b6d84d7bdbf84f622c34e02aa18c1ea1` | REVIEW_PACK_13.md |
| `tests/integration/test_batch_pipeline_e2e.py` | test | P050-T010 | 5854 | 164 | `cfe688bab4056d15d38d3e2bc640cf30a57f57094e5f9cbef914d4673e5e6d78` | REVIEW_PACK_14.md |
| `tests/integration/test_cli_subprocess_e2e.py` | test | P050-T010 | 4080 | 118 | `f12ae08ad11c00b94c6170808d25cce143749edc1bfed9df2154c94451701f83` | REVIEW_PACK_14.md |
| `tests/integration/test_fr_coverage_e2e.py` | test | P050-T010 | 11843 | 305 | `cd918ed83a023c6d457ea3289bdb38e73c64e87a37c900528ab98a96f4a500d5` | REVIEW_PACK_14.md |
| `tests/integration/test_hash_stability_e2e.py` | test | P050-T010 | 2065 | 67 | `0ac9119a4bc53aa3ba5d2c97d7fb86f04bae4a6e6f2806f7574bb41b25ffb2d8` | REVIEW_PACK_14.md |
| `tests/integration/test_offline_guard_e2e.py` | test | P050-T010 | 4290 | 114 | `8245be69dbad63aad41544aa7719134357e19dcf50f6eb9cea2f65b61561751f` | REVIEW_PACK_14.md |
| `tests/integration/test_ui_flow_e2e.py` | test | P050-T010 | 5330 | 158 | `621cb18e299caf1a9186c216ab6fcf8d2ebaf2737c6fbc4a14129a779ffd3e7a` | REVIEW_PACK_14.md |
| `tests/oracle/casegen.py` | oracle | P050-T007 | 3266 | 90 | `54ff9c1d1d5709bc4e6f133aa243c3bea89a930652ccb0cf31e94faf655ea157` | REVIEW_PACK_14.md |
| `tests/oracle/fraction_oracle.py` | oracle | P050-T007 | 16372 | 373 | `93839499aaa55f2576ab2b91d135d4e24f2be2f791f11f4a50c763d7a7b2c0fb` | REVIEW_PACK_15.md |
| `tests/oracle/parity_lib.py` | oracle | P050-T007 | 10992 | 248 | `266739f6cb2ec3fd2551dcb5b4acdebe7802a8355b1fa424befe6d702156a35c` | REVIEW_PACK_15.md |
| `tests/oracle/test_parity.py` | oracle | P050-T007 | 13053 | 305 | `1457a70022a78ecd0ba6b6557b778090c97248f05c58f077e6b30c070f6a8853` | REVIEW_PACK_16.md |
| `tests/test_smoke.py` | test | P050-T001 | 316 | 12 | `c95067abce84ed08752d7cf21d7ef5c4f6b99d9e9a14a645c8e31282184d1da8` | REVIEW_PACK_16.md |
| `tests/unit/test_charts.py` | test | P050-T003..T009 | 5744 | 155 | `7f54e8ed7a2e35ba0145341721827443ae53df4a242efa8404132d47c8bb854c` | REVIEW_PACK_16.md |
| `tests/unit/test_cli.py` | test | P050-T003..T009 | 5994 | 183 | `a4c1aaf6f92d71b753e38a47d36d726f9d3209c10c912c89c5b0e85de068ebc8` | REVIEW_PACK_16.md |
| `tests/unit/test_fees.py` | test | P050-T003..T009 | 8062 | 218 | `169ebf4b60a5e18c202757786721844c411ace4f1354c857be3719f9585082b6` | REVIEW_PACK_16.md |
| `tests/unit/test_fix_s01_s03.py` | test | P050-T003..T009 | 7686 | 203 | `76b1740ccbd677146b44687c604cbfb433f390e7fccab00ecada0b71bfdf770c` | REVIEW_PACK_17.md |
| `tests/unit/test_fix_t011_235.py` | test | P050-T003..T009 | 16146 | 445 | `5a03d3f486c8811eca42da4aaa4ccc9b3b394e06c134d5d13d994395b46f98ef` | REVIEW_PACK_17.md |
| `tests/unit/test_fix_t011_6789.py` | test | P050-T003..T009 | 18735 | 531 | `2be4a242281fd0cf47d29db39d9d9a82705d0a37f3b352c49ed6505070db6b46` | REVIEW_PACK_18.md |
| `tests/unit/test_fla_full.py` | test | P050-T003..T009 | 5010 | 108 | `261546982c1035833adcab1052479b6ea602dd09971f42dcea18534ec2dfe4a7` | REVIEW_PACK_18.md |
| `tests/unit/test_io.py` | test | P050-T003..T009 | 14083 | 375 | `cf0e5bc9d1eb15f0c120f3c17a1f0a6492be85ba311ea0c5b669ddbc7f7a3b46` | REVIEW_PACK_18.md |
| `tests/unit/test_ledger.py` | test | P050-T003..T009 | 9614 | 238 | `ce37897048a4de3bcd54d090f5579828802339756e33de398eb9065051106a05` | REVIEW_PACK_19.md |
| `tests/unit/test_precision.py` | test | P050-T003..T009 | 10556 | 290 | `3932bb4f3a0bdd66d7e740ba94ac0700cc839c69a65669f0f4c38a97e6ceac6d` | REVIEW_PACK_19.md |
| `tests/unit/test_prices.py` | test | P050-T003..T009 | 7680 | 191 | `8d025440ad5924d4163d1927bdaa076bf03ac9c10d4304d3f85ed993d02379d4` | REVIEW_PACK_19.md |
| `tests/unit/test_rounding.py` | test | P050-T003..T009 | 7733 | 209 | `97e635c09cb42b47e783c8accc42c9ef9444934fc9f512bfe18bf8d1e552bc73` | REVIEW_PACK_19.md |
| `tests/unit/test_sensitivity.py` | test | P050-T003..T009 | 10078 | 277 | `0e59fcaedf483c544765728c553b4e80a5b0953aa2060b00d10af87b8336ba15` | REVIEW_PACK_20.md |
| `tests/unit/test_stops.py` | test | P050-T003..T009 | 16699 | 400 | `6ca9591c26da46611b737b5268f300515ee073c2314270f316d82bc9f53f8dd0` | REVIEW_PACK_20.md |
| `tests/unit/test_ui_helpers.py` | test | P050-T003..T009 | 16320 | 439 | `2072603f3dc7382b9f56e842068e3e2591d42e32768717e9d2a6cfb13b5aba70` | REVIEW_PACK_21.md |
| `tests/unit/test_validation.py` | test | P050-T003..T009 | 7359 | 202 | `eae32ffb67a10abee331ce091b02dea7c8f1975ccd07dc8133d48c23ca35b1d0` | REVIEW_PACK_21.md |
| `ui/__init__.py` | business-source | P050-T008 | 63 | 1 | `2e8204c6ac487444347c91260a8ddc04753ff6d59c68a80d75fb859124c23729` | REVIEW_PACK_21.md |
| `ui/charts.py` | business-source | P050-T009 | 6618 | 173 | `ba3c4a20b595d1085d86bc0b181abc524e0b0bc3a6c1887030445f26a7783ec9` | REVIEW_PACK_21.md |
| `ui/components.py` | business-source | P050-T008 | 25614 | 679 | `0d46e31e0b6158ccabb65cc7d4ad7d62c6933d334c82df93c79a2091ab39d583` | REVIEW_PACK_22.md |

## Key config / dependency lock / schema / Golden / Oracle

| Path | Category | Bytes | SHA-256 |
|---|---|---:|---|
| `.streamlit/config.toml` | key-config | 242 | `0e4d491ea08e6975f83616772111d1c068af6489662a19cd7717d360ce1693ca` |
| `examples/schema/batch.schema.json` | schema | 11944 | `b4f1e3f0b12a80e05cc11f674c385fbadde46202fdb11cbb973e147621d5d3ef` |
| `examples/schema/report.schema.json` | schema | 17285 | `c15f635eca43ab29ab2f238616478149a7db0ff3bf9f085103c3331885ee8465` |
| `examples/schema/trade.schema.json` | schema | 10206 | `d03bed02a6bb2d3ae8cdd545d133e0ede7a68ded955ed81660f6a26e075cf603` |
| `pyproject.toml` | key-config | 600 | `4fc005c95eb50192cfd9c9d078e84f3f2b4fd26bb926e08a50a4079d35351bf3` |
| `requirements.lock` | dependency-lock | 978 | `10acb79eef02048bf6593a82433e3f549b0dcabf802638f3ce769a744cb5611d` |
| `tests/golden/FL-A.json` | golden | 1712 | `dbfd1b80a412831d090fe3bb7429ab644b98afa1c15c514e4f6274d8c300c788` |
| `tests/golden/FL-B.json` | golden | 1714 | `c007effac8fc800539e164dd9a61e1a0af6597ba5093cc8538b9fc5fc1001630` |
| `tests/golden/FL-C.json` | golden | 1734 | `7471b23ec65a5674d313545d0ad1129e325084ad30e2555cf90f5e97d8c5c585` |
| `tests/golden/FL-D.json` | golden | 1747 | `618236ecf6961db7be3acd0335bc96c230450afcd7f9904ee025146aea904a45` |
| `tests/golden/FL-E.json` | golden | 1755 | `db0920c8de78fbd7f3d9f36346e0de27b78c9a521783a67a8016f4c9b96fbf71` |
| `tests/golden/FL-F.json` | golden | 2102 | `08aa5eae5502cd6fd29a355ec803698aab7fc7a85931f4b880dbaf3126bd85ef` |
| `tests/golden/FL-G.json` | golden | 2123 | `cfb9b2c21866cba205a8cfe357a88e6d6f240f2035b9106d96a1587d32cc87f4` |
| `tests/golden/FL-H.json` | golden | 966 | `184f8a76f9a98263dde50d66fa1bc500b6d84d7bdbf84f622c34e02aa18c1ea1` |
| `tests/oracle/casegen.py` | oracle | 3266 | `54ff9c1d1d5709bc4e6f133aa243c3bea89a930652ccb0cf31e94faf655ea157` |
| `tests/oracle/fraction_oracle.py` | oracle | 16372 | `93839499aaa55f2576ab2b91d135d4e24f2be2f791f11f4a50c763d7a7b2c0fb` |
| `tests/oracle/parity_lib.py` | oracle | 10992 | `266739f6cb2ec3fd2551dcb5b4acdebe7802a8355b1fa424befe6d702156a35c` |
| `tests/oracle/test_parity.py` | oracle | 13053 | `1457a70022a78ecd0ba6b6557b778090c97248f05c58f077e6b30c070f6a8853` |

## Coverage summary

- Should-review files: 83
- Files present in packs: 83
- Packs read: 0/22
- Hash consistency and full line coverage are machine-checked by
  `python scripts/verify_review_coverage.py` (exit 0 = 100%).
