"""Unit tests for file parsing and strict stock-event field validation."""

import pytest

from src.validation import FileParseError, parse_events_file, validate_event


def test_parse_valid_json_array_and_wrapped_object():
    raw_array = '[{"event_id":"E1","sku":"STN-0001","product_name":"Pen","quantity":2,"threshold":5}]'
    rows = parse_events_file(raw_array, "events.json")
    assert len(rows) == 1
    assert rows[0]["sku"] == "STN-0001"

    wrapped = '{"events":[{"event_id":"E2","sku":"STN-0002","product_name":"Pad","quantity":1,"threshold":4}]}'
    rows2 = parse_events_file(wrapped, "wrapped.json")
    assert len(rows2) == 1
    assert rows2[0]["event_id"] == "E2"


def test_parse_valid_csv_with_bom_and_whitespace_headers():
    csv_bytes = (
        "\ufeff event_id , sku , product_name , quantity , threshold , simulate_failure \n"
        "E10,STN-0010,Marker,3,8,false\n"
    ).encode("utf-8")
    rows = parse_events_file(csv_bytes, "events.csv")
    assert len(rows) == 1
    assert rows[0]["event_id"] == "E10"
    assert rows[0]["quantity"] == "3"


@pytest.mark.parametrize(
    "content,filename",
    [
        ("", "empty.json"),
        ("{bad json", "broken.json"),
        ('{"wrong_key": []}', "wrong_shape.json"),
        ("[]", "empty_list.json"),
        ("123", "scalar.json"),
        ("event_id,sku,product_name\nE1,STN-0001,Pen\n", "missing_cols.csv"),
        ("event_id,sku,product_name,quantity,threshold\n", "header_only.csv"),
        ("E1,STN-0001,Pen,1,5", "events.txt"),
        (b"\xff\xfe\x00\x00", "invalid_utf8.csv"),
    ],
)
def test_parse_malformed_or_missing_columns_raises_without_crashing(content, filename):
    with pytest.raises(FileParseError):
        parse_events_file(content, filename)


@pytest.mark.parametrize(
    "sku,expected_valid",
    [
        ("STN-0001", True),
        ("STN-9999", True),
        (" STN-0042 ", True),
        ("stn-0001", False),
        ("STN-123", False),
        ("STN-12345", False),
        ("BAD-0001", False),
        ("", False),
        (1234, False),
    ],
)
def test_sku_format_validation(sku, expected_valid):
    res = validate_event(
        {
            "event_id": "EVT-1",
            "sku": sku,
            "product_name": "Notebook",
            "quantity": 2,
            "threshold": 5,
        }
    )
    assert res.is_valid is expected_valid


@pytest.mark.parametrize(
    "quantity,threshold,expected_valid",
    [
        (0, 1, True),
        ("0", "5", True),
        (15, 10, True),
        (-1, 5, False),
        ("-2", "5", False),
        (2.5, 5, False),
        ("2.5", "5", False),
        (True, 5, False),
        (5, False, False),
        (5, 0, False),
        (5, -3, False),
        ("abc", "5", False),
        (None, 5, False),
    ],
)
def test_quantity_and_threshold_whole_number_bounds(quantity, threshold, expected_valid):
    res = validate_event(
        {
            "event_id": "EVT-2",
            "sku": "STN-0002",
            "product_name": "Pencil",
            "quantity": quantity,
            "threshold": threshold,
        }
    )
    assert res.is_valid is expected_valid


def test_missing_event_id_and_product_name_and_bad_simulate_failure():
    res = validate_event(
        {
            "event_id": "   ",
            "sku": "STN-0001",
            "product_name": "",
            "quantity": 1,
            "threshold": 5,
            "simulate_failure": "maybe",
        }
    )
    assert not res.is_valid
    assert res.event_id_raw == "<MISSING>"
    assert "event_id" in res.reason
    assert "product_name" in res.reason
    assert "simulate_failure" in res.reason
