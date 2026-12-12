# AUTO-054 — Inventory Replenishment Draft Workflow

**Author:** Purvik N Gowda  
**Scenario:** Paper & Nib Stationery Co. (Fictional stationery retailer — synthetic data only)  
**Live App:** *Pending Streamlit Community Cloud deployment (will be added upon deploy)*  
**Repository:** [https://github.com/purvik-n/auto054-inventory-replenishment-workflow](https://github.com/purvik-n/auto054-inventory-replenishment-workflow)

An automated, deterministic inventory replenishment draft workflow built with **Python, Streamlit, SQLite, and pytest**. It ingests mock JSON or CSV stock events, validates inputs strictly, detects low-stock items (including boundary `quantity == threshold`), generates template-based replenishment drafts for human approval, prevents duplicate/conflicting event processing across restarts, rolls back simulated failures atomically for safe retries, and logs all events without ever sending real purchases or external messages.

---

## Business Rules

- **Input Schema:** `event_id`, `sku`, `product_name`, `quantity`, `threshold`, and optional `simulate_failure`.
- **Validation Rules:**
  - `event_id` and `product_name` must be present and non-blank strings.
  - `sku` must match `STN-0001` (`^STN-\d{4}$`).
  - `quantity` must be a whole number `>= 0` (rejects decimals, booleans, negatives, and text).
  - `threshold` must be a whole number `> 0`.
  - Malformed JSON/CSV files or CSVs missing required columns are rejected safely and logged without crashing.
  - One invalid row never stops the remaining valid rows in the batch.
- **Stock & Reorder Rule:**
  - **Low Stock:** `quantity <= threshold` (includes boundary `quantity == threshold`).
  - **Suggested Reorder Formula:** `(2 × threshold) - quantity` (brings inventory to double the threshold).
  - **Healthy Stock:** `quantity > threshold` creates **no draft** (still records `event_id` as processed so duplicates are caught).
- **Idempotency & Conflict Handling:**
  - Repeated `event_id` with identical `(sku, product_name, quantity, threshold)` creates no new draft and logs `DUPLICATE` (persists in SQLite across app restarts).
  - Repeated `event_id` with differing payload values creates no new draft and logs `CONFLICT` with the exact field mismatch.
- **Simulated Failure & Retry:**
  - Events with `simulate_failure = true` trigger an intentional exception inside the SQLite transaction, rolling back any draft or processed-event row cleanly and logging `SIMULATED_FAILURE`. Resubmitting the same `event_id` with `simulate_failure = false` succeeds cleanly.
- **Human-in-the-Loop Safety:**
  - Approving or rejecting a `PENDING` draft only updates its `status` (`APPROVED` / `REJECTED`) and `reviewed_at` UTC timestamp in SQLite. **No purchase order, email, or external message is ever sent.**

---

## Project Structure

```text
├── app.py                        # Streamlit web dashboard (UI only)
├── src/
│   ├── models.py                 # Dataclasses, status constants, log categories
│   ├── validation.py             # CSV/JSON parsing and strict row validation
│   ├── rules.py                  # Low-stock check, reorder math, template summary, payload hash
│   ├── database.py               # SQLite repository, atomic transactions, CSV export
│   ├── processor.py              # Row-isolated batch orchestrator
│   └── sample_data.py            # Loader for built-in synthetic sample datasets
├── sample_data/
│   ├── sample_events.json        # 10 synthetic events (normal, healthy, boundary, invalid, dup, conflict, failure)
│   ├── sample_events.csv         # 9 synthetic CSV events covering all cases
│   └── retry_events.json         # Retry payloads for simulated-failure events (EVT-1008, EVT-2006)
├── tests/
│   ├── test_validation.py
│   ├── test_rules.py
│   ├── test_processor_and_persistence.py
│   └── test_ui_apptest.py
├── requirements.txt
├── TEST_RESULTS.md
├── IMPLEMENTATION_NOTES.md
└── VIVA_NOTES.md
```

---

## Local Setup & Run

```bash
# 1. Install runtime & test dependencies
python -m pip install -r requirements.txt

# 2. Run the Streamlit app
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`) and expand **"How to Test Every Case (< 2 Minutes)"** at the top of the page.

---

## Running Tests

```bash
python -m pytest -v
```

See [TEST_RESULTS.md](TEST_RESULTS.md) for the full 45-test output and acceptance-check mapping.

---

## Reasonable Design Decisions & Assumptions

1. **Deterministic Templates Instead of an LLM:** The assignment brief lists a local LLM as optional. Using deterministic string templates in `src/rules.py` ensures zero API cost, zero latency, zero hallucination risk, and reliable execution on Streamlit Community Cloud.
2. **Strict SKU Pattern (`^STN-\d{4}$`):** Enforces uppercase `STN-` followed by exactly 4 digits to catch casing, prefix, and length mistakes consistently.
3. **`product_name` Required Non-Blank:** Replenishment drafts require a readable product name; blank `product_name` values are logged as `INVALID_INPUT`.
4. **Healthy Events Tracked for Idempotency:** Processed healthy events are also saved in `processed_events` so duplicate/conflicting re-submissions of healthy `event_id`s are caught accurately.
5. **`simulate_failure` Excluded from Payload Fingerprint:** Allows an event that failed simulation to be retried cleanly with `simulate_failure: false` without triggering a false `CONFLICT`.

---

## Limitations

- **Ephemeral Cloud Storage on Streamlit Community Cloud:** Local disk (`data/inventory_workflow.db`) persists across local restarts, **but on Streamlit Community Cloud container storage is temporary and resets whenever the app sleeps or redeploys.** Production use would require a managed external database (e.g., PostgreSQL).
- **Single-Tenant Demo Database:** Designed for individual workflow evaluation without user authentication or multi-warehouse concurrency locks.
- **No External ERP / Email Integration:** By assessment rule, approvals never trigger real orders or external notifications.
