"""Helpers for loading built-in synthetic sample stock-event files."""

from __future__ import annotations

from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

SAMPLE_FILES = {
    "sample_json": SAMPLE_DIR / "sample_events.json",
    "sample_csv": SAMPLE_DIR / "sample_events.csv",
    "retry_json": SAMPLE_DIR / "retry_events.json",
}


def read_sample_bytes(key: str) -> tuple[str, bytes]:
    """Return (filename, bytes) for a built-in synthetic sample dataset."""
    if key not in SAMPLE_FILES:
        raise KeyError(f"Unknown sample dataset key: {key}")
    path = SAMPLE_FILES[key]
    return path.name, path.read_bytes()
