# Viva & Evaluator Walkthrough Notes — AUTO-054

This guide explains every module in plain English and prepares you for 10 likely evaluator questions during a live demo or viva.

---

## 1. Plain-English Module Guide

### `app.py` (Web User Interface — Streamlit)
- **What it does:** Displays the web dashboard in the browser so a store manager or evaluator can upload CSV/JSON files, click **Load Sample JSON / CSV / Retry Events**, review processing outcomes, approve or reject pending replenishment drafts, filter logs, export drafts as CSV, and reset demo data.
- **Key design point:** `app.py` contains **no business rules or SQL**. It simply calls functions from `src/` and displays the returned data.
- **Safety banner:** Clearly reminds reviewers that approving or rejecting a draft only updates the SQLite database—no real purchase order, email, or external webhook is ever triggered.

### `src/models.py` (Data Shapes & Constants)
- **What it does:** Defines the shared data structures (`StockEvent`, `ValidationResult`, `RowOutcome`, `BatchResult`) and fixed constant names (`PENDING`, `APPROVED`, `REJECTED`, log categories like `INVALID_INPUT`, `DUPLICATE`, `CONFLICT`, `SIMULATED_FAILURE`, and the SKU regex `^STN-\d{4}$`).
- **Why it helps:** Keeps spelling and status values consistent across every module so there are no typo bugs.

### `src/validation.py` (File Parsing & Input Checks)
- **What it does:**
  1. Reads `.json` (array or `{"events": [...]}`) and `.csv` files safely. If a file is empty, corrupted JSON, missing required columns, or the wrong file extension, it raises `FileParseError` instead of crashing the app.
  2. Checks every event row individually:
     - `event_id` and `product_name` must be present and non-blank.
     - `sku` must match `STN-0001` (`STN-` followed by 4 digits).
     - `quantity` must be a whole number `>= 0` (rejects negatives, decimals like `2.5`, booleans, and text).
     - `threshold` must be a whole number `> 0` (rejects `0`, negatives, decimals, and text).
     - `simulate_failure` is optional and defaults to `False`.

### `src/rules.py` (Pure Business Logic)
- **What it does:**
  - **Low-stock check (`is_low_stock`):** Returns `True` when `quantity <= threshold`. Notice the `<=` means boundary items (`quantity == threshold`) are treated as low stock.
  - **Reorder formula (`calculate_reorder_quantity`):** Computes `(2 * threshold) - quantity` to bring stock up to double the reorder threshold.
  - **Draft summary (`render_draft_summary`):** Formats a human-readable recommendation message from a fixed Python string template (deterministic, zero LLM, zero paid APIs).
  - **Fingerprint (`compute_payload_fingerprint`):** Creates a SHA-256 hash of `(sku, product_name, quantity, threshold)` so we can tell an exact duplicate apart from a conflicting payload. It intentionally ignores `simulate_failure` so retrying a failed event works cleanly.

### `src/database.py` (SQLite Persistence & Atomic Transactions)
- **What it does:** Manages three SQLite tables stored in `data/inventory_workflow.db`:
  1. `processed_events`: Stores each successfully completed `event_id` and its payload hash. This survives app restarts and powers duplicate/conflict detection.
  2. `replenishment_drafts`: Stores each low-stock draft (`PENDING`, `APPROVED`, or `REJECTED`), suggested reorder quantity, template summary, `created_at`, and `reviewed_at`.
  3. `event_logs`: Stores timestamped records of created drafts, healthy events, invalid rows, duplicates, conflicts, simulated failures, and human approvals/rejections.
- **Simulated failure rollback:** Inside `create_draft_atomically` and `record_healthy_event`, writes happen inside a SQLite `BEGIN IMMEDIATE` transaction. If `simulate_failure=True`, it raises `SimulatedProcessingError` before committing, triggering `conn.rollback()`. That guarantees zero partial drafts and zero `processed_events` entry.

### `src/processor.py` (Workflow Orchestrator)
- **What it does:** Loops through every row in a batch one by one:
  1. Validates the row (if bad -> logs `INVALID_INPUT` and **continues** to the next row).
  2. Checks `processed_events` by `event_id` (same data -> logs `DUPLICATE`; different data -> logs `CONFLICT`).
  3. Checks `quantity <= threshold` (healthy -> records `HEALTHY`; low stock -> creates `PENDING` draft inside an atomic transaction).
  4. Catches `SimulatedProcessingError` after rollback and logs `SIMULATED_FAILURE` so the row can be retried later.

