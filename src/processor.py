"""Batch event processor orchestrating validation, idempotency, rules, and logging."""

from __future__ import annotations

from typing import Any

from src.database import InventoryRepository, SimulatedProcessingError
from src.models import (
    BatchResult,
    LOG_CONFLICT,
    LOG_DRAFT_CREATED,
    LOG_DUPLICATE,
    LOG_FILE_ERROR,
    LOG_HEALTHY_STOCK,
    LOG_INVALID_INPUT,
    LOG_SIMULATED_FAILURE,
    RowOutcome,
)
from src.rules import (
    calculate_reorder_quantity,
    compute_payload_fingerprint,
    is_low_stock,
    render_draft_summary,
)
from src.validation import FileParseError, parse_events_file, validate_event


def process_uploaded_file(
    repo: InventoryRepository,
    content: str | bytes,
    filename: str,
) -> BatchResult:
    """Parse and process a CSV or JSON stock-events file safely without crashing on bad files."""
    try:
        rows = parse_events_file(content, filename)
    except FileParseError as exc:
        reason = str(exc)
        repo.log_event(
            event_id="<FILE>",
            category=LOG_FILE_ERROR,
            reason=reason,
            source_file=filename,
        )
        return BatchResult(source_name=filename, file_error=reason)

    return process_event_rows(repo, rows, source_name=filename)


def process_event_rows(
    repo: InventoryRepository,
    rows: list[Any],
    source_name: str = "batch",
) -> BatchResult:
    """Process a sequence of raw event rows independently so one bad row never stops the batch."""
    result = BatchResult(source_name=source_name, total_rows=len(rows))

    for idx, raw_row in enumerate(rows, start=1):
        outcome = _process_single_row(repo, idx, raw_row, source_name)
        result.row_outcomes.append(outcome)

        if outcome.outcome == LOG_DRAFT_CREATED:
            result.drafts_created += 1
        elif outcome.outcome == LOG_HEALTHY_STOCK:
            result.healthy_skipped += 1
        elif outcome.outcome == LOG_DUPLICATE:
            result.duplicates_skipped += 1
        elif outcome.outcome == LOG_CONFLICT:
            result.conflicts_logged += 1
        elif outcome.outcome == LOG_INVALID_INPUT:
            result.invalid_logged += 1
        elif outcome.outcome == LOG_SIMULATED_FAILURE:
            result.simulated_failures += 1

    return result


def _process_single_row(
    repo: InventoryRepository,
    row_number: int,
    raw_row: Any,
    source_name: str,
) -> RowOutcome:
    """Validate and process one stock event row."""
    validation = validate_event(raw_row)
    sku_preview = str(raw_row.get("sku", "")) if isinstance(raw_row, dict) else ""

    if not validation.is_valid or validation.event is None:
        reason = f"Row {row_number}: {validation.reason}"
        repo.log_event(
            event_id=validation.event_id_raw,
            category=LOG_INVALID_INPUT,
            reason=reason,
            source_file=source_name,
        )
        return RowOutcome(
            row_number=row_number,
            event_id=validation.event_id_raw,
            sku=sku_preview,
            outcome=LOG_INVALID_INPUT,
            message=reason,
        )

    event = validation.event
    payload_hash, payload_json = compute_payload_fingerprint(event)

    # Duplicate / conflict check against persisted processed_events (survives restarts)
    existing = repo.get_processed_event(event.event_id)
    if existing is not None:
        if existing["payload_hash"] == payload_hash:
            reason = (
                f"Duplicate event_id '{event.event_id}' already processed at "
                f"{existing['processed_at']} ({existing['outcome']}); skipped."
            )
            repo.log_event(
                event_id=event.event_id,
                category=LOG_DUPLICATE,
                reason=reason,
                source_file=source_name,
            )
            return RowOutcome(
                row_number=row_number,
                event_id=event.event_id,
                sku=event.sku,
                outcome=LOG_DUPLICATE,
                message=reason,
            )

        diff_desc = repo.describe_conflict(existing["payload_json"], payload_json)
        reason = (
            f"Conflict for event_id '{event.event_id}': payload differs from processed record "
            f"({diff_desc}); no new draft created."
        )
        repo.log_event(
            event_id=event.event_id,
            category=LOG_CONFLICT,
            reason=reason,
            source_file=source_name,
        )
        return RowOutcome(
            row_number=row_number,
            event_id=event.event_id,
            sku=event.sku,
            outcome=LOG_CONFLICT,
            message=reason,
        )

    # Stock evaluation & atomic DB persistence
    if is_low_stock(event.quantity, event.threshold):
        reorder_qty = calculate_reorder_quantity(event.quantity, event.threshold)
        summary = render_draft_summary(event, reorder_qty)
        log_reason = (
            f"Low stock detected for {event.sku} ({event.product_name}): "
            f"qty {event.quantity} <= threshold {event.threshold}; "
            f"created PENDING draft for {reorder_qty} units."
        )
        try:
            draft_id = repo.create_draft_atomically(
                event_id=event.event_id,
                sku=event.sku,
                product_name=event.product_name,
                quantity=event.quantity,
                threshold=event.threshold,
                reorder_quantity=reorder_qty,
                draft_summary=summary,
                payload_hash=payload_hash,
                payload_json=payload_json,
                log_category=LOG_DRAFT_CREATED,
                log_reason=log_reason,
                source_file=source_name,
                simulate_failure=event.simulate_failure,
            )
        except SimulatedProcessingError as exc:
            reason = str(exc)
            repo.log_event(
                event_id=event.event_id,
                category=LOG_SIMULATED_FAILURE,
                reason=reason,
                source_file=source_name,
            )
            return RowOutcome(
                row_number=row_number,
                event_id=event.event_id,
                sku=event.sku,
                outcome=LOG_SIMULATED_FAILURE,
                message=reason,
            )

        return RowOutcome(
            row_number=row_number,
            event_id=event.event_id,
            sku=event.sku,
            outcome=LOG_DRAFT_CREATED,
            message=log_reason,
            draft_id=draft_id,
            reorder_quantity=reorder_qty,
        )

    # Healthy stock -> no draft created, but record as processed so duplicates are caught
    log_reason = (
        f"Healthy stock for {event.sku} ({event.product_name}): "
        f"qty {event.quantity} > threshold {event.threshold}; no draft required."
    )
    try:
        repo.record_healthy_event(
            event_id=event.event_id,
            payload_hash=payload_hash,
            payload_json=payload_json,
            log_category=LOG_HEALTHY_STOCK,
            log_reason=log_reason,
            source_file=source_name,
            simulate_failure=event.simulate_failure,
        )
    except SimulatedProcessingError as exc:
        reason = str(exc)
        repo.log_event(
            event_id=event.event_id,
            category=LOG_SIMULATED_FAILURE,
            reason=reason,
            source_file=source_name,
        )
        return RowOutcome(
            row_number=row_number,
            event_id=event.event_id,
            sku=event.sku,
            outcome=LOG_SIMULATED_FAILURE,
            message=reason,
        )

    return RowOutcome(
        row_number=row_number,
        event_id=event.event_id,
        sku=event.sku,
        outcome=LOG_HEALTHY_STOCK,
        message=log_reason,
    )
