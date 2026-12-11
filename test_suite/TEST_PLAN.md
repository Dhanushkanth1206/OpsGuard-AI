# OpsGuard Test Plan - 10 realistic PO / GRN / Invoice sets

All companies and numbers are **fictional**. Invoices imitate the clean, web-generated style of
your PG receipt (coloured table header, bill-to box, totals box). Amounts use Indian digit grouping
(`1,40,500.00`), dates are written `21 Nov 2026`, and some invoices show only the `₹` sign - exactly the
things an extraction model must cope with.

Folder: `test_data/TCxx_<name>/{PO.pdf, GRN.pdf, Invoice.pdf}`  |  answers: `ground_truth.json`

## The 10 test cases

| ID | Scenario (what a real AP team sees) | Truth | Checks that should FAIL | Severity |
|---|---|---|---|---|
| TC01 | Perfect match, 2 lines, GST included, invoice shows only ₹ | MATCHED | none | - |
| TC02 | Ordered 400, **received 360**, vendor invoices 400 (over-billing) | EXCEPTION | Quantity three-way | High |
| TC03 | Rate raised 310 -> 335 with no PO amendment | EXCEPTION | Unit price, Invoice total vs PO | High |
| TC04 | Invoice quotes **PO-2026-1040** instead of PO-2026-1004 | EXCEPTION | PO reference | Medium |
| TC05 | Vendor name differs only by "Pvt Ltd" | MATCHED | none | Low |
| TC06 | PO in INR, invoice in **USD** (import vendor) | EXCEPTION | Currency, Unit price | High |
| TC07 | Invoice bills SKU **M12**, PO/GRN say M10 | EXCEPTION | Item code | Medium |
| TC08 | **Partial delivery** (30 of 50) invoiced for exactly 30 | MATCHED | none | - |
| TC09 | PO is pre-tax ("taxes extra"), invoice adds 18% GST | MATCHED | none | Low |
| TC10 | 3 lines; **line 2** billed 200 but only 150 received; line 1 is fine | EXCEPTION | Quantity three-way | **Critical** |

Mix: 4 correct invoices (tests false alarms) + 6 faulty invoices (tests missed errors).

## Metrics (standard AP-automation KPIs; targets are suggestions, not Finifi's published numbers)

### A. Decision layer - "did we make the right call?"
| Metric | Definition | Target |
|---|---|---|
| Decision accuracy | cases where system status == truth | >= 90% |
| Exception recall | bad invoices correctly flagged / all bad invoices | 100% |
| **False-approval rate** | bad invoices marked MATCHED / all bad invoices | **0%** (a miss means money paid wrongly) |
| False-exception rate | good invoices flagged / all good invoices | <= 15% (costs reviewer time) |
| Straight-through (STP) rate | good invoices auto-matched / all good invoices | >= 85% |
| Check-level accuracy | each of the 7 checks vs expected pass/fail | >= 95% |

### B. Extraction layer - "did the LLM read the documents correctly?"
| Metric | Definition | Target |
|---|---|---|
| Field accuracy | all fields equal to ground truth (numbers +/-0.01, text case-insensitive) | >= 90% |
| **Critical-field accuracy** | PO no, supplier, item code, qty, unit price, total, currency | >= 95% |
| Ungrounded-value rate | returned values that do not literally appear in the PDF text (hallucinations) | <= 1% |
| Extraction success | documents returning valid JSON without error | 100% |
| Latency | seconds per document (includes any free-tier waits) | < 10s |

## How to run
```powershell
cd opsguard
python test_suite/evaluate.py --mode oracle                  # no LLM: tests matching.py with perfect extraction
python test_suite/evaluate.py --mode llm                     # real pipeline via Groq (needs GROQ_API_KEY in .env)
python test_suite/evaluate.py --mode llm --cases TC02,TC10   # subset, saves free-tier quota
```
Reports are written to `test_suite/results/`. **Run oracle first.** If a case fails in oracle mode the
bug is in `matching.py`; if it passes in oracle but fails in llm mode, the model misread a document.
To test in the UI instead, upload the three PDFs of one folder.

## Baseline result of the current code (oracle mode, i.e. before any LLM mistakes)
Decision accuracy 70% | exception recall 83% | **false-approval 16.7% (TC10)** | false-exception 50% (TC05, TC09).
Cause: matching.py (a) compares only the first line item, (b) compares invoice total incl. GST with PO total,
(c) compares supplier names with exact equality. See `results/report_oracle.md`.

## Ideas for the next 10 tests
Scanned/image-only PDF (should be rejected clearly) | duplicate invoice number | invoice dated before PO |
credit note | two GRNs for one PO | freight/discount lines | rounding differences (+/-1 rupee) |
Hindi/regional-language text | multi-page invoice | PO amendment.