### `src/sample_data.py` & `sample_data/`
- **What it does:** Provides one-click synthetic datasets (`sample_events.json`, `sample_events.csv`, `retry_events.json`) covering normal low-stock, healthy, boundary (`quantity == threshold`), out-of-stock (`quantity == 0`), invalid inputs, duplicates, conflicts, and simulated failures.

### `tests/`
- **What it does:** Automated `pytest` suite (`45` tests) covering validation edge cases, reorder math, template output, restart persistence, atomic rollback + retry, batch fault isolation, approval/rejection state transitions, CSV export, and Streamlit UI interactions (`AppTest`).

---

## 2. Top 10 Likely Evaluator Questions & Answers

**Q1. Why did you separate `src/` modules from `app.py` instead of writing everything inside Streamlit?**  
*Answer:* Keeping validation, business rules, SQLite persistence, and batch orchestration inside `src/` makes the core workflow independent of the UI. It lets us run fast unit and integration tests with `pytest` without needing a browser, and we could swap Streamlit for FastAPI or a CLI later without rewriting any business logic.

**Q2. How does your workflow guarantee that one bad row does not stop the rest of the batch?**  
*Answer:* `process_event_rows` in `src/processor.py` iterates row by row and handles `validate_event` errors, duplicates, conflicts, and `SimulatedProcessingError` per row, recording a `RowOutcome` and writing an `event_logs` entry before moving to the next row. File-level parsing errors (like broken JSON or missing CSV headers) are caught separately via `FileParseError` so the app never crashes.

**Q3. How do you handle `quantity == threshold` (the boundary case), and why?**  
*Answer:* `is_low_stock` uses `quantity <= threshold`, so when `quantity == threshold` it is treated as low stock and creates a draft with `reorder_quantity = (2 * threshold) - quantity = threshold`. This prevents stock from sitting right on the danger line without a replenishment recommendation.

**Q4. How does duplicate detection work after an app restart?**  
*Answer:* Every successfully processed valid event is saved in the SQLite `processed_events` table on disk (`data/inventory_workflow.db`) keyed by `event_id`. When the app restarts and receives the same `event_id` again, `repo.get_processed_event(event_id)` reads from SQLite, finds the existing record, compares the SHA-256 payload hash, and logs `DUPLICATE` without creating a second draft.

**Q5. What happens if the same `event_id` arrives again with different data (e.g., changed quantity or SKU)?**  
*Answer:* Because `processed_events` stores both `payload_hash` and `payload_json`, if `event_id` already exists in `processed_events` and the new hash does not match, the processor classifies it as a `CONFLICT` instead of a benign duplicate. It creates no new draft and logs the exact differing fields (e.g., `quantity: was 4, got 2`).

**Q6. What happens during a simulated failure, and how can that event be retried later?**  
*Answer:* When `simulate_failure=True`, `create_draft_atomically` stages the inserts inside a SQLite `BEGIN IMMEDIATE` transaction and then raises `SimulatedProcessingError` before `commit()`. The `except` block calls `conn.rollback()`, leaving zero draft row and zero `processed_events` row. A separate log write records `SIMULATED_FAILURE`. When the same `event_id` is sent again with `simulate_failure=False` (e.g., via **Load Retry Events**), it is absent from `processed_events` and succeeds cleanly.

**Q7. Why does `compute_payload_fingerprint` exclude `simulate_failure`?**  
*Answer:* `simulate_failure` is a test/control flag, not inventory payload data. Excluding it ensures that if an event is retried with `simulate_failure=False` (or compared later), it isn't falsely treated as a payload conflict.

**Q8. Why did you use templates instead of an LLM for draft summaries?**  
*Answer:* The brief marks a local LLM as optional, and deterministic string templates in `src/rules.py` produce accurate, auditable, instant summaries with zero API keys, zero cost, zero hallucination risk, and 100% reproducibility on Streamlit Community Cloud.

**Q9. Does clicking Approve send a purchase order or email?**  
*Answer:* No. `repo.review_draft` only updates `status` (`APPROVED` or `REJECTED`) and `reviewed_at` inside SQLite and appends an audit entry to `event_logs`. There are no email, Slack, webhook, or ERP calls anywhere in the codebase.

**Q10. What are the main limitations of deploying SQLite on Streamlit Community Cloud?**  
*Answer:* Streamlit Community Cloud uses ephemeral container storage—when the app sleeps or redeploys, the local SQLite file resets. For production multi-user deployment, `InventoryRepository` would be pointed at a managed database such as PostgreSQL or Supabase while keeping the rest of `src/` unchanged.
