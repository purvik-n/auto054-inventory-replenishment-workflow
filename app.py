"""Streamlit web UI for AUTO-054 Inventory Replenishment Draft Workflow."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.database import InventoryRepository, get_default_db_path
from src.models import (
    ALL_LOG_CATEGORIES,
    BatchResult,
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
)
from src.processor import process_uploaded_file
from src.sample_data import read_sample_bytes

st.set_page_config(
    page_title="AUTO-054 | Inventory Replenishment Drafts",
    page_icon="📦",
    layout="wide",
)


@st.cache_resource
def get_repository() -> InventoryRepository:
    """Return a shared SQLite repository instance backed by persistent disk storage."""
    return InventoryRepository(get_default_db_path())


def _render_sidebar(repo: InventoryRepository) -> None:
    """Render business rules, persistence info, and reset demo data action."""
    with st.sidebar:
        st.header("Workflow Controls")
        st.markdown(
            """
            **Fictional Retailer:** Paper & Nib Stationery Co.  
            **Mode:** Synthetic data only, deterministic templates (no LLM / no paid APIs).
            """
        )

        if st.button("Reset Demo Data", type="secondary", use_container_width=True):
            repo.reset_all_data()
            st.session_state.pop("last_batch_result", None)
            st.session_state["flash_message"] = "Demo database cleared. Ready for a fresh run."
            st.rerun()

        st.divider()
        st.subheader("Business Rules")
        st.markdown(
            """
            - **SKU Format:** `STN-0001` (`^STN-\\d{4}$`)
            - **Quantity:** Whole number `>= 0`
            - **Threshold:** Whole number `> 0`
            - **Low Stock:** `quantity <= threshold`
            - **Suggested Reorder:** `(2 × threshold) - quantity`
            - **Healthy Stock:** `quantity > threshold` (no draft)
            - **Idempotency:** Repeated `event_id` logged as `DUPLICATE`; changed data logged as `CONFLICT`
            - **Simulated Failure:** Rolls back atomically so the event can be retried
            """
        )

        st.divider()
        st.subheader("Storage Note")
        st.caption(f"SQLite DB: `{repo.db_path}`")
        st.caption(
            "Local disk persists across local app restarts. On Streamlit Community Cloud, "
            "local filesystem storage is ephemeral and resets when the container restarts."
        )


def _render_how_to_test() -> None:
    """Render an under-2-minute evaluation guide."""
    with st.expander("How to Test Every Case (< 2 Minutes)", expanded=False):
        st.markdown(
            """
            1. **Run a mixed batch:** Click **Load Sample JSON** (or **Load Sample CSV**). Review the *Last Processing Results* table to see normal low stock, boundary (`qty == threshold`), healthy stock skipped, invalid rows logged, duplicate, conflict, and a simulated failure (`EVT-1008` / `EVT-2006`).
            2. **Verify idempotency across batches/restarts:** Click **Load Sample JSON** a second time. Previously processed events are flagged as `DUPLICATE` with zero extra drafts created.
            3. **Verify failure rollback & retry:** Click **Load Retry Events** (or upload `sample_data/retry_events.json`). Because simulated failures rolled back atomically without marking `event_id` processed, `EVT-1008` and `EVT-2006` now succeed and appear in the queue.
            4. **Human approval & CSV export:** In the **Draft Approval Queue**, click **Approve** or **Reject** on any `PENDING` draft (status + timestamp update; no real purchase or message occurs), then click **Export Drafts CSV**.
            5. **Inspect logs & reset:** Use **Log Viewer** category/search filters to inspect `INVALID_INPUT`, `DUPLICATE`, `CONFLICT`, and `SIMULATED_FAILURE`, then click **Reset Demo Data** in the sidebar to start clean.
            """
        )


def _render_batch_result(batch: BatchResult) -> None:
    """Display per-batch summary counts and row-level outcomes."""
    st.subheader(f"Last Processing Results — `{batch.source_name}`")

    if batch.file_error:
        st.error(f"File rejected safely: {batch.file_error}")
        return

    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    c1.metric("Total Rows", batch.total_rows)
    c2.metric("Drafts Created", batch.drafts_created)
    c3.metric("Healthy Skipped", batch.healthy_skipped)
    c4.metric("Duplicates", batch.duplicates_skipped)
    c5.metric("Conflicts", batch.conflicts_logged)
    c6.metric("Invalid", batch.invalid_logged)
    c7.metric("Sim Failures", batch.simulated_failures)

    if batch.row_outcomes:
        rows_df = pd.DataFrame(
            [
                {
                    "Row": r.row_number,
                    "Event ID": r.event_id,
                    "SKU": r.sku,
                    "Outcome": r.outcome,
                    "Draft ID": r.draft_id if r.draft_id is not None else "-",
                    "Reorder Qty": r.reorder_quantity if r.reorder_quantity is not None else "-",
                    "Details": r.message,
                }
                for r in batch.row_outcomes
            ]
        )
        st.dataframe(rows_df, use_container_width=True, hide_index=True)


def _render_ingest_section(repo: InventoryRepository) -> None:
    """Render file upload and one-click sample dataset triggers."""
    st.subheader("1. Ingest Stock Events (JSON / CSV)")

    col_upload, col_samples = st.columns([1.4, 1.6])

    with col_upload:
        uploaded = st.file_uploader(
            "Upload a `.json` or `.csv` stock events file",
            type=["json", "csv"],
            help="Required fields: event_id, sku (STN-0001), product_name, quantity, threshold, optional simulate_failure.",
        )
        if st.button(
            "Process Uploaded File",
            type="primary",
            disabled=uploaded is None,
            use_container_width=True,
        ):
            assert uploaded is not None
            batch = process_uploaded_file(repo, uploaded.getvalue(), uploaded.name)
            st.session_state["last_batch_result"] = batch
            st.rerun()

    with col_samples:
        st.markdown("**Quick Synthetic Sample Datasets**")
        b1, b2, b3 = st.columns(3)
        if b1.button("Load Sample JSON", use_container_width=True):
            fname, payload = read_sample_bytes("sample_json")
            st.session_state["last_batch_result"] = process_uploaded_file(repo, payload, fname)
            st.rerun()
        if b2.button("Load Sample CSV", use_container_width=True):
            fname, payload = read_sample_bytes("sample_csv")
            st.session_state["last_batch_result"] = process_uploaded_file(repo, payload, fname)
            st.rerun()
        if b3.button("Load Retry Events", use_container_width=True):
            fname, payload = read_sample_bytes("retry_json")
            st.session_state["last_batch_result"] = process_uploaded_file(repo, payload, fname)
            st.rerun()
        st.caption(
            "JSON & CSV cover normal, healthy, boundary (qty = threshold), invalid, duplicate, "
            "conflict, and simulated failure. 'Load Retry Events' retries EVT-1008 & EVT-2006."
        )

    last_batch = st.session_state.get("last_batch_result")
    if isinstance(last_batch, BatchResult):
        _render_batch_result(last_batch)


def _render_draft_queue(repo: InventoryRepository) -> None:
    """Render human-in-the-loop approval queue and CSV export."""
    st.subheader("2. Replenishment Draft Approval Queue")

    filter_col, export_col = st.columns([1, 1])
    with filter_col:
        status_choice = st.selectbox(
            "Filter drafts by status",
            options=["ALL", STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED],
            index=0,
        )
    drafts = repo.list_drafts(status_filter=status_choice)
    csv_data = repo.export_drafts_csv(status_filter=status_choice)

    with export_col:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        st.download_button(
            label=f"Export Drafts CSV ({len(drafts)} rows)",
            data=csv_data,
            file_name=f"replenishment_drafts_{status_choice.lower()}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    if not drafts:
        st.info("No replenishment drafts match the selected filter. Load sample data or upload events above.")
        return

    status_badges = {
        STATUS_PENDING: "🟡 PENDING",
        STATUS_APPROVED: "🟢 APPROVED",
        STATUS_REJECTED: "🔴 REJECTED",
    }

    for draft in drafts:
        badge = status_badges.get(draft["status"], draft["status"])
        with st.container(border=True):
            top_left, top_right = st.columns([3, 1])
            with top_left:
                st.markdown(
                    f"**Draft #{draft['draft_id']} — {draft['product_name']} (`{draft['sku']}`)**  \n"
                    f"Event: `{draft['event_id']}` · Created: `{draft['created_at']}`"
                )
            with top_right:
                st.markdown(f"**Status:** {badge}")
                if draft["reviewed_at"]:
                    st.caption(f"Reviewed: `{draft['reviewed_at']}`")

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Current Qty", draft["quantity"])
            m2.metric("Threshold", draft["threshold"])
            m3.metric("Target (2 × Thr)", 2 * draft["threshold"])
            m4.metric("Suggested Reorder", draft["reorder_quantity"])

            st.code(draft["draft_summary"], language="text")

            if draft["status"] == STATUS_PENDING:
                btn_approve, btn_reject, _ = st.columns([1, 1, 3])
                if btn_approve.button(
                    "Approve",
                    key=f"approve_{draft['draft_id']}",
                    type="primary",
                    use_container_width=True,
                ):
                    repo.review_draft(draft["draft_id"], STATUS_APPROVED)
                    st.rerun()
                if btn_reject.button(
                    "Reject",
                    key=f"reject_{draft['draft_id']}",
                    use_container_width=True,
                ):
                    repo.review_draft(draft["draft_id"], STATUS_REJECTED)
                    st.rerun()


def _render_log_viewer(repo: InventoryRepository) -> None:
    """Render searchable, filterable event and error log viewer."""
    st.subheader("3. Event & Error Log Viewer")

    f1, f2 = st.columns([1, 2])
    with f1:
        category = st.selectbox(
            "Filter by log category",
            options=["ALL", *ALL_LOG_CATEGORIES],
            index=0,
        )
    with f2:
        search_text = st.text_input(
            "Search by event_id, reason, or filename",
            placeholder="e.g., EVT-1001, BAD-99, conflict, rolled back",
        )

    logs = repo.list_logs(category_filter=category, search_text=search_text)
    if not logs:
        st.info("No log entries match the current filter.")
        return

    logs_df = pd.DataFrame(logs)[
        ["log_id", "timestamp", "category", "event_id", "source_file", "reason"]
    ]
    logs_df.columns = ["Log ID", "Timestamp (UTC)", "Category", "Event ID", "Source", "Reason"]
    st.dataframe(logs_df, use_container_width=True, hide_index=True)


def main() -> None:
    """Entry point for the Streamlit dashboard."""
    repo = get_repository()
    _render_sidebar(repo)

    st.title("Inventory Replenishment Draft Workflow")
    st.caption("ASSESSMENT AUTO-054 · Paper & Nib Stationery Co. · Deterministic Human-in-the-Loop Automation")

    if "flash_message" in st.session_state:
        st.success(st.session_state.pop("flash_message"))

    st.info(
        "Safety Notice: Approving or rejecting a draft only updates its status and timestamp in SQLite. "
        "No real purchase order, email, or external message is ever sent."
    )

    metrics = repo.get_metrics()
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Pending Drafts", metrics["pending"])
    k2.metric("Approved Drafts", metrics["approved"])
    k3.metric("Rejected Drafts", metrics["rejected"])
    k4.metric("Processed Events", metrics["processed_events"])
    k5.metric("Issues / Errors Logged", metrics["issues_logged"])

    _render_how_to_test()
    st.divider()
    _render_ingest_section(repo)
    st.divider()
    _render_draft_queue(repo)
    st.divider()
    _render_log_viewer(repo)


if __name__ == "__main__":
    main()
