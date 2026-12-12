# Submission Summary — AUTO-054

**Author:** Purvik N Gowda  
**GitHub Repository:** [https://github.com/purvik-n/auto054-inventory-replenishment-workflow](https://github.com/purvik-n/auto054-inventory-replenishment-workflow)  
**Live Prototype Link (Streamlit Community Cloud):** *Pending deployment (to be updated after deploy)*  
**Presentation Deck:** `AUTO-054_Inventory_Replenishment_Presentation.pptx`

---

## Plain-Text Summary for "Detailed Implementation Notes" Box

```text
Assessment AUTO-054: Inventory Replenishment Draft Workflow (Paper & Nib Stationery Co. — Synthetic Demo)

Approach & Architecture:
I built a modular Python + Streamlit + SQLite automation workflow that cleanly separates core business logic (src/) from the web interface (app.py). Stock events arrive as JSON or CSV batches containing event_id, sku, product_name, quantity, threshold, and optional simulate_failure.

Validation & Fault Isolation:
src/validation.py parses CSV and JSON safely—rejecting malformed files, unsupported types, or missing required columns without crashing—and validates each row independently: non-blank event_id and product_name, SKU matching STN-0001 (^STN-\d{4}$), whole-number quantity >= 0, and whole-number threshold > 0. One invalid row is logged (INVALID_INPUT) without stopping the rest of the batch.

Stock Rules & Deterministic Drafts:
src/rules.py flags low stock when quantity <= threshold (including boundary quantity == threshold) and computes suggested reorder = (2 * threshold) - quantity. Healthy stock (quantity > threshold) produces zero drafts. Replenishment summaries are generated from a deterministic template (no LLM or paid APIs) and explicitly note that no real purchase order or external message is sent.

Idempotency, Conflict Detection & Failure Recovery:
src/database.py persists processed_events, replenishment_drafts, and event_logs in SQLite. Re-sending an existing event_id with identical payload data is logged as DUPLICATE across batches and app restarts; re-sending an event_id with differing values is logged as CONFLICT with the exact field differences. Simulated failures (simulate_failure=true) raise inside a BEGIN IMMEDIATE transaction and roll back atomically so no partial draft or processed_events record remains, allowing safe retries.

Human Review & Verification:
The Streamlit UI provides file upload, one-click sample JSON/CSV/retry loaders, per-row processing results, a PENDING/APPROVED/REJECTED approval queue with UTC timestamps, CSV draft export, searchable log filtering, a <2-minute How-to-Test panel, and Reset Demo Data. All 45 pytest unit, persistence, and Streamlit AppTest checks pass (TEST_RESULTS.md).
```
