"""Deterministic business rules for stock evaluation and template draft summaries."""

from __future__ import annotations

import hashlib
import json

from src.models import StockEvent


def is_low_stock(quantity: int, threshold: int) -> bool:
    """Return True when stock is at or below the reorder threshold (quantity <= threshold)."""
    return quantity <= threshold


def calculate_reorder_quantity(quantity: int, threshold: int) -> int:
    """Calculate replenishment quantity using rule: (2 * threshold) - quantity."""
    return (2 * threshold) - quantity


def compute_payload_fingerprint(event: StockEvent) -> tuple[str, str]:
    """Return (sha256_hex, canonical_json) for duplicate vs conflict detection.

    Excludes simulate_failure so retrying a failed event with simulate_failure=False
    is not misclassified as a data conflict.
    """
    canonical = json.dumps(
        {
            "sku": event.sku,
            "product_name": event.product_name,
            "quantity": event.quantity,
            "threshold": event.threshold,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return digest, canonical


def render_draft_summary(event: StockEvent, reorder_quantity: int) -> str:
    """Generate a deterministic template-based replenishment recommendation summary.

    No LLM or external API is used. No real purchase or notification is triggered.
    """
    target_stock = 2 * event.threshold
    shortfall = event.threshold - event.quantity
    urgency = "CRITICAL (Out of Stock)" if event.quantity == 0 else (
        "AT THRESHOLD (Boundary)" if shortfall == 0 else "LOW STOCK"
    )
    return (
        f"[{urgency}] Replenishment Draft for {event.product_name} ({event.sku})\n"
        f"- Trigger Event: {event.event_id}\n"
        f"- Current On-Hand Qty: {event.quantity} units | Reorder Threshold: {event.threshold} units\n"
        f"- Target Stock Level (2 x threshold): {target_stock} units\n"
        f"- Suggested Reorder Qty: {reorder_quantity} units\n"
        f"- Action Required: Human review (Approve or Reject). No purchase order or external message sent."
    )
