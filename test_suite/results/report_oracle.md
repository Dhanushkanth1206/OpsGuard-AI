# OpsGuard evaluation report  (mode=oracle)

## A. Three-way-match decision metrics

| Metric | Result | Suggested target |
|---|---|---|
| Decision accuracy | 70.0% (7/10) | >= 90% |
| Exception recall (bad invoices caught) | 83.3% (5/6) | 100% |
| **False-approval rate** (bad invoice marked MATCHED) | 16.7% (1/6) | **0%** |
| False-exception rate (good invoice flagged) | 50.0% (2/4) | <= 15% |
| Straight-through rate (good invoices auto-matched) | 50.0% (2/4) | >= 85% |
| Check-level accuracy (7 checks x cases) | 95.7% | >= 95% |
| Cases that failed to process | 0/10 | 0 |

## C. Per-case results

| Case | Scenario | Truth | System | Pass | System flagged | Note |
|---|---|---|---|---|---|---|
| TC01 | Perfect three-way match (2 lines, GST included) | MATCHED | MATCHED | PASS | - |  |
| TC02 | Invoice quantity exceeds goods received (short delivery) | EXCEPTION | EXCEPTION | PASS | Quantity three-way check |  |
| TC03 | Invoice unit price higher than PO price | EXCEPTION | EXCEPTION | PASS | Unit price check, Invoice total vs PO total |  |
| TC04 | Invoice quotes a different PO number (digit transposition) | EXCEPTION | EXCEPTION | PASS | PO reference consistency |  |
| TC05 | Supplier legal-name variation (Pvt Ltd dropped) | MATCHED | EXCEPTION | FAIL | Supplier consistency | known rule limitation |
| TC06 | PO in INR, invoice in USD | EXCEPTION | EXCEPTION | PASS | Unit price check, Currency consistency |  |
| TC07 | Invoice bills a different SKU (M12 instead of M10) | EXCEPTION | EXCEPTION | PASS | Item code consistency |  |
| TC08 | Partial delivery invoiced correctly (30 of 50) | MATCHED | MATCHED | PASS | - |  |
| TC09 | PO is pre-tax; invoice adds 18% GST | MATCHED | EXCEPTION | FAIL | Invoice total vs PO total | known rule limitation |
| TC10 | 3-line order: line 2 over-billed, line 1 fine | EXCEPTION | MATCHED | FAIL | - | known rule limitation |

## D. Known limitations of the current matching rules (shown even with perfect extraction)

- **TC05**: matching.py compares supplier names with exact equality, so it raises a FALSE exception. Needs fuzzy name matching (e.g. strip Pvt/Ltd, similarity >= 0.9).
- **TC06**: 'Invoice total vs PO total' compares numbers across currencies (5,250 USD < 513,300 INR passes). Harmless here because other checks fail, but a gap.
- **TC09**: matching.py compares invoice TOTAL (incl. GST) to PO total (pre-tax), raising a FALSE exception. Compare invoice SUBTOTAL to PO subtotal, then validate GST separately.
- **TC10**: matching.py only inspects line item #1, so this bad invoice is approved as MATCHED (FALSE APPROVAL - the most dangerous failure). Needs per-line matching.