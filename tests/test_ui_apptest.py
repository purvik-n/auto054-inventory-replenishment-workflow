"""Streamlit AppTest integration tests for Workflow Studio UI flows in app.py."""

from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

from src.database import InventoryRepository

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_ui_sample_load_approve_reject_and_reset(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "ui_test.db"
    monkeypatch.setenv("INVENTORY_DB_PATH", str(test_db))
    st.cache_resource.clear()

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    assert not at.exception

    # Click "Load Sample JSON" on default view (Run & Trace Workflow)
    load_btn = [b for b in at.button if b.label == "Load Sample JSON"][0]
    load_btn.click().run()
    assert not at.exception

    repo = InventoryRepository(test_db)
    assert repo.get_metrics()["pending"] == 3

    # Switch to Approval Queue via session state / segmented control
    at.session_state["active_view_idx"] = 1
    at.run()
    assert not at.exception

    # Approve first draft (stays in Approval Queue view!)
    approve_btns = [b for b in at.button if b.label == "Approve"]
    assert len(approve_btns) == 3
    approve_btns[0].click().run()
    assert not at.exception

    assert repo.get_metrics()["pending"] == 2
    assert repo.get_metrics()["approved"] == 1

    # Reject next draft
    reject_btns = [b for b in at.button if b.label == "Reject"]
    reject_btns[0].click().run()
    assert not at.exception

    assert repo.get_metrics()["rejected"] == 1

    # Switch back to Run & Trace Workflow and click Load Retry Events
    at.session_state["active_view_idx"] = 0
    at.run()
    retry_btn = [b for b in at.button if b.label == "Load Retry Events"][0]
    retry_btn.click().run()
    assert not at.exception
    assert repo.get_metrics()["pending"] == 3

    # Reset Demo Data in sidebar
    reset_btn = [b for b in at.sidebar.button if b.label == "Reset Demo Data"][0]
    reset_btn.click().run()
    assert not at.exception
    assert repo.get_metrics()["pending"] == 0

    st.cache_resource.clear()
