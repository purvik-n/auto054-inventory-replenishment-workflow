"""Generate workflow diagram and 8-slide PowerPoint presentation for AUTO-054."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = ROOT / "screenshots"
DIAGRAM_PATH = SCREENSHOT_DIR / "workflow_diagram.png"
PPTX_PATH = ROOT / "AUTO-054_Inventory_Replenishment_Presentation.pptx"

# Color palette (clean slate / navy / cobalt)
NAVY = RGBColor(15, 23, 42)        # #0F172A
BLUE = RGBColor(37, 99, 235)       # #2563EB
TEAL = RGBColor(13, 148, 136)      # #0D9488
SLATE = RGBColor(51, 65, 85)       # #334155
MUTED = RGBColor(100, 116, 139)    # #64748B
LIGHT_BG = RGBColor(248, 250, 252) # #F8FAFC
CARD_BG = RGBColor(255, 255, 255)  # #FFFFFF
BORDER = RGBColor(203, 213, 225)   # #CBD5E1
SOFT_BLUE = RGBColor(239, 246, 255)# #EFF6FF
AMBER = RGBColor(217, 119, 6)      # #D97706
GREEN = RGBColor(22, 163, 74)      # #16A34A
RED = RGBColor(220, 38, 38)        # #DC2626
WHITE = RGBColor(255, 255, 255)


def build_workflow_diagram(out_path: Path) -> None:
    """Render a crisp architecture & workflow diagram PNG with matplotlib."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12.2, 5.2), dpi=180)
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 5.2)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")

    def box(x: float, y: float, w: float, h: float, title: str, sub: str, fc: str, ec: str, tc: str = "#0F172A") -> None:
        patch = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.08,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=1.6,
        )
        ax.add_patch(patch)
        ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color=tc, family="DejaVu Sans")
        if sub:
            ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=7.6, color="#334155" if tc == "#0F172A" else "#E2E8F0", family="DejaVu Sans")

    def arrow(x1: float, y1: float, x2: float, y2: float, label: str = "", lx: float = 0, ly: float = 0, color: str = "#475569") -> None:
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.32", color=color, lw=1.5),
        )
        if label:
            ax.text(lx, ly, label, ha="center", va="center", fontsize=7.5, fontweight="bold", color=color,
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="#F8FAFC", edgecolor="none"))

    # Top main flow
    box(0.3, 3.2, 2.0, 1.15, "1. Ingest Events", "CSV / JSON upload\nor Sample Dataset", "#EFF6FF", "#2563EB")
    box(2.75, 3.2, 2.1, 1.15, "2. Parse & Validate", "SKU STN-0001, qty>=0\nthreshold>0 (per row)", "#EFF6FF", "#2563EB")
    box(5.3, 3.2, 2.15, 1.15, "3. Idempotency Check", "SQLite processed_events\nSHA-256 payload hash", "#F0FDF4", "#16A34A")
    box(7.8, 3.2, 1.9, 1.15, "4. Stock Rule", "Low: qty <= threshold\nReorder = 2*Thr - Qty", "#FFFBEB", "#D97706")
    box(10.35, 3.2, 1.55, 1.15, "5. Human Queue", "Approve / Reject\nCSV Export (Safe)", "#0F172A", "#0F172A", tc="#FFFFFF")

    # Side / error / healthy branches (bottom row)
    box(0.3, 0.75, 2.0, 1.0, "Malformed File", "Log FILE_ERROR\nReject cleanly", "#FEF2F2", "#DC2626")
    box(2.75, 0.75, 2.1, 1.0, "Invalid Row", "Log INVALID_INPUT\nBatch continues", "#FEF2F2", "#DC2626")
    box(5.3, 0.75, 2.15, 1.0, "Duplicate / Conflict", "Log DUPLICATE or\nCONFLICT (No draft)", "#FEF3C7", "#D97706")
    box(7.8, 0.75, 1.9, 1.0, "Healthy or Failure", "Healthy: no draft\nSimFail: ROLLBACK", "#F1F5F9", "#64748B")
    box(10.35, 0.75, 1.55, 1.0, "Audit Logs", "Timestamp, event_id\nCategory & filters", "#ECFEFF", "#0891B2")

    # Arrows across top
    arrow(2.38, 3.78, 2.67, 3.78)
    arrow(4.93, 3.78, 5.22, 3.78)
    arrow(7.53, 3.78, 7.72, 3.78)
    arrow(9.78, 3.78, 10.27, 3.78, "Low", 10.02, 4.02, "#0F172A")

    # Vertical branch arrows
    arrow(1.3, 3.12, 1.3, 1.83, "Bad File", 1.3, 2.48, "#DC2626")
    arrow(3.8, 3.12, 3.8, 1.83, "Invalid", 3.8, 2.48, "#DC2626")
    arrow(6.38, 3.12, 6.38, 1.83, "Seen ID", 6.38, 2.48, "#D97706")
    arrow(8.75, 3.12, 8.75, 1.83, "Healthy / Fail", 8.75, 2.48, "#64748B")
    arrow(11.12, 3.12, 11.12, 1.83, "Log", 11.12, 2.48, "#0891B2")

    plt.tight_layout(pad=0.2)
    fig.savefig(out_path, dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def add_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title: str, subtitle: str = "", page_num: int = 1) -> None:
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()

    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.28), Inches(11.2), Inches(0.6))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = NAVY

    if subtitle:
        sub_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.84), Inches(11.5), Inches(0.35))
        stf = sub_box.text_frame
        stf.word_wrap = True
        sp = stf.paragraphs[0]
        sp.text = subtitle
        sp.font.size = Pt(13)
        sp.font.color.rgb = MUTED

    # Footer
    foot = slide.shapes.add_textbox(Inches(0.6), Inches(7.08), Inches(10.5), Inches(0.3))
    ftf = foot.text_frame
    fp = ftf.paragraphs[0]
    fp.text = "AUTO-054 · Inventory Replenishment Draft Workflow · Purvik N Gowda"
    fp.font.size = Pt(10)
    fp.font.color.rgb = MUTED

    num_box = slide.shapes.add_textbox(Inches(12.0), Inches(7.08), Inches(0.75), Inches(0.3))
    ntf = num_box.text_frame
    np_ = ntf.paragraphs[0]
    np_.text = f"{page_num} / 8"
    np_.alignment = PP_ALIGN.RIGHT
    np_.font.size = Pt(10)
    np_.font.color.rgb = MUTED


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    heading: str,
    bullets: list[str],
    accent: RGBColor = BLUE,
    fill_color: RGBColor = CARD_BG,
    heading_size: int = 15,
    body_size: int = 12,
) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.04
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    # Small accent strip on top of card
    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.07))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.16), Inches(width - 0.4), Inches(height - 0.26))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP

    p0 = tf.paragraphs[0]
    p0.text = heading
    p0.font.size = Pt(heading_size)
    p0.font.bold = True
    p0.font.color.rgb = NAVY
    p0.space_after = Pt(6)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.size = Pt(body_size)
        p.font.color.rgb = SLATE
        p.space_after = Pt(4)


