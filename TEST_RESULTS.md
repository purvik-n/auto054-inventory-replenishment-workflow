# Test Results — AUTO-054 Inventory Replenishment Draft Workflow

**Run Date:** 2026-12-12  
**Command:** `python -m pytest -v`  
**Environment:** Python 3.11.9, pytest 8.0.0, Streamlit 1.68.0, Windows 11  
**Result:** **45 passed, 0 failed** in 5.74s

---

## Acceptance Check Coverage

| Acceptance Check / Rule | Test Function(s) | Outcome |
|---|---|---|
| Accept JSON & CSV events; reject malformed files/missing columns without crashing | `test_parse_valid_json_array_and_wrapped_object`, `test_parse_valid_csv_with_bom_and_whitespace_headers`, `test_parse_malformed_or_missing_columns_raises_without_crashing` (9 cases), `test_bad_row_does_not_stop_batch_and_malformed_file_logs_safely` | PASSED |
| Validate `event_id`, SKU (`STN-0001`), `product_name`, `quantity >= 0`, `threshold > 0` | `test_sku_format_validation` (9 cases), `test_quantity_and_threshold_whole_number_bounds` (13 cases), `test_missing_event_id_and_product_name_and_bad_simulate_failure` | PASSED |
| Low stock (`qty <= threshold`, including boundary `qty == threshold`) creates `PENDING` draft with `(2 * threshold) - quantity` | `test_low_stock_and_boundary_logic`, `test_calculate_reorder_quantity_formula`, `test_low_stock_boundary_and_healthy_stock` | PASSED |
| Healthy stock (`qty > threshold`) creates no draft | `test_low_stock_boundary_and_healthy_stock`, `test_builtin_sample_datasets_and_reset_end_to_end` | PASSED |
| Template-based draft summary (no LLM, no external message) | `test_template_draft_summary_contains_required_details_and_safety_notice` | PASSED |
| Duplicate `event_id` creates no new draft across batches & simulated restarts | `test_duplicate_persists_across_app_restart_and_conflict_logged` | PASSED |
| Conflicting payload for same `event_id` logged as `CONFLICT` | `test_duplicate_persists_across_app_restart_and_conflict_logged` | PASSED |
| Simulated failure rolls back atomically (no partial draft/processed row) and allows retry | `test_simulated_failure_rolls_back_atomically_and_allows_retry`, `test_fingerprint_ignores_simulate_failure_but_detects_payload_changes` | PASSED |
| One bad row does not stop the rest of the batch | `test_bad_row_does_not_stop_batch_and_malformed_file_logs_safely` | PASSED |
| Human Approve/Reject updates status & timestamp, logs decision, exports CSV, resets demo | `test_human_approve_reject_and_csv_export`, `test_ui_sample_load_approve_reject_and_reset`, `test_builtin_sample_datasets_and_reset_end_to_end` | PASSED |

---

## Verbatim `pytest` Output

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-8.0.0, pluggy-1.6.0 -- C:\Program Files\Python311\python.exe
cachedir: .pytest_cache
rootdir: D:\Java Program\intern
plugins: anyio-4.16.0
collecting ... collected 45 items

tests/test_processor_and_persistence.py::test_low_stock_boundary_and_healthy_stock PASSED [  2%]
tests/test_processor_and_persistence.py::test_duplicate_persists_across_app_restart_and_conflict_logged PASSED [  4%]
tests/test_processor_and_persistence.py::test_simulated_failure_rolls_back_atomically_and_allows_retry PASSED [  6%]
tests/test_processor_and_persistence.py::test_bad_row_does_not_stop_batch_and_malformed_file_logs_safely PASSED [  8%]
tests/test_processor_and_persistence.py::test_human_approve_reject_and_csv_export PASSED [ 11%]
tests/test_processor_and_persistence.py::test_builtin_sample_datasets_and_reset_end_to_end PASSED [ 13%]
tests/test_rules.py::test_low_stock_and_boundary_logic PASSED            [ 15%]
tests/test_rules.py::test_calculate_reorder_quantity_formula PASSED      [ 17%]
tests/test_rules.py::test_template_draft_summary_contains_required_details_and_safety_notice PASSED [ 20%]
tests/test_rules.py::test_fingerprint_ignores_simulate_failure_but_detects_payload_changes PASSED [ 22%]
tests/test_ui_apptest.py::test_ui_sample_load_approve_reject_and_reset PASSED [ 24%]
tests/test_validation.py::test_parse_valid_json_array_and_wrapped_object PASSED [ 26%]
tests/test_validation.py::test_parse_valid_csv_with_bom_and_whitespace_headers PASSED [ 28%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[-empty.json] PASSED [ 31%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[{bad json-broken.json] PASSED [ 33%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[{"wrong_key": []}-wrong_shape.json] PASSED [ 35%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[[]-empty_list.json] PASSED [ 37%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[123-scalar.json] PASSED [ 40%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[event_id,sku,product_name\nE1,STN-0001,Pen\n-missing_cols.csv] PASSED [ 42%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[event_id,sku,product_name,quantity,threshold\n-header_only.csv] PASSED [ 44%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[E1,STN-0001,Pen,1,5-events.txt] PASSED [ 46%]
tests/test_validation.py::test_parse_malformed_or_missing_columns_raises_without_crashing[\xff\xfe\x00\x00-invalid_utf8.csv] PASSED [ 48%]
tests/test_validation.py::test_sku_format_validation[STN-0001-True] PASSED [ 51%]
tests/test_validation.py::test_sku_format_validation[STN-9999-True] PASSED [ 53%]
tests/test_validation.py::test_sku_format_validation[ STN-0042 -True] PASSED [ 55%]
tests/test_validation.py::test_sku_format_validation[stn-0001-False] PASSED [ 57%]
tests/test_validation.py::test_sku_format_validation[STN-123-False] PASSED [ 60%]
tests/test_validation.py::test_sku_format_validation[STN-12345-False] PASSED [ 62%]
tests/test_validation.py::test_sku_format_validation[BAD-0001-False] PASSED [ 64%]
tests/test_validation.py::test_sku_format_validation[-False] PASSED      [ 66%]
tests/test_validation.py::test_sku_format_validation[1234-False] PASSED  [ 68%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[0-1-True] PASSED [ 71%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[0-5-True] PASSED [ 73%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[15-10-True] PASSED [ 75%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[-1-5-False] PASSED [ 77%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[-2-5-False] PASSED [ 80%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[2.5-5-False0] PASSED [ 82%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[2.5-5-False1] PASSED [ 84%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[True-5-False] PASSED [ 86%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[5-False-False] PASSED [ 88%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[5-0-False] PASSED [ 91%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[5--3-False] PASSED [ 93%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[abc-5-False] PASSED [ 95%]
tests/test_validation.py::test_quantity_and_threshold_whole_number_bounds[None-5-False] PASSED [ 97%]
tests/test_validation.py::test_missing_event_id_and_product_name_and_bad_simulate_failure PASSED [100%]

============================= 45 passed in 5.74s ==============================
```
