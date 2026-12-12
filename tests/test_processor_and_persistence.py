"""Integration tests covering all AUTO-054 acceptance checks and persistence."""

import csv
import io
from pathlib import Path

from src.database import InventoryRepository
from src.models import (
    LOG_CONFLICT,
    LOG_DRAFT_APPROVED,
    LOG_DRAFT_CREATED,
    LOG_DRAFT_REJECTED,
    LOG_DUPLICATE,
    LOG_FILE_ERROR,
    LOG_HEALTHY_STOCK,
    LOG_INVALID_INPUT,
    LOG_SIMULATED_FAILURE,
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
)
from src.processor import process_event_rows, process_uploaded_file
from src.sample_data import read_sample_bytes


def test_low_stock_boundary_and_healthy_stock(tmp_path: Path):
    db_file = tmp_path / "test.db"
    repo = InventoryRepository(db_file)

    rows = [
        {
            "event_id": "E-LOW",
            "sku": "STN-0001",
            "product_name": "Gel Pen",
            "quantity": 3,
            "threshold": 10,
        },
        {
            "event_id": "E-BOUNDARY",
            "sku": "STN-0002",
            "product_name": "HB Pencil",
            "quantity": 5,
            "threshold": 5,
        },
        {
            "event_id": "E-HEALTHY",
            "sku": "STN-0003",
            "product_name": "Ruler",
            "quantity": 12,
            "threshold": 10,
        },
    ]

    result = process_event_rows(repo, rows, source_name="unit_batch.json")
    assert result.drafts_created == 2
    assert result.healthy_skipped == 1

    drafts = repo.list_drafts()
    assert len(drafts) == 2
    by_event = {d["event_id"]: d for d in drafts}
    assert by_event["E-LOW"]["reorder_quantity"] == 17
    assert by_event["E-LOW"]["status"] == STATUS_PENDING
    assert by_event["E-BOUNDARY"]["reorder_quantity"] == 5
    assert by_event["E-BOUNDARY"]["status"] == STATUS_PENDING
    assert "E-HEALTHY" not in by_event


def test_duplicate_persists_across_app_restart_and_conflict_logged(tmp_path: Path):
    db_file = tmp_path / "restart.db"
    repo1 = InventoryRepository(db_file)

    initial = [
        {
            "event_id": "E-100",
            "sku": "STN-0010",
            "product_name": "Highlighter",
            "quantity": 4,
            "threshold": 10,
        }
    ]
    res1 = process_event_rows(repo1, initial, "batch1.json")
    assert res1.drafts_created == 1

    # Simulate app restart by instantiating a brand new repository on the same SQLite file
    repo2 = InventoryRepository(db_file)

    # Exact duplicate after restart
    res2 = process_event_rows(repo2, initial, "batch2.json")
    assert res2.drafts_created == 0
    assert res2.duplicates_skipped == 1

    # Same event_id with changed quantity -> logged as CONFLICT, no new draft
    conflict = [
        {
            "event_id": "E-100",
            "sku": "STN-0010",
            "product_name": "Highlighter",
            "quantity": 1,
            "threshold": 10,
        }
    ]
    res3 = process_event_rows(repo2, conflict, "batch3.json")
    assert res3.drafts_created == 0
    assert res3.conflicts_logged == 1
    assert len(repo2.list_drafts()) == 1

    dup_logs = repo2.list_logs(category_filter=LOG_DUPLICATE)
    conflict_logs = repo2.list_logs(category_filter=LOG_CONFLICT)
    assert len(dup_logs) == 1 and dup_logs[0]["event_id"] == "E-100"
    assert len(conflict_logs) == 1 and "quantity" in conflict_logs[0]["reason"]


def test_simulated_failure_rolls_back_atomically_and_allows_retry(tmp_path: Path):
    db_file = tmp_path / "failure.db"
    repo = InventoryRepository(db_file)

    failed_row = [
        {
            "event_id": "E-FAIL-1",
            "sku": "STN-0020",
            "product_name": "Paper Clips",
            "quantity": 2,
            "threshold": 8,
            "simulate_failure": True,
        }
    ]
    res_fail = process_event_rows(repo, failed_row, "fail.json")
    assert res_fail.simulated_failures == 1
    assert res_fail.drafts_created == 0
    assert repo.list_drafts() == []
    assert repo.get_processed_event("E-FAIL-1") is None

    fail_logs = repo.list_logs(category_filter=LOG_SIMULATED_FAILURE)
    assert len(fail_logs) == 1
    assert fail_logs[0]["event_id"] == "E-FAIL-1"

    # Retry the same event_id with simulate_failure=False -> succeeds cleanly!
    retry_row = [
        {
            "event_id": "E-FAIL-1",
            "sku": "STN-0020",
            "product_name": "Paper Clips",
            "quantity": 2,
            "threshold": 8,
            "simulate_failure": False,
        }
    ]
    res_retry = process_event_rows(repo, retry_row, "retry.json")
    assert res_retry.drafts_created == 1
    drafts = repo.list_drafts()
    assert len(drafts) == 1
    assert drafts[0]["event_id"] == "E-FAIL-1"
    assert drafts[0]["reorder_quantity"] == 14


