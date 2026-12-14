# FR01–FR12 evidence map (P050-T010)

Every functional requirement of PROJECT_BOOK §3.1 points at
automated tests. The primary evidence is the T010 integration
suite under `tests/integration/` (one named test per FR, plus
pipeline/UI/offline/hash end-to-end tests); supporting unit and
oracle tests from T002–T009 are listed per row. Verification IDs
(V01–V14, PROJECT_BOOK §11) are cross-referenced where they apply.

| FR | Requirement (§3.1) | Integration evidence (`tests/integration/`) | Supporting tests | V |
|---|---|---|---|---|
| FR01 | LONG / SHORT directions | `test_fr_coverage_e2e.py::test_fr01_long_and_short_directions`; `test_batch_pipeline_e2e.py::test_fr09_batch100_loads_and_calculates` (batch mixes both sides) | `test_fl_b_short_mirrors_fl_a`, `test_fl_b_short_full_table_default_path`, `test_fill_direction_signs`, oracle parity | V02, V05 |
| FR02 | One complete round trip (entry leg + exit leg) | `test_fr_coverage_e2e.py::test_fr02_round_trip_entry_and_exit_legs` (§8.1 fills 100.15 / 99.85) | `test_fla_round_trip`, `test_fl_a_full_table_section_8_1_default_path` | V01, V03 |
| FR03 | Quantity, multiplier, currency, mids, optional tick size | `test_fr_coverage_e2e.py::test_fr03_quantity_multiplier_currency_mid_and_tick` | `test_buy_rounds_up_to_tick`, `test_fills_on_tick_accrue_no_rounding_cost`, `test_currency_decimals_range` | V07 |
| FR04 | QUOTE_WIDTH and PER_FILL_ADVERSE spread conventions | `test_fr_coverage_e2e.py::test_fr04_both_spread_conventions` (§8.1 friction 4 vs §8.2 friction 6); `test_ui_flow_e2e.py::test_fr12_ui_convention_switch_recomputes` | `test_compare_spread_conventions_side_by_side`, `test_convention_comparison_rows_match_section_8_2` | V04 |
| FR05 | Per-leg spread bps and slippage bps inputs | `test_fr_coverage_e2e.py::test_fr05_per_leg_spread_and_slippage_inputs` (entry change leaves exit costs untouched) | `test_cost_formulas_use_leg_mid_and_bps`, `test_adverse_rate_combines_spread_and_slippage` | V02 |
| FR06 | Per-leg commission: fixed, per-unit, notional rate, minimum | `test_fr_coverage_e2e.py::test_fr06_per_leg_commission_schedule_components` (all four components; minimum binds) | `test_all_components_combine`, `test_entry_and_exit_use_their_own_schedules`, `test_fee_rounding_uses_half_up_at_half_cent` | V02 |
| FR07 | Itemized outputs: spread, slippage, tick rounding, both commissions | `test_fr_coverage_e2e.py::test_fr07_itemized_cost_outputs` (six lines sum to total friction; JSON + CSV fields) | `test_conservation_and_component_sum`, `test_csv_fla_values_and_file_round_trip` | V03 |
| FR08 | Stop-loss percent with ENTRY_MID / ENTRY_FILL anchors | `test_fr_coverage_e2e.py::test_fr08_stop_anchors_entry_mid_and_entry_fill` (ENTRY_MID trigger invariant, ENTRY_FILL moves); `test_ui_flow_e2e.py::test_fr12_ui_stop_enable_shows_both_anchors` | `test_entry_mid_trigger_invariant_to_entry_costs_but_net_moves`, `test_entry_fill_trigger_moves_with_entry_fill`, `test_fl_d_entry_mid_full_stop_ledger`, `test_fl_d_entry_fill_full_stop_ledger` | V06 |
| FR09 | Single calculation; batch JSON up to 10,000 trades | `test_batch_pipeline_e2e.py::test_fr09_batch100_loads_and_calculates`; `test_batch_pipeline_e2e.py::test_fr09_batch_limit_10000_accepted_10001_rejected`; `test_fr_coverage_e2e.py::test_fr09_single_and_batch_calculation`; `scripts/benchmark_10k.py` (10,000 trades calculated) | `test_batch_exactly_10000_accepted_by_parser`, `test_batch_over_10000_rejected` | V09, V13 |
| FR10 | JSON report and CSV ledger export | `test_batch_pipeline_e2e.py::test_fr10_batch100_json_export_reread_identical`; `test_batch_pipeline_e2e.py::test_fr10_batch100_csv_export_reread_consistent`; `test_batch_pipeline_e2e.py::test_fr10_batch100_exports_byte_deterministic`; `test_cli_subprocess_e2e.py::test_fr10_cli_batch_subprocess_exports`; `test_fr_coverage_e2e.py::test_fr10_json_and_csv_export` | `test_csv_header_and_row_count`, `test_atomic_write_creates_dirs_and_leaves_no_temp` | V12, V13 |
| FR11 | Cost scenario sensitivity comparison and interactive charts | `test_fr_coverage_e2e.py::test_fr11_sensitivity_matrix_and_export`; `test_ui_flow_e2e.py::test_fr12_ui_default_fl_a_full_flow` (sensitivity section rendered) | `test_fl_a_default_grid_cell_20_5_nets_minus_4`, `test_every_cell_matches_direct_core_recomputation`, `test_apptest_shows_waterfall_and_sensitivity_sections` | V11 |
| FR12 | CLI and local Streamlit UI; runs without network | `test_cli_subprocess_e2e.py` (all 7 subprocess tests); `test_ui_flow_e2e.py` (all 6 AppTest flow tests); `test_offline_guard_e2e.py` (all 3 offline tests); `scripts/offline_probe.py`; `scripts/capture_screenshots.py` (browser request log) | `test_apptest_default_load_shows_fl_a_kpis`, `test_apptest_convention_switch_recomputes` | V10, V11, V13 |

