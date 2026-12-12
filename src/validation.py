"""Input parsing (CSV/JSON) and strict schema/field validation."""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any

from src.models import REQUIRED_FIELDS, SKU_PATTERN, StockEvent, ValidationResult

_SKU_REGEX = re.compile(SKU_PATTERN)
_INT_REGEX = re.compile(r"^[+-]?\d+$")


class FileParseError(ValueError):
    """Raised when an uploaded CSV or JSON file is malformed or missing required columns."""


def parse_events_file(content: str | bytes, filename: str) -> list[dict[str, Any]]:
    """Parse a JSON or CSV stock-events payload into a list of raw row dictionaries.

    Raises FileParseError on malformed syntax, empty files, unsupported extensions,
    or missing required columns so callers can handle bad files without crashing.
    """
    if isinstance(content, bytes):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise FileParseError(f"File '{filename}' is not valid UTF-8 text: {exc}") from exc
    else:
        text = content.lstrip("\ufeff")

    if not text.strip():
        raise FileParseError(f"File '{filename}' is empty.")

    lower_name = filename.lower().strip()
    if lower_name.endswith(".json"):
        return _parse_json_text(text, filename)
    if lower_name.endswith(".csv"):
        return _parse_csv_text(text, filename)
    raise FileParseError(
        f"Unsupported file type for '{filename}'. Please upload a .json or .csv file."
    )


