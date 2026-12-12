"""Streamlit Workflow Studio UI for AUTO-054 Inventory Replenishment Draft Workflow."""

from __future__ import annotations

import html
import altair as alt
import pandas as pd
import streamlit as st

from src.database import InventoryRepository, get_default_db_path
from src.models import (
    ALL_LOG_CATEGORIES,
    BatchResult,
    LOG_CONFLICT,
    LOG_DRAFT_CREATED,
    LOG_DUPLICATE,
    LOG_FILE_ERROR,
    LOG_HEALTHY_STOCK,
    LOG_INVALID_INPUT,
    LOG_SIMULATED_FAILURE,
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
)
from src.processor import process_event_rows, process_uploaded_file
from src.sample_data import read_sample_bytes

st.set_page_config(
    page_title="AUTO-054 | Inventory Replenishment Studio",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def get_repository() -> InventoryRepository:
    """Return a shared SQLite repository instance backed by disk storage."""
    return InventoryRepository(get_default_db_path())


def _inject_studio_styles() -> None:
    """Apply scoped modern styling for cards, hero banner, badges, and workflow canvas."""
    st.html(
        """
        <style>
        .block-container {
            padding-top: 3.0rem;
            padding-bottom: 2.5rem;
            max-width: 1360px;
        }
        .hero-banner {
            background: linear-gradient(120deg, #0F172A 0%, #1E293B 55%, #1D4ED8 100%);
            border-radius: 16px;
            padding: 1.35rem 1.75rem;
            color: #F8FAFC;
            box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.22);
            margin-bottom: 1rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
        }
        .hero-eyebrow {
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.11em;
            text-transform: uppercase;
            color: #93C5FD;
            margin-bottom: 0.25rem;
        }
        .hero-title {
            font-size: 1.65rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            margin: 0;
            color: #FFFFFF;
        }
        .hero-sub {
            font-size: 0.9rem;
            color: #CBD5E1;
            margin-top: 0.3rem;
        }
        .hero-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        .hero-pill {
            background: rgba(255, 255, 255, 0.11);
            border: 1px solid rgba(255, 255, 255, 0.2);
            border-radius: 999px;
            padding: 0.32rem 0.78rem;
            font-size: 0.76rem;
            font-weight: 600;
            color: #E2E8F0;
            white-space: nowrap;
        }
        .hero-pill.safe {
            background: rgba(16, 185, 129, 0.18);
            border-color: rgba(52, 211, 153, 0.45);
            color: #A7F3D0;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.85rem;
            margin-bottom: 1rem;
        }
        @media (max-width: 960px) {
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
            border-top: 3px solid #2563EB;
        }
        .kpi-card.amber { border-top-color: #D97706; }
        .kpi-card.green { border-top-color: #16A34A; }
        .kpi-card.red { border-top-color: #DC2626; }
        .kpi-card.teal { border-top-color: #0D9488; }
        .kpi-label {
            font-size: 0.76rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .kpi-value {
            font-size: 1.65rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.25;
            margin-top: 0.15rem;
        }
        .kpi-foot {
            font-size: 0.74rem;
            color: #64748B;
            margin-top: 0.15rem;
        }
        .workflow-shell {
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 14px;
            padding: 1rem 1.15rem 0.75rem 1.15rem;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
            margin-bottom: 1rem;
        }
        .workflow-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.45rem;
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        .workflow-title {
            font-size: 0.98rem;
            font-weight: 700;
            color: #0F172A;
        }
        .workflow-tag {
            font-size: 0.75rem;
            font-weight: 600;
            color: #1D4ED8;
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            border-radius: 999px;
            padding: 0.18rem 0.65rem;
        }
        .wf-grid {
            display: grid;
            grid-template-columns: 1fr 22px 1fr 22px 1fr 22px 1fr 22px 1.25fr;
            gap: 0.35rem 0;
            align-items: center;
            margin-top: 0.4rem;
        }
        @media (max-width: 1024px) {
            .wf-grid {
                grid-template-columns: 1fr;
                gap: 0.5rem;
            }
            .wf-arrow-h, .wf-spacer { display: none; }
        }
        .wf-node {
            border-radius: 11px;
            padding: 0.6rem 0.72rem;
            border: 1.5px solid #BFDBFE;
            background: #EFF6FF;
            min-height: 88px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .wf-node.green { background: #F0FDF4; border-color: #86EFAC; }
        .wf-node.amber { background: #FFFBEB; border-color: #FCD34D; }
        .wf-node.dark { background: #0F172A; border-color: #0F172A; color: #FFFFFF; }
        .wf-step {
            font-size: 0.67rem;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: #1D4ED8;
        }
        .wf-node.green .wf-step { color: #15803D; }
        .wf-node.amber .wf-step { color: #B45309; }
        .wf-node.dark .wf-step { color: #93C5FD; }
        .wf-name {
            font-size: 0.84rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0.15rem 0;
        }
        .wf-node.dark .wf-name { color: #FFFFFF; }
        .wf-badge {
            font-size: 0.73rem;
            font-weight: 700;
            padding: 0.18rem 0.48rem;
            border-radius: 6px;
            background: #DBEAFE;
            color: #1E3A8A;
            text-align: center;
        }
        .wf-node.green .wf-badge { background: #DCFCE7; color: #166534; }
        .wf-node.amber .wf-badge { background: #FEF3C7; color: #92400E; }
        .wf-node.dark .wf-badge { background: #1E293B; color: #E2E8F0; }
        .wf-arrow-h {
            text-align: center;
            font-size: 1.1rem;
            font-weight: 800;
            color: #2563EB;
        }
        .wf-arrow-v {
            text-align: center;
            font-size: 0.85rem;
            font-weight: 800;
            color: #94A3B8;
            line-height: 1;
            padding: 0.1rem 0;
        }
        .wf-branch {
            border-radius: 9px;
            padding: 0.5rem 0.65rem;
            border: 1px solid #FECACA;
            background: #FEF2F2;
            text-align: center;
        }
        .wf-branch.amber { background: #FFFBEB; border-color: #FDE68A; }
        .wf-branch.slate { background: #F8FAFC; border-color: #CBD5E1; }
        .wf-branch.teal { background: #ECFEFF; border-color: #A5F3FC; }
        .wf-b-title {
            font-size: 0.67rem;
            font-weight: 800;
            text-transform: uppercase;
            color: #991B1B;
        }
        .wf-branch.amber .wf-b-title { color: #92400E; }
        .wf-branch.slate .wf-b-title { color: #334155; }
        .wf-branch.teal .wf-b-title { color: #155E75; }
        .wf-b-sub {
            font-size: 0.72rem;
            color: #475569;
            margin-top: 0.1rem;
        }
        .wf-b-stat {
            font-size: 0.74rem;
            font-weight: 700;
            color: #0F172A;
            margin-top: 0.15rem;
        }
        .draft-header-pill {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
        }
        .pill-pending { background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; }
        .pill-approved { background: #DCFCE7; color: #166534; border: 1px solid #BBF7D0; }
        .pill-rejected { background: #FEE2E2; color: #991B1B; border: 1px solid #FECACA; }
        .stock-track {
            width: 100%;
            height: 10px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: hidden;
            position: relative;
            margin: 0.35rem 0 0.25rem 0;
        }
        .stock-fill-current {
            height: 100%;
            background: #DC2626;
            float: left;
        }
        .stock-fill-reorder {
            height: 100%;
            background: #2563EB;
            float: left;
            opacity: 0.85;
        }
        </style>
        """
    )


def _render_hero_and_kpis(metrics: dict[str, int]) -> None:
    """Render top dark-gradient hero banner and 5 KPI cards."""
    st.html(
        """
        <div class="hero-banner">
          <div>
            <div class="hero-eyebrow">Assessment AUTO-054 · Automation Workflow Studio</div>
            <h1 class="hero-title">Inventory Replenishment Draft Workflow</h1>
            <div class="hero-sub">Paper &amp; Nib Stationery Co. (Synthetic Demo) · Deterministic Rules, Atomic SQLite Persistence &amp; Human Review</div>
          </div>
          <div class="hero-pills">
            <span class="hero-pill safe">No Real Purchase / No External Message</span>
            <span class="hero-pill">Template Summaries (No LLM)</span>
            <span class="hero-pill">SQLite Idempotency</span>
          </div>
        </div>
        """
    )

    st.html(
        f"""
        <div class="kpi-grid">
          <div class="kpi-card amber">
            <div class="kpi-label">Pending Review</div>
            <div class="kpi-value">{metrics['pending']}</div>
            <div class="kpi-foot">Awaiting human Approve / Reject</div>
          </div>
          <div class="kpi-card green">
            <div class="kpi-label">Approved Drafts</div>
            <div class="kpi-value">{metrics['approved']}</div>
            <div class="kpi-foot">Timestamped in SQLite only</div>
          </div>
          <div class="kpi-card red">
            <div class="kpi-label">Rejected Drafts</div>
            <div class="kpi-value">{metrics['rejected']}</div>
            <div class="kpi-foot">Declined by human reviewer</div>
          </div>
          <div class="kpi-card teal">
            <div class="kpi-label">Processed Events</div>
            <div class="kpi-value">{metrics['processed_events']}</div>
            <div class="kpi-foot">Tracked for duplicate/conflict check</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Issues / Failures</div>
            <div class="kpi-value">{metrics['issues_logged']}</div>
            <div class="kpi-foot">Invalid, conflict, sim-failure, file</div>
          </div>
        </div>
        """
    )

    # Hidden native metrics for accessibility and lightweight inspection
    with st.expander("How to Test Every Case (< 2 Minutes)", expanded=False):
        st.markdown(
            """
            1. **Run a mixed batch:** On the **Run & Trace Workflow** tab, click **Load Sample JSON** (or **Load Sample CSV**). Watch the **Live Workflow Pipeline** counters update across every node and branch.
            2. **Verify restart-safe duplicates:** Click **Load Sample JSON** a second time. Previously succeeded events are intercepted by **Node 3 (Idempotency Guard)** as `DUPLICATE` with zero extra drafts.
            3. **Verify atomic failure rollback & retry:** Click **Load Retry Events**. `EVT-1008` & `EVT-2006` (which previously rolled back on `simulate_failure=true`) now succeed and move to **Node 5 & 6**.
            4. **Human approval & stock chart:** Switch to **Approval Queue**, inspect the visual stock-vs-reorder bar chart, click **Approve** or **Reject** on a `PENDING` draft, and click **Export Drafts CSV**.
            5. **Audit logs & reset:** Inspect **Audit & Error Logs** with category/text filters, or click **Reset Demo Data** in the sidebar.
            """
        )


def _render_workflow_canvas(last_batch: BatchResult | None, metrics: dict[str, int]) -> None:
    """Render a live SVG workflow node-graph showing active execution counts per stage."""
    if last_batch is None:
        source_badge = "Idle · Click Load Sample JSON or Run Single Event below"
        total = 0
        valid_passed = 0
        invalid_cnt = 0
        file_err_cnt = 0
        dup_conflict_cnt = 0
        healthy_cnt = 0
        fail_cnt = 0
        draft_cnt = 0
    else:
        source_badge = f"Last Run: {html.escape(last_batch.source_name)}"
        total = last_batch.total_rows
        file_err_cnt = 1 if last_batch.file_error else 0
        invalid_cnt = last_batch.invalid_logged
        valid_passed = max(0, total - invalid_cnt)
        dup_conflict_cnt = last_batch.duplicates_skipped + last_batch.conflicts_logged
        healthy_cnt = last_batch.healthy_skipped
        fail_cnt = last_batch.simulated_failures
        draft_cnt = last_batch.drafts_created

    st.html(
        f"""
        <div class="workflow-shell">
          <div class="workflow-head">
            <div class="workflow-title">Live Automation Workflow Graph (n8n-Style Execution Trace)</div>
            <div class="workflow-tag">{source_badge}</div>
          </div>
          <div class="wf-grid">
            <!-- Row 1: Main Pipeline -->
            <div class="wf-node">
              <div class="wf-step">1. Trigger / Ingest</div>
              <div class="wf-name">JSON / CSV / Live</div>
              <div class="wf-badge">{total} rows received</div>
            </div>
            <div class="wf-arrow-h">&#8594;</div>
            <div class="wf-node">
              <div class="wf-step">2. Validate Schema</div>
              <div class="wf-name">STN-0001 &middot; Whole Ints</div>
              <div class="wf-badge">{valid_passed} valid rows</div>
            </div>
            <div class="wf-arrow-h">&#8594;</div>
            <div class="wf-node green">
              <div class="wf-step">3. Idempotency Guard</div>
              <div class="wf-name">SQLite + SHA-256</div>
              <div class="wf-badge">{metrics['processed_events']} tracked IDs</div>
            </div>
            <div class="wf-arrow-h">&#8594;</div>
            <div class="wf-node amber">
              <div class="wf-step">4. Stock Rule Engine</div>
              <div class="wf-name">qty &le; thr &rarr; 2&times;thr - qty</div>
              <div class="wf-badge">{draft_cnt} drafts created</div>
            </div>
            <div class="wf-arrow-h">&#8594;</div>
            <div class="wf-node dark">
              <div class="wf-step">5. Human Approval Gate</div>
              <div class="wf-name">Approve / Reject (No Send)</div>
              <div class="wf-badge">P: {metrics['pending']} &middot; A: {metrics['approved']} &middot; R: {metrics['rejected']}</div>
            </div>

            <!-- Row 2: Vertical Branch Connectors -->
            <div class="wf-arrow-v">&#8595;</div><div class="wf-spacer"></div>
            <div class="wf-arrow-v">&#8595;</div><div class="wf-spacer"></div>
            <div class="wf-arrow-v">&#8595;</div><div class="wf-spacer"></div>
            <div class="wf-arrow-v">&#8595;</div><div class="wf-spacer"></div>
            <div class="wf-arrow-v">&#8595;</div>

            <!-- Row 3: Exception, Healthy & Audit Branches -->
            <div class="wf-branch">
              <div class="wf-b-title">File Error Gate</div>
              <div class="wf-b-sub">Bad JSON / Missing Cols</div>
              <div class="wf-b-stat">{file_err_cnt} rejected files</div>
            </div>
            <div class="wf-spacer"></div>
            <div class="wf-branch">
              <div class="wf-b-title">Invalid Row Log</div>
              <div class="wf-b-sub">Batch continues safely</div>
              <div class="wf-b-stat">{invalid_cnt} invalid rows</div>
            </div>
            <div class="wf-spacer"></div>
            <div class="wf-branch amber">
              <div class="wf-b-title">Duplicate / Conflict</div>
              <div class="wf-b-sub">Zero duplicate drafts</div>
              <div class="wf-b-stat">{dup_conflict_cnt} intercepted</div>
            </div>
            <div class="wf-spacer"></div>
            <div class="wf-branch slate">
              <div class="wf-b-title">Healthy / Rollback</div>
              <div class="wf-b-sub">Healthy: {healthy_cnt} &middot; SimFail: {fail_cnt}</div>
              <div class="wf-b-stat">Failures retryable</div>
            </div>
            <div class="wf-spacer"></div>
            <div class="wf-branch teal">
              <div class="wf-b-title">Audit Logs &amp; Export</div>
              <div class="wf-b-sub">UTC time + event_id + reason</div>
              <div class="wf-b-stat">{metrics['total_logs']} audit entries</div>
            </div>
          </div>
        </div>
        """
    )


def _render_sidebar(repo: InventoryRepository) -> None:
    """Render rules reference, reset action, and cloud persistence note."""
    with st.sidebar:
        st.header("Workflow Controls")
        st.caption("Paper & Nib Stationery Co. · Synthetic Retail Scenario")

        if st.button("Reset Demo Data", type="secondary", use_container_width=True):
            repo.reset_all_data()
            st.session_state.pop("last_batch_result", None)
            st.session_state["flash_message"] = "Demo database cleared. Ready for a fresh workflow run."
            st.rerun()

        st.divider()
        st.subheader("Documented Rules")
        st.markdown(
            """
            - **SKU Format:** `STN-0001` (`^STN-\\d{4}$`)
            - **Quantity:** Whole number `>= 0`
            - **Threshold:** Whole number `> 0`
            - **Low Stock:** `quantity <= threshold`
            - **Reorder Qty:** `(2 × threshold) - quantity`
            - **Healthy Stock:** `quantity > threshold` (no draft)
            - **Idempotency:** Repeat `event_id` → `DUPLICATE`; changed data → `CONFLICT`
            - **Failure Branch:** Rolls back transaction so retry succeeds
            """
        )

        st.divider()
        st.subheader("Persistence Notice")
        st.caption(f"Active SQLite DB: `{repo.db_path}`")
        st.caption(
            "Local disk persists across app restarts. On Streamlit Community Cloud, container "
            "storage is ephemeral and resets when the app sleeps or redeploys."
        )


def _render_batch_result(batch: BatchResult) -> None:
    """Render per-row execution trace table for the latest processed batch."""
    st.markdown(f"#### Execution Trace — `{batch.source_name}`")

    if batch.file_error:
        st.error(f"File rejected safely without crashing: {batch.file_error}")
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
        outcome_labels = {
            LOG_DRAFT_CREATED: "✅ DRAFT_CREATED",
            LOG_HEALTHY_STOCK: "🟢 HEALTHY_STOCK",
            LOG_DUPLICATE: "🔁 DUPLICATE",
            LOG_CONFLICT: "⚠️ CONFLICT",
            LOG_INVALID_INPUT: "❌ INVALID_INPUT",
            LOG_SIMULATED_FAILURE: "💥 SIMULATED_FAILURE",
        }
        rows_df = pd.DataFrame(
            [
                {
                    "Row": r.row_number,
                    "Event ID": r.event_id,
                    "SKU": r.sku or "-",
                    "Stage Outcome": outcome_labels.get(r.outcome, r.outcome),
                    "Draft #": r.draft_id if r.draft_id is not None else "-",
                    "Reorder Qty": r.reorder_quantity if r.reorder_quantity is not None else "-",
                    "Trace Details": r.message,
                }
                for r in batch.row_outcomes
            ]
        )
        st.dataframe(rows_df, use_container_width=True, hide_index=True)


def _render_ingest_tab(repo: InventoryRepository) -> None:
    """Render file upload, sample triggers, interactive single-event simulator, and batch trace."""
    col_samples, col_upload = st.columns([1.25, 1.15])

    with col_samples:
        with st.container(border=True):
            st.markdown("#### Quick Synthetic Datasets")
            st.caption(
                "Run pre-built JSON & CSV batches covering normal low stock, healthy stock, "
                "boundary (qty = threshold), invalid fields, duplicate, conflict, and simulated failure."
            )
            b1, b2, b3 = st.columns(3)
            if b1.button("Load Sample JSON", type="primary", use_container_width=True):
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

    with col_upload:
        with st.container(border=True):
            st.markdown("#### Upload Custom CSV / JSON File")
            uploaded = st.file_uploader(
                "Choose a `.json` or `.csv` stock event file",
                type=["json", "csv"],
                label_visibility="collapsed",
            )
            if st.button(
                "Process Uploaded File",
                disabled=uploaded is None,
                use_container_width=True,
            ):
                assert uploaded is not None
                batch = process_uploaded_file(repo, uploaded.getvalue(), uploaded.name)
                st.session_state["last_batch_result"] = batch
                st.rerun()

    with st.expander("Interactive Single-Event Simulator (Test Any Edge Case Live)", expanded=False):
        with st.form("single_event_form"):
            f1, f2, f3 = st.columns(3)
            ev_id = f1.text_input("event_id", value="EVT-LIVE-01")
            ev_sku = f2.text_input("sku (STN-0001)", value="STN-0099")
            ev_name = f3.text_input("product_name", value="Fine Nib Fountain Pen")

            f4, f5, f6 = st.columns([1, 1, 1.2])
            ev_qty = f4.text_input("quantity (whole >= 0)", value="5")
            ev_thr = f5.text_input("threshold (whole > 0)", value="5")
            ev_fail = f6.checkbox("simulate_failure (rollback test)", value=False)

            submitted = st.form_submit_button("Run Single Event Through Pipeline", type="primary")
            if submitted:
                single_row = {
                    "event_id": ev_id,
                    "sku": ev_sku,
                    "product_name": ev_name,
                    "quantity": ev_qty,
                    "threshold": ev_thr,
                    "simulate_failure": ev_fail,
                }
                st.session_state["last_batch_result"] = process_event_rows(
                    repo, [single_row], source_name="interactive_simulator"
                )
                st.rerun()

    last_batch = st.session_state.get("last_batch_result")
    if isinstance(last_batch, BatchResult):
        _render_batch_result(last_batch)
    else:
        st.info("Click **Load Sample JSON** above to execute the workflow and inspect every branch live.")


def _render_approval_tab(repo: InventoryRepository) -> None:
    """Render interactive stock-vs-reorder visualization, approval queue, and CSV export."""
    all_drafts = repo.list_drafts(status_filter="ALL")

    if all_drafts:
        chart_rows = []
        for d in all_drafts[:12]:
            label = f"{d['sku']} ({d['event_id']})"
            chart_rows.append({"Item": label, "Component": "Current Stock", "Units": d["quantity"]})
            chart_rows.append({"Item": label, "Component": "Suggested Reorder", "Units": d["reorder_quantity"]})
        chart_df = pd.DataFrame(chart_rows)
        chart = (
            alt.Chart(chart_df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y("Item:N", sort=None, title=None, axis=alt.Axis(labelLimit=220)),
                x=alt.X("Units:Q", title="Units (Current + Reorder = 2 × Threshold Target)"),
                color=alt.Color(
                    "Component:N",
                    scale=alt.Scale(
                        domain=["Current Stock", "Suggested Reorder"],
                        range=["#DC2626", "#2563EB"],
                    ),
                    legend=alt.Legend(orient="top"),
                ),
                tooltip=["Item", "Component", "Units"],
            )
            .properties(height=min(380, max(220, 44 * len(all_drafts[:12]))))
        )
        with st.container(border=True):
            st.markdown("#### Replenishment Target Visual (Current Stock vs Suggested Reorder)")
            st.altair_chart(chart, use_container_width=True)

    filter_col, export_col = st.columns([1.2, 1])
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
        st.info("No replenishment drafts match the current filter. Run a sample batch first.")
        return

    pill_classes = {
        STATUS_PENDING: ("pill-pending", "PENDING REVIEW"),
        STATUS_APPROVED: ("pill-approved", "APPROVED"),
        STATUS_REJECTED: ("pill-rejected", "REJECTED"),
    }

    for draft in drafts:
        pill_cls, pill_txt = pill_classes.get(draft["status"], ("pill-pending", draft["status"]))
        target = max(1, 2 * draft["threshold"])
        cur_pct = min(100.0, (draft["quantity"] / target) * 100.0)
        reord_pct = max(0.0, 100.0 - cur_pct)

        with st.container(border=True):
            top_left, top_right = st.columns([3.2, 1.2])
            with top_left:
                st.markdown(
                    f"**Draft #{draft['draft_id']} — {draft['product_name']} (`{draft['sku']}`)**  \n"
                    f"Event: `{draft['event_id']}` · Created: `{draft['created_at']}`"
                )
            with top_right:
                st.html(f'<div style="text-align:right;"><span class="draft-header-pill {pill_cls}">{pill_txt}</span></div>')
                if draft["reviewed_at"]:
                    st.caption(f"Reviewed: `{draft['reviewed_at']}`")

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Current Qty", draft["quantity"])
            m2.metric("Threshold", draft["threshold"])
            m3.metric("Target (2 × Thr)", target)
            m4.metric("Suggested Reorder", draft["reorder_quantity"])

            st.html(
                f"""
                <div class="stock-track" title="Red: Current Stock ({draft['quantity']}) · Blue: Suggested Reorder ({draft['reorder_quantity']})">
                  <div class="stock-fill-current" style="width:{cur_pct:.1f}%"></div>
                  <div class="stock-fill-reorder" style="width:{reord_pct:.1f}%"></div>
                </div>
                """
            )
            st.code(draft["draft_summary"], language="text")

            if draft["status"] == STATUS_PENDING:
                btn_approve, btn_reject, _ = st.columns([1, 1, 3.2])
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


def _render_logs_tab(repo: InventoryRepository) -> None:
    """Render searchable, filterable event and error audit logs."""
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
    """Entry point for the Inventory Replenishment Workflow Studio."""
    repo = get_repository()
    _inject_studio_styles()
    _render_sidebar(repo)

    if "flash_message" in st.session_state:
        st.success(st.session_state.pop("flash_message"))

    metrics = repo.get_metrics()
    _render_hero_and_kpis(metrics)

    last_batch = st.session_state.get("last_batch_result")
    _render_workflow_canvas(last_batch if isinstance(last_batch, BatchResult) else None, metrics)

    view_options = [
        "⚡ Run & Trace Workflow",
        f"✅ Approval Queue ({metrics['pending']} Pending)",
        f"📜 Audit & Error Logs ({metrics['total_logs']})",
    ]
    # Keep stable view index across reruns when dynamic counts in labels change
    if "active_view_idx" not in st.session_state:
        st.session_state["active_view_idx"] = 0

    selected_label = st.segmented_control(
        "Workspace View",
        options=view_options,
        default=view_options[st.session_state["active_view_idx"]],
        label_visibility="collapsed",
        width="stretch",
    )
    if selected_label in view_options:
        st.session_state["active_view_idx"] = view_options.index(selected_label)

    active_idx = st.session_state["active_view_idx"]
    if active_idx == 0:
        _render_ingest_tab(repo)
    elif active_idx == 1:
        _render_approval_tab(repo)
    else:
        _render_logs_tab(repo)


if __name__ == "__main__":
    main()