## V01–V14 evidence locations

| V | Gate | Evidence |
|---|---|---|
| V01 | 8 golden samples vs Fraction oracle | `tests/oracle/test_parity.py::test_golden_main_vs_oracle_parity`, `test_golden_expected_matches_oracle`; `evidence/tests/parity_1000.log` |
| V02 | 1,000 fixed-seed parity cases | `scripts/run_parity.py --seed 20261129 --cases 1000`; `evidence/tests/parity_1000.log` |
| V03 | Conservation `gross - net == total_friction` | `test_batch_pipeline_e2e.py::test_v03_batch100_conservation_every_row`; benchmark asserts all 10,000 rows |
| V04 | Both spread semantics vs definitions | FR04 tests above; oracle parity per convention |
| V05 | LONG/SHORT mirror symmetry | FR01 tests above |
| V06 | Stop anchors | FR08 tests above |
| V07 | Tick rounding direction, non-negative rounding cost | FR03 tests above; `tests/unit/test_rounding.py` |
| V08 | 8 semantic mutations killed | `scripts/run_mutations.py`; `evidence/tests/mutations.log` |
| V09 | 10,000 trades ≤ 3 s | `scripts/benchmark_10k.py`; `evidence/performance/BENCHMARK.md` |
| V10 | Offline UI flow, no external requests | `scripts/offline_probe.py`; `evidence/offline/OFFLINE_REPORT.md`; `evidence/screenshots/request_log.json` |
| V11 | ≥5 browser screenshots | `scripts/capture_screenshots.py`; `evidence/screenshots/SCREENSHOTS.md` |
| V12 | 100-run canonical SHA-256 identical | `tests/integration/test_hash_stability_e2e.py`; `scripts/hash_stability.py`; `evidence/tests/hash_stability.log` |
| V13 | CLI validate/calculate/batch/CSV | `tests/integration/test_cli_subprocess_e2e.py`; `evidence/tests/cli_e2e.log` |
| V14 | Delivery integrity | `scripts/verify_release.py` (structural layer at T010; manifest layer at T012); `evidence/tests/verify_release.log` |
