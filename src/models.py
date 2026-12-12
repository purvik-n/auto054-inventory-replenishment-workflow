"""Domain models and constants for the inventory replenishment draft workflow."""

from dataclasses import dataclass, field
from typing import Any, Optional

# Business & validation constants
SKU_PATTERN = r"^STN-\d{4}$"
REQUIRED_FIELDS = ("event_id", "sku", "product_name", "quantity", "threshold")

# Draft lifecycle statuses
STATUS_PENDING = "PENDING"
STATUS_APPROVED = "APPROVED"
STATUS_REJECTED = "REJECTED"
VALID_DRAFT_STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED)

# Log event categories
LOG_DRAFT_CREATED = "DRAFT_CREATED"
LOG_HEALTHY_STOCK = "HEALTHY_STOCK"
LOG_INVALID_INPUT = "INVALID_INPUT"
LOG_DUPLICATE = "DUPLICATE"
LOG_CONFLICT = "CONFLICT"
LOG_SIMULATED_FAILURE = "SIMULATED_FAILURE"
LOG_DRAFT_APPROVED = "DRAFT_APPROVED"
LOG_DRAFT_REJECTED = "DRAFT_REJECTED"
LOG_FILE_ERROR = "FILE_ERROR"
LOG_SYSTEM = "SYSTEM"

ALL_LOG_CATEGORIES = (
    LOG_DRAFT_CREATED,
    LOG_HEALTHY_STOCK,
    LOG_INVALID_INPUT,
    LOG_DUPLICATE,
    LOG_CONFLICT,
    LOG_SIMULATED_FAILURE,
    LOG_DRAFT_APPROVED,
    LOG_DRAFT_REJECTED,
    LOG_FILE_ERROR,
    LOG_SYSTEM,
)


@dataclass(frozen=True)
class StockEvent:
    """Validated stock event ready for business-rule evaluation."""

    event_id: str
    sku: str
    product_name: str
    quantity: int
    threshold: int
    simulate_failure: bool = False


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a single raw stock event row."""

    is_valid: bool
    event: Optional[StockEvent] = None
    event_id_raw: str = "<MISSING>"
    errors: tuple[str, ...] = ()

    @property
    def reason(self) -> str:
        """Join all validation error messages into a single readable string."""
        return "; ".join(self.errors)


@dataclass(frozen=True)
class RowOutcome:
    """Processing outcome for a single event row within a batch."""

    row_number: int
    event_id: str
    sku: str
    outcome: str
    message: str
    draft_id: Optional[int] = None
    reorder_quantity: Optional[int] = None


@dataclass
class BatchResult:
    """Aggregated summary of processing an uploaded CSV/JSON batch."""

    source_name: str
    total_rows: int = 0
    drafts_created: int = 0
    healthy_skipped: int = 0
    duplicates_skipped: int = 0
    conflicts_logged: int = 0
    invalid_logged: int = 0
    simulated_failures: int = 0
    file_error: Optional[str] = None
    row_outcomes: list[RowOutcome] = field(default_factory=list)
    raw_metadata: dict[str, Any] = field(default_factory=dict)
