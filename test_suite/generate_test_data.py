"""Generates 10 realistic PO / GRN / Invoice sets (30 text-based PDFs) + ground_truth.json.

All companies, people and numbers are FICTIONAL. Layout style imitates modern web-generated
invoices (coloured table header, bill-to box, totals box).
Run:  pip install reportlab   then   python generate_test_data.py
"""
import json
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "test_data"
BUYER = "Greenleaf Foods Pvt Ltd"
BUYER_ADDR = ["Plot 14, ITPL Road, Whitefield", "Bengaluru, Karnataka 560066"]

# ---- fonts (DejaVu has the rupee sign; fall back to Helvetica + "Rs.") ----------------
REG, BOLD, RUPEE = "Helvetica", "Helvetica-Bold", "Rs."
for reg, bold in [("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                  ("C:/Windows/Fonts/DejaVuSans.ttf", "C:/Windows/Fonts/DejaVuSans-Bold.ttf"),
                  ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf")]:
    try:
        pdfmetrics.registerFont(TTFont("F", reg)); pdfmetrics.registerFont(TTFont("FB", bold))
        REG, BOLD, RUPEE = "F", "FB", "₹"
        break
    except Exception:
        continue


def inr(x):
    """Indian digit grouping: 1,14,000.00"""
    s = f"{x:.2f}"; whole, frac = s.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return f"{whole}.{frac}"


def usd(x):
    return f"{x:,.2f}"


def money(x, cur):
    return f"{RUPEE} {inr(x)}" if cur == "INR" else f"$ {usd(x)}"


def d(iso):
    y, m, dd = map(int, iso.split("-"))
    return date(y, m, dd).strftime("%-d %b %Y") if hasattr(date, "strftime") else iso


def dshow(iso):
    y, m, dd = map(int, iso.split("-"))
    return f"{dd} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][m-1]} {y}"


# ---- generic page renderer --------------------------------------------------------------
def render(path, *, title, color, top_left, meta, right_name, box_left, box_right,
           columns, rows, totals, notes):
    W, H = A4
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(title)
    L, R = 40, W - 40
    y = H - 60
    c.setFont(BOLD, 17); c.setFillColor(HexColor("#222222")); c.drawString(L, y, top_left)
    y -= 38
    c.setFont(BOLD, 15); c.drawString(L, y, title)
    c.setFont(BOLD, 12); c.drawRightString(R, y, right_name)
    c.setFont(REG, 9); c.setFillColor(HexColor("#666666"))
    for line in meta:
        y -= 15; c.drawString(L, y, line)
    # info box
    y -= 22
    c.setFillColor(HexColor("#f3f3f3")); c.roundRect(L, y - 78, R - L, 84, 6, stroke=0, fill=1)
    c.setFillColor(HexColor("#222222")); ty = y - 12
    c.setFont(REG, 8); c.drawString(L + 10, ty, box_left[0])
    c.setFont(BOLD, 10.5); c.drawString(L + 10, ty - 16, box_left[1])
    c.setFont(REG, 8.5)
    for i, ln in enumerate(box_left[2:]):
        c.drawString(L + 10, ty - 32 - i * 12, ln)
    c.setFont(BOLD, 9.5); c.drawRightString(R - 10, ty, box_right[0])
    c.setFont(REG, 8.5)
    for i, ln in enumerate(box_right[1:]):
        c.drawRightString(R - 10, ty - 14 - i * 12, ln)
    y -= 110
    # table
    c.setFillColor(HexColor(color)); c.rect(L, y - 8, R - L, 24, stroke=0, fill=1)
    c.setFillColor(white); c.setFont(BOLD, 8.5)
    xs = [L + 8]
    widths = [cw for _, cw, _ in columns]
    tot = sum(widths); avail = R - L - 16
    pos = L + 8
    cols_x = []
    for (name, cw, align) in columns:
        w = avail * cw / tot
        cols_x.append((pos, w, align)); pos += w
    for (name, _, _), (x, w, al) in zip(columns, cols_x):
        if al == "r": c.drawRightString(x + w - 6, y, name)
        else: c.drawString(x, y, name)
    y -= 30
    c.setFillColor(HexColor("#222222")); c.setFont(REG, 9)
    for row in rows:
        for val, (x, w, al) in zip(row, cols_x):
            if al == "r": c.drawRightString(x + w - 6, y, str(val))
            else: c.drawString(x, y, str(val))
        y -= 8; c.setStrokeColor(HexColor("#e5e5e5")); c.line(L, y, R, y); y -= 18
    # totals
    y -= 4
    c.setStrokeColor(HexColor("#dddddd")); c.rect(L + (R - L) * 0.5, y - 14 - 18 * len(totals), (R - L) * 0.5, 22 + 18 * len(totals))
    ty = y
    for i, (lab, val, bold) in enumerate(totals):
        c.setFont(BOLD if bold else REG, 10)
        c.drawString(L + (R - L) * 0.5 + 12, ty - 8, lab); c.drawRightString(R - 12, ty - 8, val); ty -= 18
    c.setFont(REG, 8.5); c.setFillColor(HexColor("#444444"))
    ny = y - 6
    for ln in notes:
        c.drawString(L, ny, ln); ny -= 13
    c.setFont(REG, 7.5); c.setFillColor(HexColor("#888888"))
    c.drawString(L, 50, "*This is a computer generated document and does not require signature. SAMPLE / FICTIONAL DATA FOR TESTING.")
    c.save()


def lines_total(lines):
    return round(sum(q * p for _, _, q, p, *rest in lines), 2)


# ---- scenario builder ---------------------------------------------------------------------
def build(cid, folder, title, vendors, nums, dates, cur, po_lines, grn_lines, inv_lines,
          po_gst, inv_gst, truth, inv_po_ref=None, grn_po_ref=None, show_code_on_inv=True,
          sev="", note="", limitation=""):
    """vendors=(po,grn,inv) supplier names. nums=(po_no, grn_no, inv_no). dates=(po,grn,inv)."""
    po_no, grn_no, inv_no = nums
    po_cur, inv_cur = cur
    f = (lambda x: money(x, "INR")) if po_cur == "INR" else (lambda x: money(x, "USD"))
    fi = (lambda x: money(x, "INR")) if inv_cur == "INR" else (lambda x: money(x, "USD"))
    out = OUT / folder; out.mkdir(parents=True, exist_ok=True)
    due = (date.fromisoformat(dates[2]) + timedelta(days=30)).isoformat()

    po_sub = lines_total(po_lines); po_tax = round(po_sub * po_gst, 2); po_total = round(po_sub + po_tax, 2)
    inv_sub = lines_total(inv_lines); inv_tax = round(inv_sub * inv_gst, 2); inv_total = round(inv_sub + inv_tax, 2)

    # PO
    totals = [("Sub Total", f(po_sub), False)]
    if po_gst:
        totals.append((f"GST @ {int(po_gst*100)}%", f(po_tax), False))
    totals.append(("Total", f(po_total), True))
    render(out / "PO.pdf", title="Purchase Order", color="#1f3a5f", top_left=BUYER,
           meta=[f"PO Number: {po_no}", f"PO Date: {dshow(dates[0])}", f"Currency: {po_cur}",
                 "Payment Terms: Net 30 days"],
           right_name=BUYER, box_left=["Vendor", vendors[0], "Supplier code: V-" + cid[2:] + "0", "GSTIN: 29AAAAA0000A1Z5 (sample)"],
           box_right=["Ship to / Bill to", *BUYER_ADDR, "Central Warehouse, Gate 2"],
           columns=[("#", 4, "l"), ("Item Code", 15, "l"), ("Description", 34, "l"), ("Qty", 9, "r"), ("Unit Price", 15, "r"), ("Line Total", 17, "r")],
           rows=[(i + 1, code, desc, q, (inr(p) if po_cur == "INR" else usd(p)), (inr(q * p) if po_cur == "INR" else usd(q * p)))
                 for i, (code, desc, q, p) in enumerate(po_lines)],
           totals=totals,
           notes=["Taxes extra as applicable." if not po_gst else "Prices inclusive of GST as shown above.", "Deliver within 15 days of PO date."])

    # GRN
    render(out / "GRN.pdf", title="Goods Receipt Note", color="#1b6b4a", top_left=BUYER,
           meta=[f"GRN No: {grn_no}", f"Receipt Date: {dshow(dates[1])}", f"Against PO: {grn_po_ref or po_no}",
                 "Received at: Central Warehouse, Gate 2"],
           right_name="Stores Department", box_left=["Received from", vendors[1], "Delivery challan: DC-" + cid[2:] + "7", "Vehicle: KA-01-AB-1234"],
           box_right=["Received by", "Stores Incharge", "Quality check: Completed"],
           columns=[("#", 4, "l"), ("Item Code", 16, "l"), ("Description", 36, "l"), ("Ordered", 12, "r"), ("Received", 12, "r"), ("Remarks", 18, "l")],
           rows=[(i + 1, code, desc, ordq, recq, "Short" if recq < ordq else "OK")
                 for i, (code, desc, ordq, recq) in enumerate(grn_lines)],
           totals=[("Total lines received", str(len(grn_lines)), True)],
           notes=["Goods inspected and accepted into stock for quantities shown as Received."])

    # Invoice
    itot = [("Sub Total", fi(inv_sub), False)]
    if inv_gst:
        itot.append((f"GST @ {int(inv_gst*100)}%", fi(inv_tax), False))
    itot.append(("Total", fi(inv_total), True))
    meta = [f"Invoice Date: {dshow(dates[2])}", f"Invoice No: {inv_no}", f"PO Ref: {inv_po_ref or po_no}", f"Due Date: {dshow(due)}"]
    if show_code_on_inv:
        meta.append(f"Currency: {inv_cur}")
    render(out / "Invoice.pdf", title="Invoice", color="#35268a", top_left=vendors[2].upper(),
           meta=meta, right_name=vendors[2],
           box_left=["Bill to", BUYER, *BUYER_ADDR],
           box_right=[vendors[2].upper(), "Industrial Estate, Peenya, Bengaluru 560058", "GSTIN: 29AAAAA0000A1Z5 (sample)"],
           columns=[("#", 4, "l"), ("Item Code", 15, "l"), ("Description", 30, "l"), ("HSN", 9, "l"), ("Qty", 8, "r"), ("Rate", 14, "r"), ("Amount", 16, "r")],
           rows=[(i + 1, code, desc, hsn, q, (inr(p) if inv_cur == "INR" else usd(p)), (inr(q * p) if inv_cur == "INR" else usd(q * p)))
                 for i, (code, desc, q, p, hsn) in enumerate(inv_lines)],
           totals=itot, notes=["Payment due as per agreed terms.", "Please quote the invoice number in all payments."])

    def pl(lines, qk="quantity"):
        return [{"item_code": c_, "description": ds, qk: q, "unit_price": p, "line_total": round(q * p, 2)}
                for c_, ds, q, p in lines]

    gt_docs = {
        "purchase_order": {"po_number": po_no, "supplier_name": vendors[0], "buyer_name": BUYER, "document_date": dates[0],
                           "currency": po_cur, "line_items": pl(po_lines), "total_amount": po_total},
        "goods_receipt": {"grn_number": grn_no, "po_number": grn_po_ref or po_no, "supplier_name": vendors[1], "receipt_date": dates[1],
                          "line_items": [{"item_code": c_, "description": ds, "quantity_received": rq} for c_, ds, oq, rq in grn_lines]},
        "invoice": {"invoice_number": inv_no, "po_number": inv_po_ref or po_no, "supplier_name": vendors[2], "invoice_date": dates[2],
                    "due_date": due, "currency": inv_cur,
                    "line_items": [{"item_code": c_, "description": ds, "quantity": q, "unit_price": p, "line_total": round(q * p, 2)}
                                   for c_, ds, q, p, h in inv_lines],
                    "subtotal": inv_sub, "tax_amount": inv_tax if inv_gst else None, "total_amount": inv_total},
    }
    return {"id": cid, "folder": folder, "title": title, "scenario": note, "severity": sev,
            "expected_status": truth[0], "expected_failed_checks": truth[1],
            "known_limitation_of_current_rules": limitation or None, "ground_truth": gt_docs}


def main():
    L = []
    # TC01 happy path, 2 lines
    L.append(build("TC01", "TC01_perfect_match", "Perfect three-way match (2 lines, GST included)",
        ("Sri Lakshmi Packaging Works",) * 3, ("PO-2026-1001", "GRN/26/0101", "SLP/26-27/0412"),
        ("2026-11-02", "2026-11-09", "2026-11-12"), ("INR", "INR"),
        [("CORR-BOX-L", "Corrugated box large", 500, 42.0), ("TAPE-48", "BOPP tape 48mm", 200, 35.0)],
        [("CORR-BOX-L", "Corrugated box large", 500, 500), ("TAPE-48", "BOPP tape 48mm", 200, 200)],
        [("CORR-BOX-L", "Corrugated box large", 500, 42.0, "4819"), ("TAPE-48", "BOPP tape 48mm", 200, 35.0, "3919")],
        0.18, 0.18, ("MATCHED", []), show_code_on_inv=False, sev="-",
        note="Everything agrees. Invoice shows only the rupee symbol (no 'INR' text), so extraction must infer the currency."))
    # TC02 over-billing vs GRN
    L.append(build("TC02", "TC02_billed_more_than_received", "Invoice quantity exceeds goods received (short delivery)",
        ("Bharat Stationery Mart",) * 3, ("PO-2026-1002", "GRN/26/0102", "BSM/2627/0881"),
        ("2026-11-03", "2026-11-10", "2026-11-13"), ("INR", "INR"),
        [("A4-PAPER-75", "A4 copier paper 75gsm (ream)", 400, 285.0)],
        [("A4-PAPER-75", "A4 copier paper 75gsm (ream)", 400, 360)],
        [("A4-PAPER-75", "A4 copier paper 75gsm (ream)", 400, 285.0, "4802")],
        0.12, 0.12, ("EXCEPTION", ["Quantity three-way check"]), sev="High",
        note="Ordered 400, only 360 received, vendor invoices all 400. Classic over-billing."))
    # TC03 price variance
    L.append(build("TC03", "TC03_unit_price_variance", "Invoice unit price higher than PO price",
        ("Coastal Cleaning Supplies",) * 3, ("PO-2026-1003", "GRN/26/0103", "CCS/26/0207"),
        ("2026-11-04", "2026-11-11", "2026-11-14"), ("INR", "INR"),
        [("FLR-CLN-5L", "Floor cleaner 5 litre", 120, 310.0)],
        [("FLR-CLN-5L", "Floor cleaner 5 litre", 120, 120)],
        [("FLR-CLN-5L", "Floor cleaner 5 litre", 120, 335.0, "3402")],
        0.18, 0.18, ("EXCEPTION", ["Unit price check", "Invoice total vs PO total"]), show_code_on_inv=False, sev="High",
        note="Rate raised from 310 to 335 without an amendment; total also exceeds PO."))
    # TC04 wrong PO ref
    L.append(build("TC04", "TC04_wrong_po_reference", "Invoice quotes a different PO number (digit transposition)",
        ("Mysore Electricals",) * 3, ("PO-2026-1004", "GRN/26/0104", "MYE/26/1175"),
        ("2026-11-05", "2026-11-12", "2026-11-15"), ("INR", "INR"),
        [("LED-12W", "LED bulb 12W cool white", 1000, 68.0)],
        [("LED-12W", "LED bulb 12W cool white", 1000, 1000)],
        [("LED-12W", "LED bulb 12W cool white", 1000, 68.0, "8539")],
        0.18, 0.18, ("EXCEPTION", ["PO reference consistency"]), inv_po_ref="PO-2026-1040", sev="Medium",
        note="Invoice says PO-2026-1040 instead of PO-2026-1004. Everything else agrees."))
    # TC05 supplier name variant
    L.append(build("TC05", "TC05_supplier_name_variation", "Supplier legal-name variation (Pvt Ltd dropped)",
        ("Sri Balaji Enterprises Pvt Ltd", "Sri Balaji Enterprises Pvt Ltd", "Sri Balaji Enterprises"),
        ("PO-2026-1005", "GRN/26/0105", "SBE/26-27/0093"),
        ("2026-11-06", "2026-11-13", "2026-11-16"), ("INR", "INR"),
        [("PUMP-SEAL-K", "Pump seal kit", 50, 1200.0)],
        [("PUMP-SEAL-K", "Pump seal kit", 50, 50)],
        [("PUMP-SEAL-K", "Pump seal kit", 50, 1200.0, "8484")],
        0.18, 0.18, ("MATCHED", []), show_code_on_inv=False, sev="Low (should auto-approve)",
        note="Same vendor, invoice omits 'Pvt Ltd'. A human accepts this; a strict string compare does not.",
        limitation="matching.py compares supplier names with exact equality, so it raises a FALSE exception. Needs fuzzy name matching (e.g. strip Pvt/Ltd, similarity >= 0.9)."))
    # TC06 currency mismatch
    L.append(build("TC06", "TC06_currency_mismatch", "PO in INR, invoice in USD",
        ("Global Pack Imports Ltd",) * 3, ("PO-2026-1006", "GRN/26/0106", "GPI-EXP-5521"),
        ("2026-11-07", "2026-11-14", "2026-11-17"), ("INR", "USD"),
        [("STRETCH-500", "Stretch film roll 500mm", 300, 1450.0)],
        [("STRETCH-500", "Stretch film roll 500mm", 300, 300)],
        [("STRETCH-500", "Stretch film roll 500mm", 300, 17.5, "3920")],
        0.18, 0.0, ("EXCEPTION", ["Currency consistency", "Unit price check"]), sev="High",
        note="Vendor billed 17.50 USD per roll against a 1,450 INR PO. The total check passes vacuously because 5,250 < 513,300 (it ignores currency).",
        limitation="'Invoice total vs PO total' compares numbers across currencies (5,250 USD < 513,300 INR passes). Harmless here because other checks fail, but a gap."))
    # TC07 item code mismatch
    L.append(build("TC07", "TC07_item_code_mismatch", "Invoice bills a different SKU (M12 instead of M10)",
        ("Deccan Hardware Traders",) * 3, ("PO-2026-1007", "GRN/26/0107", "DHT/26/6630"),
        ("2026-11-08", "2026-11-15", "2026-11-18"), ("INR", "INR"),
        [("SS-BOLT-M10", "Stainless steel bolt M10", 2000, 14.5)],
        [("SS-BOLT-M10", "Stainless steel bolt M10", 2000, 2000)],
        [("SS-BOLT-M12", "Stainless steel bolt M12", 2000, 14.5, "7318")],
        0.18, 0.18, ("EXCEPTION", ["Item code consistency"]), show_code_on_inv=False, sev="Medium",
        note="Quantity and price agree, but the invoice item is a different (usually costlier) SKU."))
    # TC08 partial delivery billed correctly
    L.append(build("TC08", "TC08_partial_delivery_valid", "Partial delivery invoiced correctly (30 of 50)",
        ("Anand Office Furniture",) * 3, ("PO-2026-1008", "GRN/26/0108", "AOF/26-27/0310"),
        ("2026-11-09", "2026-11-16", "2026-11-19"), ("INR", "INR"),
        [("CHAIR-ERGO", "Ergonomic office chair", 50, 6400.0)],
        [("CHAIR-ERGO", "Ergonomic office chair", 50, 30)],
        [("CHAIR-ERGO", "Ergonomic office chair", 30, 6400.0, "9401")],
        0.18, 0.18, ("MATCHED", []), sev="-",
        note="Only 30 of 50 chairs delivered; vendor bills exactly 30. Must NOT be flagged (tests false positives)."))
    # TC09 GST added on pre-tax PO
    L.append(build("TC09", "TC09_gst_on_pretax_po", "PO is pre-tax; invoice adds 18% GST",
        ("Southern Tech Distributors",) * 3, ("PO-2026-1009", "GRN/26/0109", "STD/26/1448"),
        ("2026-11-10", "2026-11-17", "2026-11-20"), ("INR", "INR"),
        [("NET-SW-24P", "24-port network switch", 10, 8500.0)],
        [("NET-SW-24P", "24-port network switch", 10, 10)],
        [("NET-SW-24P", "24-port network switch", 10, 8500.0, "8517")],
        0.0, 0.18, ("MATCHED", []), show_code_on_inv=False, sev="Low (should auto-approve)",
        note="PO says 'Taxes extra'; invoice correctly adds GST. Every Indian invoice looks like this.",
        limitation="matching.py compares invoice TOTAL (incl. GST) to PO total (pre-tax), raising a FALSE exception. Compare invoice SUBTOTAL to PO subtotal, then validate GST separately."))
    # TC10 multi-line, mismatch on line 2
    L.append(build("TC10", "TC10_multiline_second_line_overbilled", "3-line order: line 2 over-billed, line 1 fine",
        ("Hosur Auto Components",) * 3, ("PO-2026-1010", "GRN/26/0110", "HAC/26/0725"),
        ("2026-11-11", "2026-11-18", "2026-11-21"), ("INR", "INR"),
        [("BRK-PAD-F", "Brake pad set front", 100, 850.0), ("OIL-FLT-S", "Oil filter standard", 200, 120.0),
         ("AIR-FLT-S", "Air filter standard", 150, 210.0)],
        [("BRK-PAD-F", "Brake pad set front", 100, 100), ("OIL-FLT-S", "Oil filter standard", 200, 150),
         ("AIR-FLT-S", "Air filter standard", 150, 150)],
        [("BRK-PAD-F", "Brake pad set front", 100, 850.0, "8708"), ("OIL-FLT-S", "Oil filter standard", 200, 120.0, "8421"),
         ("AIR-FLT-S", "Air filter standard", 150, 210.0, "8421")],
        0.28, 0.28, ("EXCEPTION", ["Quantity three-way check"]), show_code_on_inv=False, sev="Critical",
        note="Line 2: PO 200, received 150, invoiced 200. Line 1 is perfect, so a first-line-only check misses it.",
        limitation="matching.py only inspects line item #1, so this bad invoice is approved as MATCHED (FALSE APPROVAL - the most dangerous failure). Needs per-line matching."))

    gt = {c["id"]: c for c in L}
    (Path(__file__).resolve().parent / "ground_truth.json").write_text(json.dumps(gt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(L)*3} PDFs under {OUT} and ground_truth.json")


if __name__ == "__main__":
    main()
