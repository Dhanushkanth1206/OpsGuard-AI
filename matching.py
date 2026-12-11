from math import isclose

TOLERANCE = 0.01

def _norm(value):
    return str(value or "").strip().casefold()

def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _check(name, passed, expected, actual, detail):
    return {"check": name, "status": "PASS" if passed else "FAIL",
            "expected": expected, "actual": actual, "detail": detail}

def _first_line(doc, qty_key):
    lines = doc.get("line_items") or []
    if not lines:
        return None
    line = lines[0]
    return line if isinstance(line, dict) else None

def reconcile_documents(po, grn, invoice):
    checks = []

    po_no = po.get("po_number")
    grn_po = grn.get("po_number")
    inv_po = invoice.get("po_number")
    checks.append(_check("PO reference consistency",
        bool(po_no) and _norm(po_no) == _norm(grn_po) == _norm(inv_po),
        po_no, {"GRN": grn_po, "Invoice": inv_po},
        "The PO number on the GRN and invoice must match the uploaded purchase order."))

    po_supplier = po.get("supplier_name")
    grn_supplier = grn.get("supplier_name")
    inv_supplier = invoice.get("supplier_name")
    checks.append(_check("Supplier consistency",
        bool(po_supplier) and _norm(po_supplier) == _norm(grn_supplier) == _norm(inv_supplier),
        po_supplier, {"GRN": grn_supplier, "Invoice": inv_supplier},
        "Supplier names must agree across all three documents. Name variations may need human review."))

    po_line = _first_line(po, "quantity")
    grn_line = _first_line(grn, "quantity_received")
    inv_line = _first_line(invoice, "quantity")
    codes = [x.get("item_code") if x else None for x in [po_line, grn_line, inv_line]]
    checks.append(_check("Item code consistency",
        all(codes) and _norm(codes[0]) == _norm(codes[1]) == _norm(codes[2]),
        codes[0], {"GRN": codes[1], "Invoice": codes[2]},
        "The first line item's code must match across PO, GRN and invoice."))

    po_qty = _number(po_line.get("quantity")) if po_line else None
    grn_qty = _number(grn_line.get("quantity_received")) if grn_line else None
    inv_qty = _number(inv_line.get("quantity")) if inv_line else None
    qty_ok = all(x is not None for x in [po_qty, grn_qty, inv_qty]) and inv_qty <= grn_qty and grn_qty <= po_qty
    checks.append(_check("Quantity three-way check", qty_ok,
        {"invoice_quantity": f"≤ GRN received quantity; GRN quantity ≤ PO quantity",
         "PO_quantity": po_qty}, {"GRN_received": grn_qty, "Invoice_quantity": inv_qty},
        "Invoice quantity must not exceed the quantity received, and received quantity must not exceed the PO quantity."))

    po_price = _number(po_line.get("unit_price")) if po_line else None
    inv_price = _number(inv_line.get("unit_price")) if inv_line else None
    price_ok = po_price is not None and inv_price is not None and isclose(po_price, inv_price, abs_tol=TOLERANCE)
    checks.append(_check("Unit price check", price_ok, po_price, inv_price,
        f"Invoice unit price must match PO unit price within {TOLERANCE:.2f} currency units."))

    po_currency = po.get("currency")
    inv_currency = invoice.get("currency")
    checks.append(_check("Currency consistency",
        bool(po_currency) and _norm(po_currency) == _norm(inv_currency),
        po_currency, inv_currency, "PO and invoice currencies must match."))

    po_total = _number(po.get("total_amount"))
    inv_total = _number(invoice.get("total_amount"))
    if po_total is not None and inv_total is not None:
        total_ok = inv_total <= po_total + TOLERANCE
    else:
        total_ok = False
    checks.append(_check("Invoice total vs PO total", total_ok, po_total, inv_total,
        "Invoice total must not exceed the PO total. Confirm tax, freight and approved changes separately."))

    failed = sum(1 for item in checks if item["status"] == "FAIL")
    return {"status": "MATCHED" if failed == 0 else "EXCEPTION",
            "checks_passed": len(checks) - failed, "checks_failed": failed,
            "checks": checks,
            "important_scope_note": "Demo logic compares the first line item only; it does not yet support multi-line aggregation, partial/multiple GRNs, tax rules, freight, discounts or approved PO amendments."}
