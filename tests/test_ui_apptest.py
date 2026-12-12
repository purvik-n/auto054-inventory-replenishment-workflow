"""Streamlit AppTest integration tests for UI flows in app.py."""

from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_ui_sample_load_approve_reject_and_reset(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "ui_test.db"
    monkeypatch.setenv("INVENTORY_DB_PATH", str(test_db))
    st.cache_resource.clear()

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    assert not at.exception

    # Click "Load Sample JSON"
    load_btn = [b for b in at.button if b.label == "Load Sample JSON"][0]
    load_btn.click().run()
    assert not at.exception

    # Should have created 3 PENDING drafts -> metrics reflect Pending Drafts == 3
    pending_metric = [m for m in at.metric if m.label == "Pending Drafts"][0]
    assert pending_metric.value == "3"

    # Approve first draft
    approve_btns = [b for b in at.button if b.label == "Approve"]
    assert len(approve_btns) == 3
    approve_btns[0].click().run()
    assert not at.exception

    pending_after = [m for m in at.metric if m.label == "Pending Drafts"][0]
    approved_after = [m for m in at.metric if m.label == "Approved Drafts"][0]
    assert pending_after.value == "2"
    assert approved_after.value == "1"

    # Reject next draft
    reject_btns = [b for b in at.button if b.label == "Reject"]
    reject_btns[0].click().run()
    assert not at.exception

    rejected_after = [m for m in at.metric if m.label == "Rejected Drafts"][0]
    assert rejected_after.value == "1"

    # Load Retry Events -> EVT-1008 & EVT-2006 create 2 more pending drafts
    retry_btn = [b for b in at.button if b.label == "Load Retry Events"][0]
    retry_btn.click().run()
    assert not at.exception
    pending_after_retry = [m for m in at.metric if m.label == "Pending Drafts"][0]
    assert pending_after_retry.value == "3"

    # Reset Demo Data in sidebar
    reset_btn = [b for b in at.sidebar.button if b.label == "Reset Demo Data"][0]
    reset_btn.click().run()
    assert not at.exception
    pending_reset = [m for m in at.metric if m.label == "Pending Drafts"][0]
    assert pending_reset.value == "0"

    st.cache_resource.clear()
