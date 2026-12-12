# Implementation Notes — AUTO-054: Inventory Replenishment Draft Workflow

**Author:** Purvik N Gowda  
**Scenario:** Paper & Nib Stationery Co. (fictional stationery retailer, synthetic data only)

---

## 1. Approach & Architecture

The solution separates deterministic backend workflow logic (`src/`) from the interactive presentation layer (`app.py`):

1. **Strict Schema & Field Validation (`src/validation.py`):**
   - Parses `.json` (array or `{"events": [...]}`) and `.csv` (with UTF-8 BOM stripping and whitespace-trimmed headers) safely. Malformed syntax, empty payloads, unsupported extensions, or missing required columns raise `FileParseError`, which is caught and logged as `FILE_ERROR` without crashing.
   - Validates each row independently: `event_id` and `product_name` non-blank, `sku` matching `^STN-\d{4}$`, `quantity` whole number `>= 0` (rejecting booleans, floats, strings, and negatives), `threshold` whole number `> 0`, and optional boolean `simulate_failure`.
2. **Deterministic Rules & Template Summaries (`src/rules.py`):**
   - **Low-stock boundary rule:** `quantity <= threshold` triggers replenishment.
   - **Suggested reorder formula:** `(2 * threshold) - quantity`.
   - **Draft wording:** Generated from a deterministic Python string template—no LLM or external/paid APIs—including a clear reminder that no real purchase order or external message is sent.
3. **Atomic SQLite Persistence & Idempotency (`src/database.py`):**
   - Uses three tables (`processed_events`, `replenishment_drafts`, `event_logs`) in `data/inventory_workflow.db`.
   - **Duplicate & Conflict Detection:** Every completed valid event stores a SHA-256 fingerprint of `(sku, product_name, quantity, threshold)` in `processed_events`, surviving app restarts. Resending the same `event_id` with matching data logs `DUPLICATE`; resending it with changed fields logs `CONFLICT` with the exact field diff.
   - **Atomic Failure Rollback:** Simulated failures (`simulate_failure=True`) trigger `SimulatedProcessingError` inside a `BEGIN IMMEDIATE` transaction before `commit()`, causing an immediate `ROLLBACK`. Zero partial draft and zero `processed_events` entry remain, so retrying the event with `simulate_failure=False` succeeds cleanly.
4. **Batch Isolation (`src/processor.py`):**
   - Processes each row in isolation so one invalid row or simulated failure never halts subsequent valid rows in the same batch.
5. **Human-in-the-Loop UI (`app.py`):**
   - Single-page Streamlit dashboard featuring file upload, one-click synthetic sample loaders, per-row batch outcomes, a `PENDING` / `APPROVED` / `REJECTED` review queue with timestamps, CSV export, searchable/filterable log viewer, a <2-minute "How to Test" panel, and a "Reset Demo Data" button.

---

## 2. Workflow Diagram

```mermaid
flowchart TD
    A["Upload CSV/JSON or Click Sample Data"] --> B{"Parse File & Check Required Columns"}
    B -- "Malformed / Missing Cols" --> C["Log FILE_ERROR & Show Alert"]
    B -- "Valid Rows" --> D["For Each Row Independently"]
    D --> E{"Validate Schema (SKU, qty >= 0, threshold > 0)"}
    E -- "Invalid" --> F["Log INVALID_INPUT (Continue Batch)"]
    E -- "Valid" --> G{"event_id in processed_events?"}
    G -- "Yes, Same Hash" --> H["Log DUPLICATE (No Draft)"]
    G -- "Yes, Different Hash" --> I["Log CONFLICT + Diff (No Draft)"]
    G -- "No" --> J["Begin Atomic SQLite Transaction"]
    J --> K{"quantity <= threshold?"}
    K -- "No (Healthy)" --> L["Stage HEALTHY processed_event"]
    K -- "Yes (Low Stock)" --> M["Calc (2*threshold)-qty & Stage PENDING Draft"]
    L --> N{"simulate_failure == True?"}
    M --> N
    N -- "Yes" --> O["ROLLBACK Transaction & Log SIMULATED_FAILURE (Retryable)"]
    N -- "No" --> P["COMMIT Draft / Processed Event & Log Outcome"]
    P --> Q["Human Review in Queue: Approve / Reject + Timestamp (No External Action)"]
```

---

## 3. Tools & Stack

- **Language & Runtime:** Python 3.11
- **Web UI:** Streamlit (`app.py`)
- **Persistence:** SQLite (`sqlite3` standard library)
- **Testing:** `pytest` + `streamlit.testing.v1.AppTest`
- **Presentation & Diagrams:** `python-pptx`, `matplotlib`, `pillow`
- **Version Control & Hosting:** Git, GitHub, Streamlit Community Cloud (free tier)

---

## 4. Key Features Implemented

- Dual-format batch ingestion (`.json` and `.csv`) with strict row-level fault isolation.
- Boundary-accurate low-stock detection (`quantity <= threshold`) and deterministic reorder math (`2 * threshold - quantity`).
- Persistent duplicate and payload-conflict detection across batches and app restarts.
- Transactional simulated-failure rollback with one-click retry verification (`Load Retry Events`).
- Human-in-the-loop Approve / Reject queue with review timestamps and CSV export.
- Searchable, category-filtered audit & error log viewer.

---

## 5. Testing Summary

- **Automated tests (`tests/`):** 45 `pytest` tests across `test_validation.py`, `test_rules.py`, `test_processor_and_persistence.py`, and `test_ui_apptest.py` — all 45 passing (`TEST_RESULTS.md`).
- **Live browser verification:** Verified locally via headless Chrome against the running Streamlit app (`http://localhost:8501`) and on the deployed Streamlit Community Cloud instance.

---

## 6. How AI Tools Were Used

An AI coding assistant (Antigravity / Gemini) was used to accelerate scaffolding, draft module structure, generate synthetic stationery datasets, write comprehensive `pytest` edge-case suites, capture verification screenshots, assemble the `python-pptx` presentation, and organize documentation. All business rules, edge cases, SQLite transaction rollbacks, and test outputs were executed and verified directly on the local machine and deployed app.