def test_bad_row_does_not_stop_batch_and_malformed_file_logs_safely(tmp_path: Path):
    db_file = tmp_path / "batch.db"
    repo = InventoryRepository(db_file)

    mixed = [
        {"event_id": "E-OK-1", "sku": "STN-0001", "product_name": "Pen", "quantity": 1, "threshold": 5},
        {"event_id": "E-BAD", "sku": "INVALID", "product_name": "Bad", "quantity": -2, "threshold": 0},
        "not_even_a_dict",
        {"event_id": "E-OK-2", "sku": "STN-0002", "product_name": "Pad", "quantity": 2, "threshold": 5},
    ]
    res = process_event_rows(repo, mixed, "mixed.json")
    assert res.total_rows == 4
    assert res.drafts_created == 2
    assert res.invalid_logged == 2
    assert len(repo.list_logs(category_filter=LOG_INVALID_INPUT)) == 2

    bad_file_res = process_uploaded_file(repo, "{broken json", "broken.json")
    assert bad_file_res.file_error is not None
    assert len(repo.list_logs(category_filter=LOG_FILE_ERROR)) == 1


def test_human_approve_reject_and_csv_export(tmp_path: Path):
    db_file = tmp_path / "approval.db"
    repo = InventoryRepository(db_file)

    process_event_rows(
        repo,
        [
            {"event_id": "E-A", "sku": "STN-0001", "product_name": "Pen", "quantity": 1, "threshold": 5},
            {"event_id": "E-R", "sku": "STN-0002", "product_name": "Pad", "quantity": 2, "threshold": 5},
        ],
        "review.json",
    )
    drafts = {d["event_id"]: d for d in repo.list_drafts()}
    assert repo.review_draft(drafts["E-A"]["draft_id"], STATUS_APPROVED) is True
    assert repo.review_draft(drafts["E-R"]["draft_id"], STATUS_REJECTED) is True
    # Already reviewed draft cannot be transitioned again
    assert repo.review_draft(drafts["E-A"]["draft_id"], STATUS_REJECTED) is False

    updated = {d["event_id"]: d for d in repo.list_drafts()}
    assert updated["E-A"]["status"] == STATUS_APPROVED
    assert updated["E-A"]["reviewed_at"] is not None
    assert updated["E-R"]["status"] == STATUS_REJECTED
    assert updated["E-R"]["reviewed_at"] is not None

    assert len(repo.list_logs(category_filter=LOG_DRAFT_APPROVED)) == 1
    assert len(repo.list_logs(category_filter=LOG_DRAFT_REJECTED)) == 1

    csv_text = repo.export_drafts_csv()
    parsed = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(parsed) == 2


def test_builtin_sample_datasets_and_reset_end_to_end(tmp_path: Path):
    db_file = tmp_path / "samples.db"
    repo = InventoryRepository(db_file)

    j_name, j_bytes = read_sample_bytes("sample_json")
    j_res = process_uploaded_file(repo, j_bytes, j_name)
    assert j_res.file_error is None
    assert j_res.total_rows == 10
    assert j_res.drafts_created == 3
    assert j_res.healthy_skipped == 1
    assert j_res.invalid_logged == 3
    assert j_res.duplicates_skipped == 1
    assert j_res.conflicts_logged == 1
    assert j_res.simulated_failures == 1

    c_name, c_bytes = read_sample_bytes("sample_csv")
    c_res = process_uploaded_file(repo, c_bytes, c_name)
    assert c_res.file_error is None
    assert c_res.total_rows == 9
    assert c_res.drafts_created == 2
    assert c_res.healthy_skipped == 1
    assert c_res.invalid_logged == 3
    assert c_res.duplicates_skipped == 1
    assert c_res.conflicts_logged == 1
    assert c_res.simulated_failures == 1

    # Retrying previously failed events EVT-1008 and EVT-2006 succeeds
    r_name, r_bytes = read_sample_bytes("retry_json")
    r_res = process_uploaded_file(repo, r_bytes, r_name)
    assert r_res.drafts_created == 2

    # Reset clears all drafts & processed events
    repo.reset_all_data()
    assert repo.list_drafts() == []
    assert repo.get_metrics()["processed_events"] == 0