def add_picture_fitted(slide, image_path: Path, left: float, top: float, max_w: float, max_h: float) -> None:
    with Image.open(image_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2

    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x - 0.03), Inches(y - 0.03), Inches(w + 0.06), Inches(h + 0.06))
    frame.fill.solid()
    frame.fill.fore_color.rgb = WHITE
    frame.line.color.rgb = BORDER
    frame.line.width = Pt(1)

    slide.shapes.add_picture(str(image_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def check_text_overflow(prs: Presentation) -> list[str]:
    """Conservative heuristic check ensuring text boxes stay within their vertical height."""
    warnings: list[str] = []
    for s_idx, slide in enumerate(prs.slides, start=1):
        for sh in slide.shapes:
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            box_w_in = sh.width / 914400
            box_h_in = sh.height / 914400
            est_height_in = 0.0
            for p in sh.text_frame.paragraphs:
                txt = p.text or ""
                font_pt = p.font.size.pt if p.font.size else 12
                chars_per_line = max(12, int((box_w_in * 72) / (font_pt * 0.54)))
                lines = max(1, (len(txt) + chars_per_line - 1) // chars_per_line)
                line_h_in = (font_pt * 1.32) / 72.0
                space_after_in = (p.space_after.pt / 72.0) if p.space_after else 0.04
                est_height_in += lines * line_h_in + space_after_in
            if est_height_in > box_h_in + 0.08:
                warnings.append(
                    f"Slide {s_idx}: textbox '{sh.text_frame.text[:35]}...' est_h={est_height_in:.2f}in > box_h={box_h_in:.2f}in"
                )
    return warnings


def build_presentation() -> None:
    build_workflow_diagram(DIAGRAM_PATH)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- SLIDE 1: TITLE SLIDE ---
    s1 = prs.slides.add_slide(blank)
    add_bg(s1, NAVY)

    accent_bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.4), Inches(0.14), Inches(3.8))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = BLUE
    accent_bar.line.fill.background()

    tb1 = s1.shapes.add_textbox(Inches(1.2), Inches(1.4), Inches(11.0), Inches(3.9))
    tf1 = tb1.text_frame
    tf1.word_wrap = True

    p = tf1.paragraphs[0]
    p.text = "ASSESSMENT AUTO-054"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = RGBColor(96, 165, 250)
    p.space_after = Pt(10)

    p2 = tf1.add_paragraph()
    p2.text = "Inventory Replenishment Draft Workflow"
    p2.font.size = Pt(38)
    p2.font.bold = True
    p2.font.color.rgb = WHITE
    p2.space_after = Pt(12)

    p3 = tf1.add_paragraph()
    p3.text = "Deterministic Low-Stock Detection, Idempotent Event Processing & Human Approval Queue\nFictional Retailer: Paper & Nib Stationery Co. (Synthetic Data Only)"
    p3.font.size = Pt(16)
    p3.font.color.rgb = RGBColor(203, 213, 225)
    p3.space_after = Pt(24)

    p4 = tf1.add_paragraph()
    p4.text = "Author: Purvik N Gowda   |   December 2026"
    p4.font.size = Pt(16)
    p4.font.bold = True
    p4.font.color.rgb = WHITE

    # Tech stack pills
    pills = ["Python 3.11", "Streamlit UI", "SQLite Persistence", "pytest (45 tests)", "Template Drafts (No LLM)"]
    px = 1.2
    for label in pills:
        pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(px), Inches(5.75), Inches(2.1), Inches(0.45))
        pill.adjustments[0] = 0.45
        pill.fill.solid()
        pill.fill.fore_color.rgb = RGBColor(30, 41, 59)
        pill.line.color.rgb = RGBColor(71, 85, 105)
        ptf = pill.text_frame
        ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = ptf.paragraphs[0]
        pp.text = label
        pp.alignment = PP_ALIGN.CENTER
        pp.font.size = Pt(11)
        pp.font.color.rgb = RGBColor(226, 232, 240)
        px += 2.25

    # --- SLIDE 2: PROBLEM & OBJECTIVES ---
    s2 = prs.slides.add_slide(blank)
    add_bg(s2, LIGHT_BG)
    add_header(s2, "Problem Statement & Workflow Objectives", "Why Paper & Nib Stationery Co. needs an automated, fault-tolerant draft pipeline", 2)

    add_card(
        s2, 0.6, 1.45, 5.9, 5.2,
        "Operational Challenges",
        [
            "Manual spreadsheet checks miss low-stock SKUs until items hit zero inventory.",
            "Malformed CSV/JSON feeds or a single bad row can halt naive batch scripts.",
            "Re-delivered stock webhooks create duplicate purchase requests without idempotency.",
            "Silent processing failures risk partial writes or lost replenishment triggers.",
            "Automated systems must never dispatch real supplier orders without human review.",
        ],
        accent=RED,
        body_size=13,
    )
    add_card(
        s2, 6.8, 1.45, 5.9, 5.2,
        "Solution Objectives",
        [
            "Accept CSV & JSON stock events and isolate invalid rows without crashing.",
            "Detect low stock at quantity <= threshold and compute reorder = (2 x threshold) - qty.",
            "Persist processed event_ids in SQLite to catch duplicates & payload conflicts across restarts.",
            "Roll back simulated failures atomically so failed events remain cleanly retryable.",
            "Present deterministic template drafts in a human Approve/Reject queue with CSV export.",
        ],
        accent=GREEN,
        body_size=13,
    )

    # --- SLIDE 3: WORKFLOW DIAGRAM ---
    s3 = prs.slides.add_slide(blank)
    add_bg(s3, LIGHT_BG)
    add_header(s3, "End-to-End Automation Workflow", "Row-isolated pipeline from file ingestion through atomic persistence to human review", 3)

    add_picture_fitted(s3, DIAGRAM_PATH, 0.55, 1.35, 12.23, 4.95)

    cap = s3.shapes.add_textbox(Inches(0.6), Inches(6.42), Inches(12.1), Inches(0.5))
    ctf = cap.text_frame
    ctf.word_wrap = True
    cp = ctf.paragraphs[0]
    cp.text = "Key Guarantee: Every step logs its outcome with UTC timestamp, event_id, and reason. Simulated failures roll back before commit."
    cp.font.size = Pt(12)
    cp.font.bold = True
    cp.font.color.rgb = SLATE

    # --- SLIDE 4: DESIGN & BUSINESS RULES ---
    s4 = prs.slides.add_slide(blank)
    add_bg(s4, LIGHT_BG)
    add_header(s4, "Architecture Design & Business Rules", "Clean separation between modular Python business logic (src/) and Streamlit UI (app.py)", 4)

    add_card(
        s4, 0.6, 1.4, 5.95, 5.3,
        "Modular Codebase (UI Separated from Logic)",
        [
            "src/models.py — StockEvent, RowOutcome, BatchResult, status & log constants.",
            "src/validation.py — CSV/JSON parsers + strict field checks (SKU, whole integers).",
            "src/rules.py — Low-stock check, reorder math, SHA-256 hash, template summary.",
            "src/database.py — SQLite schema, atomic BEGIN IMMEDIATE transactions, CSV export.",
            "src/processor.py — Row-by-row orchestrator isolating bad rows & failure rollbacks.",
            "app.py — Clean Streamlit UI delegating 100% of logic to src/.",
        ],
        accent=BLUE,
        body_size=12,
    )
    add_card(
        s4, 6.8, 1.4, 5.95, 5.3,
        "Documented Validation & Reorder Rules",
        [
            "SKU Format: Must match STN-0001 (^STN-\\d{4}$).",
            "Whole-Number Bounds: quantity >= 0, threshold > 0 (rejects floats, bools, negatives).",
            "Low-Stock Trigger: quantity <= threshold (includes boundary quantity == threshold).",
            "Suggested Reorder: (2 x threshold) - quantity; healthy stock creates zero drafts.",
            "Idempotency: Same event_id + same data -> DUPLICATE; changed data -> CONFLICT.",
            "Safety: Template wording only (no LLM, no paid APIs, no real purchase/email).",
        ],
        accent=TEAL,
        body_size=12,
    )

    # --- SLIDE 5: KEY FEATURES ---
    s5 = prs.slides.add_slide(blank)
    add_bg(s5, LIGHT_BG)
    add_header(s5, "Key Features Implemented", "Built for evaluator clarity (< 2-minute walkthrough) and production-style reliability", 5)

    features = [
        ("Dual CSV & JSON Ingestion", ["Supports file upload & one-click Sample JSON / CSV / Retry buttons.", "Safely rejects broken JSON or missing CSV columns without crashing."], BLUE),
        ("Batch Fault Isolation", ["Processes each row independently.", "One bad SKU or negative qty is logged without stopping valid items."], TEAL),
        ("Restart-Safe Idempotency", ["SQLite processed_events persists across app restarts.", "Flags exact repeats as DUPLICATE and changed payloads as CONFLICT."], AMBER),
        ("Atomic Failure Rollback", ["simulate_failure=true raises inside transaction and rolls back cleanly.", "Leaves zero partial draft so retrying succeeds immediately."], RED),
        ("Human Approval Queue", ["Review PENDING drafts with Approve / Reject + UTC timestamps.", "One-click CSV export of filtered or all replenishment drafts."], GREEN),
        ("Searchable Log Viewer", ["Filter logs by category (INVALID_INPUT, CONFLICT, etc.) or text.", "Includes Reset Demo Data & built-in How-to-Test guide."], BLUE),
    ]
    coords = [
        (0.6, 1.4), (4.72, 1.4), (8.84, 1.4),
        (0.6, 4.15), (4.72, 4.15), (8.84, 4.15),
    ]
    for (title, bullets, col), (lx, ty) in zip(features, coords):
        add_card(s5, lx, ty, 3.88, 2.5, title, bullets, accent=col, heading_size=14, body_size=12)

    # --- SLIDE 6: REAL APP SCREENSHOTS ---
    s6 = prs.slides.add_slide(blank)
    add_bg(s6, LIGHT_BG)
    add_header(s6, "Live Application Screenshots", "Captured from running Streamlit dashboard in headless Chrome (1440x900 @2x)", 6)

    imgs = [
        (SCREENSHOT_DIR / "01_dashboard_and_batch_results.png", "1. Ingestion & Batch Results", 0.55),
        (SCREENSHOT_DIR / "02_draft_approval_queue.png", "2. Retry + Approval Queue", 4.72),
        (SCREENSHOT_DIR / "03_event_and_error_logs.png", "3. Pending Actions & Log Viewer", 8.89),
    ]
    for img_path, label, x in imgs:
        add_picture_fitted(s6, img_path, x, 1.4, 3.9, 4.75)
        lbl = s6.shapes.add_textbox(Inches(x), Inches(6.22), Inches(3.9), Inches(0.45))
        ltf = lbl.text_frame
        ltf.word_wrap = True
        lp = ltf.paragraphs[0]
        lp.text = label
        lp.alignment = PP_ALIGN.CENTER
        lp.font.size = Pt(12)
        lp.font.bold = True
        lp.font.color.rgb = NAVY

    # --- SLIDE 7: TEST RESULTS ---
    s7 = prs.slides.add_slide(blank)
    add_bg(s7, LIGHT_BG)
    add_header(s7, "Automated Testing & Acceptance Verification", "45 pytest unit, integration, persistence, and UI tests passing (TEST_RESULTS.md)", 7)

    # Top KPI summary strip
    kpis = [
        ("45 / 45", "pytest Cases Passed", GREEN),
        ("0", "Failures or Skips", BLUE),
        ("3", "Synthetic Sample Files", TEAL),
        ("100%", "Acceptance Checks Verified", NAVY),
    ]
    kx = 0.6
    for val, lbl, col in kpis:
        box = s7.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(kx), Inches(1.4), Inches(2.85), Inches(1.15))
        box.adjustments[0] = 0.08
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = BORDER
        btf = box.text_frame
        btf.vertical_anchor = MSO_ANCHOR.MIDDLE
        bp1 = btf.paragraphs[0]
        bp1.text = val
        bp1.alignment = PP_ALIGN.CENTER
        bp1.font.size = Pt(24)
        bp1.font.bold = True
        bp1.font.color.rgb = col
        bp2 = btf.add_paragraph()
        bp2.text = lbl
        bp2.alignment = PP_ALIGN.CENTER
        bp2.font.size = Pt(11)
        bp2.font.color.rgb = MUTED
        kx += 3.08

    add_card(
        s7, 0.6, 2.8, 5.95, 3.95,
        "Test Suites Executed (python -m pytest -v)",
        [
            "test_validation.py (29 cases): JSON/CSV parsing, missing columns, SKU regex, bounds.",
            "test_rules.py (4 cases): Boundary qty == threshold, reorder math, template wording.",
            "test_processor_and_persistence.py (6 cases): Restart duplicates, conflicts, rollback + retry.",
            "test_ui_apptest.py (1 case): End-to-end Streamlit AppTest clicks & state updates.",
            "capture_screenshots.py: Live Chrome verification of DOM metrics, buttons, and logs.",
        ],
        accent=BLUE,
        body_size=11,
    )
    add_card(
        s7, 6.8, 2.8, 5.95, 3.95,
        "Brief Acceptance Checks Verified",
        [
            "Low-stock & boundary (qty == threshold) events create accurate PENDING drafts.",
            "Healthy stock (qty > threshold) produces zero drafts.",
            "Duplicate event_ids are blocked across batches and simulated app restarts.",
            "Invalid rows, malformed files, and simulated failures are logged with reason & time.",
            "Human Approve/Reject records timestamps only; zero real purchases or messages occur.",
        ],
        accent=GREEN,
        body_size=11,
    )

    # --- SLIDE 8: LIMITATIONS & NEXT STEPS ---
    s8 = prs.slides.add_slide(blank)
    add_bg(s8, LIGHT_BG)
    add_header(s8, "Limitations & Next Steps", "Honest assessment of demo trade-offs and a clear path to production readiness", 8)

    add_card(
        s8, 0.6, 1.45, 5.9, 5.2,
        "Current Limitations",
        [
            "Ephemeral Cloud Storage: On Streamlit Community Cloud, local SQLite disk resets on container sleep or redeploy.",
            "Single-Tenant Demo: No user authentication or role-based approval permissions.",
            "No External Dispatch: Approvals intentionally stop at status logging per assessment rules.",
            "Fixed SKU Format: Validation assumes single prefix STN-XXXX (4 digits).",
            "Batch-Only Trigger: Stock events are uploaded/loaded manually rather than pushed via webhook.",
        ],
        accent=AMBER,
        body_size=13,
    )
    add_card(
        s8, 6.8, 1.45, 5.9, 5.2,
        "Recommended Next Steps",
        [
            "Managed Database: Swap SQLite connection in InventoryRepository to PostgreSQL / Supabase.",
            "Webhook / Cron Ingestion: Add FastAPI endpoint or scheduled polling for live POS stock events.",
            "ERP & Email Adapter: Connect approved drafts to supplier purchase-order APIs behind RBAC.",
            "Configurable Rules: Allow per-category SKU patterns and lead-time safety stock multipliers.",
            "Audit Analytics: Track supplier lead times and approval turnaround metrics.",
        ],
        accent=BLUE,
        body_size=13,
    )

    warnings = check_text_overflow(prs)
    prs.save(str(PPTX_PATH))
    size_bytes = PPTX_PATH.stat().st_size
    size_mb = size_bytes / (1024 * 1024)
    print(f"Saved {PPTX_PATH} ({size_mb:.2f} MB, {len(prs.slides)} slides)")
    if warnings:
        print("OVERFLOW WARNINGS:")
        for w in warnings:
            print(" -", w)
    else:
        print("OVERFLOW CHECK: No text overflow detected across all slides.")
    assert size_bytes < 4 * 1024 * 1024, f"PPTX exceeds 4 MB: {size_bytes}"


if __name__ == "__main__":
    build_presentation()