def _parse_json_text(text: str, filename: str) -> list[dict[str, Any]]:
    """Parse JSON array (or object with 'events' list) into row dicts."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FileParseError(f"Malformed JSON in '{filename}': {exc.msg} (line {exc.lineno}).") from exc

    if isinstance(parsed, dict) and "events" in parsed:
        rows = parsed["events"]
    elif isinstance(parsed, list):
        rows = parsed
    else:
        raise FileParseError(
            f"Malformed JSON structure in '{filename}': expected a JSON array of event objects "
            "or an object with an 'events' array."
        )

    if not isinstance(rows, list):
        raise FileParseError(
            f"Malformed JSON structure in '{filename}': 'events' must be an array."
        )
    if not rows:
        raise FileParseError(f"JSON file '{filename}' contains zero events.")

    return rows


def _parse_csv_text(text: str, filename: str) -> list[dict[str, Any]]:
    """Parse CSV text and verify that all required columns are present."""
    stream = io.StringIO(text, newline="")
    reader = csv.DictReader(stream)

    if reader.fieldnames is None:
        raise FileParseError(f"CSV file '{filename}' is missing a header row.")

    cleaned_headers = [h.strip() if h is not None else "" for h in reader.fieldnames]
    missing_cols = [col for col in REQUIRED_FIELDS if col not in cleaned_headers]
    if missing_cols:
        raise FileParseError(
            f"CSV file '{filename}' is missing required column(s): {', '.join(missing_cols)}."
        )

    rows: list[dict[str, Any]] = []
    for raw_row in reader:
        # Normalize header keys (strip whitespace around column names)
        normalized: dict[str, Any] = {}
        extra_values = raw_row.get(None)
        for key, value in raw_row.items():
            if key is None:
                continue
            normalized[key.strip()] = value
        if extra_values:
            normalized["__extra_columns__"] = extra_values
        rows.append(normalized)

    if not rows:
        raise FileParseError(f"CSV file '{filename}' contains headers but zero data rows.")

    return rows


def _parse_whole_number(value: Any, field_name: str) -> tuple[int | None, str | None]:
    """Parse an integer strictly (rejecting booleans, floats, and non-numeric strings)."""
    if value is None:
        return None, f"{field_name} is required"
    if isinstance(value, bool):
        return None, f"{field_name} must be a whole number, not a boolean"
    if isinstance(value, float):
        return None, f"{field_name} must be a whole number, not a decimal ({value})"
    if isinstance(value, int):
        return value, None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None, f"{field_name} is required"
        if not _INT_REGEX.match(stripped):
            return None, f"{field_name} must be a whole number (got '{stripped}')"
        return int(stripped), None
    return None, f"{field_name} must be a whole number (got {type(value).__name__})"


def _parse_simulate_failure(value: Any) -> tuple[bool | None, str | None]:
    """Parse optional simulate_failure flag into a boolean."""
    if value is None:
        return False, None
    if isinstance(value, bool):
        return value, None
    if isinstance(value, int):
        if value in (0, 1):
            return bool(value), None
        return None, f"simulate_failure must be true/false (got {value})"
    if isinstance(value, str):
        stripped = value.strip().lower()
        if stripped in ("", "false", "0", "no"):
            return False, None
        if stripped in ("true", "1", "yes"):
            return True, None
        return None, f"simulate_failure must be true/false (got '{value}')"
    return None, f"simulate_failure must be a boolean (got {type(value).__name__})"


def validate_event(raw_row: Any) -> ValidationResult:
    """Validate a single raw stock event dictionary against all business constraints."""
    if not isinstance(raw_row, dict):
        return ValidationResult(
            is_valid=False,
            event_id_raw="<INVALID_ROW>",
            errors=(f"Event row must be an object/record, got {type(raw_row).__name__}",),
        )

    errors: list[str] = []

    if "__extra_columns__" in raw_row:
        errors.append("CSV row has extra unmapped columns (malformed row)")

    raw_event_id = raw_row.get("event_id")
    if isinstance(raw_event_id, str):
        event_id = raw_event_id.strip()
    elif raw_event_id is None:
        event_id = ""
    else:
        event_id = str(raw_event_id).strip()
        if not isinstance(raw_event_id, str):
            errors.append("event_id must be a non-empty string")

    event_id_for_log = event_id if event_id else "<MISSING>"
    if not event_id:
        errors.append("event_id is required and cannot be blank")

    sku = ""
    raw_sku = raw_row.get("sku")
    if raw_sku is None or (isinstance(raw_sku, str) and not raw_sku.strip()):
        errors.append("sku is required")
    elif not isinstance(raw_sku, str):
        errors.append(f"sku must be a string matching format STN-0001 (got {type(raw_sku).__name__})")
    else:
        sku = raw_sku.strip()
        if not _SKU_REGEX.match(sku):
            errors.append(
                f"sku '{sku}' does not match required format STN-0001 (prefix 'STN-' + 4 digits)"
            )

    product_name = ""
    raw_name = raw_row.get("product_name")
    if raw_name is None or (isinstance(raw_name, str) and not raw_name.strip()):
        errors.append("product_name is required and cannot be blank")
    elif not isinstance(raw_name, str):
        errors.append("product_name must be a non-empty string")
    else:
        product_name = raw_name.strip()

    quantity, qty_err = _parse_whole_number(raw_row.get("quantity"), "quantity")
    if qty_err:
        errors.append(qty_err)
    elif quantity is not None and quantity < 0:
        errors.append(f"quantity must be >= 0 (got {quantity})")

    threshold, thresh_err = _parse_whole_number(raw_row.get("threshold"), "threshold")
    if thresh_err:
        errors.append(thresh_err)
    elif threshold is not None and threshold <= 0:
        errors.append(f"threshold must be > 0 (got {threshold})")

    sim_fail, sim_err = _parse_simulate_failure(raw_row.get("simulate_failure"))
    if sim_err:
        errors.append(sim_err)

    if errors:
        return ValidationResult(
            is_valid=False,
            event=None,
            event_id_raw=event_id_for_log,
            errors=tuple(errors),
        )

    assert quantity is not None and threshold is not None and sim_fail is not None
    return ValidationResult(
        is_valid=True,
        event=StockEvent(
            event_id=event_id,
            sku=sku,
            product_name=product_name,
            quantity=quantity,
            threshold=threshold,
            simulate_failure=sim_fail,
        ),
        event_id_raw=event_id,
        errors=(),
    )
