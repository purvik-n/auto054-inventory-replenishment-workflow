"""Unit tests for deterministic reorder rules, boundaries, and draft templates."""

from src.models import StockEvent
from src.rules import (
    calculate_reorder_quantity,
    compute_payload_fingerprint,
    is_low_stock,
    render_draft_summary,
)


def test_low_stock_and_boundary_logic():
    assert is_low_stock(0, 5) is True
    assert is_low_stock(4, 5) is True
    assert is_low_stock(5, 5) is True  # Boundary: quantity == threshold triggers reorder
    assert is_low_stock(6, 5) is False


def test_calculate_reorder_quantity_formula():
    assert calculate_reorder_quantity(quantity=4, threshold=10) == 16
    assert calculate_reorder_quantity(quantity=8, threshold=8) == 8  # Boundary
    assert calculate_reorder_quantity(quantity=0, threshold=6) == 12  # Out of stock


def test_template_draft_summary_contains_required_details_and_safety_notice():
    event = StockEvent(
        event_id="EVT-900",
        sku="STN-0042",
        product_name="Fountain Pen",
        quantity=3,
        threshold=10,
    )
    summary = render_draft_summary(event, 17)
    assert "STN-0042" in summary
    assert "Fountain Pen" in summary
    assert "EVT-900" in summary
    assert "17 units" in summary
    assert "No purchase order or external message sent" in summary


def test_fingerprint_ignores_simulate_failure_but_detects_payload_changes():
    base = StockEvent("EVT-1", "STN-0001", "Pen", 4, 10, simulate_failure=True)
    retry = StockEvent("EVT-1", "STN-0001", "Pen", 4, 10, simulate_failure=False)
    changed_qty = StockEvent("EVT-1", "STN-0001", "Pen", 3, 10, simulate_failure=False)

    assert compute_payload_fingerprint(base)[0] == compute_payload_fingerprint(retry)[0]
    assert compute_payload_fingerprint(base)[0] != compute_payload_fingerprint(changed_qty)[0]
