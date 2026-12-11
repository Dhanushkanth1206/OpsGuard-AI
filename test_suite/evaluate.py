"""OpsGuard evaluation harness - measures extraction quality and three-way-match decisions.

  python test_suite/evaluate.py --mode oracle              # perfect extraction -> tests matching.py ONLY (instant, no LLM)
  python test_suite/evaluate.py --mode llm                       # real pipeline: PDF -> Groq LLM -> matching
  python test_suite/evaluate.py --mode llm --cases TC02,TC10    # only some cases (saves free-tier quota)

Run from the opsguard folder (needs GROQ_API_KEY in .env for --mode llm).
"""
import argparse
import json
import re
import sys
import time
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from matching import reconcile_documents  # noqa: E402

GT = json.loads((HERE / "ground_truth.json").read_text(encoding="utf-8"))
DOCS = {"purchase_order": "PO.pdf", "goods_receipt": "GRN.pdf", "invoice": "Invoice.pdf"}

HEADER = {
    "purchase_order": ["po_number", "supplier_name", "buyer_name", "document_date", "currency", "total_amount"],
    "goods_receipt": ["grn_number", "po_number", "supplier_name", "receipt_date"],
    "invoice": ["invoice_number", "po_number", "supplier_name", "invoice_date", "due_date", "currency",
                "subtotal", "tax_amount", "total_amount"],
}
LINE = {"purchase_order": ["item_code", "quantity", "unit_price", "line_total"],
        "goods_receipt": ["item_code", "quantity_received"],
        "invoice": ["item_code", "quantity", "unit_price", "line_total"]}
# fields whose error can cause a wrong approval/rejection
CRITICAL = {"po_number", "supplier_name", "currency", "total_amount", "item_code", "quantity",
            "quantity_received", "unit_price"}
CHECK_NAMES = ["PO reference consistency", "Supplier consistency", "Item code consistency",
               "Quantity three-way check", "Unit price check", "Currency consistency", "Invoice total vs PO total"]


def same(a, b):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return isclose(a, b, abs_tol=0.01)
    return re.sub(r"\s+", " ", str(a)).strip().casefold() == re.sub(r"\s+", " ", str(b)).strip().casefold()


def score_doc(kind, pred, truth):
    """Return list of (field, is_critical, correct)."""
    out = []
    for f in HEADER[kind]:
        out.append((f, f in CRITICAL, same(pred.get(f), truth.get(f))))
    p_lines = pred.get("line_items") or []
    for i, t_line in enumerate(truth["line_items"]):
        p_line = p_lines[i] if i < len(p_lines) and isinstance(p_lines[i], dict) else {}
        for f in LINE[kind]:
            out.append((f"line{i+1}.{f}", f in CRITICAL, same(p_line.get(f), t_line.get(f))))
    if len(p_lines) != len(truth["line_items"]):
        out.append(("line_count", True, False))
    return out


def ungrounded(pred, text):
    """Count critical values the model returned that do not literally appear in the PDF text."""
    flat = re.sub(r"[\s,]", "", text).casefold()
    bad = total = 0

    def chk(v):
        nonlocal bad, total
        if v is None:
            return
        total += 1
        if isinstance(v, (int, float)):
            cands = {f"{v:.2f}", f"{v:g}", str(int(v)) if float(v).is_integer() else f"{v:g}"}
            ok = any(c in flat for c in cands)
        else:
            ok = re.sub(r"[\s,]", "", str(v)).casefold() in flat
        bad += 0 if ok else 1

    for f in ("po_number", "supplier_name", "invoice_number", "grn_number", "total_amount"):
        chk(pred.get(f))
    for ln in pred.get("line_items") or []:
        if isinstance(ln, dict):
            for f in ("item_code", "quantity", "quantity_received", "unit_price"):
                chk(ln.get(f))
    return bad, total


def pct(n, d):
    return f"{100*n/d:.1f}%" if d else "n/a"


def run(mode, model, only=None):
    if mode == "llm":
        from config import groq_status
        from extraction import extract_document, pdf_to_text
        ok, msg = groq_status(model)
        print(msg)
        if not ok:
            sys.exit(1)

    rows = []
    for cid, case in GT.items():
        if only and cid not in only:
            continue
        rec = {"id": cid, "title": case["title"], "truth": case["expected_status"],
               "truth_fails": case["expected_failed_checks"], "limitation": case["known_limitation_of_current_rules"],
               "field_scores": [], "latency": [], "ungrounded": [0, 0], "errors": []}
        docs = {}
        for kind, fname in DOCS.items():
            truth_doc = case["ground_truth"][kind]
            if mode == "oracle":
                docs[kind] = truth_doc
                continue
            path = HERE / "test_data" / case["folder"] / fname
            raw = path.read_bytes()
            t0 = time.time()
            try:
                docs[kind] = extract_document(raw, fname, kind, model)
                rec["latency"].append(time.time() - t0)
                rec["field_scores"] += score_doc(kind, docs[kind], truth_doc)
                b, t = ungrounded(docs[kind], pdf_to_text(raw, fname))
                rec["ungrounded"][0] += b; rec["ungrounded"][1] += t
            except Exception as exc:
                rec["errors"].append(f"{kind}: {exc}")
        if len(docs) == 3:
            res = reconcile_documents(docs["purchase_order"], docs["goods_receipt"], docs["invoice"])
            rec["system"] = res["status"]
            rec["system_fails"] = [c["check"] for c in res["checks"] if c["status"] == "FAIL"]
        else:
            rec["system"] = "ERROR"; rec["system_fails"] = []
        rows.append(rec)
        print(f"{cid} truth={rec['truth']:<9} system={rec['system']:<9} "
              f"{'OK ' if rec['truth']==rec['system'] else 'DIFF'} fails={rec['system_fails']}")
    return rows


def report(rows, mode, model):
    n = len(rows)
    proc = [r for r in rows if r["system"] != "ERROR"]
    bad_truth = [r for r in rows if r["truth"] == "EXCEPTION"]
    good_truth = [r for r in rows if r["truth"] == "MATCHED"]
    correct = [r for r in proc if r["system"] == r["truth"]]
    false_appr = [r for r in bad_truth if r["system"] == "MATCHED"]
    caught = [r for r in bad_truth if r["system"] == "EXCEPTION"]
    false_exc = [r for r in good_truth if r["system"] == "EXCEPTION"]
    stp = [r for r in good_truth if r["system"] == "MATCHED"]
    chk_ok = chk_tot = 0
    for r in proc:
        for name in CHECK_NAMES:
            t_fail = name in r["truth_fails"]; s_fail = name in r["system_fails"]
            chk_tot += 1; chk_ok += (t_fail == s_fail)

    lines = []
    lines.append(f"# OpsGuard evaluation report  (mode={mode}{', model='+model if mode=='llm' else ''})\n")
    lines.append("## A. Three-way-match decision metrics\n")
    lines.append("| Metric | Result | Suggested target |\n|---|---|---|")
    lines.append(f"| Decision accuracy | {pct(len(correct), n)} ({len(correct)}/{n}) | >= 90% |")
    lines.append(f"| Exception recall (bad invoices caught) | {pct(len(caught), len(bad_truth))} ({len(caught)}/{len(bad_truth)}) | 100% |")
    lines.append(f"| **False-approval rate** (bad invoice marked MATCHED) | {pct(len(false_appr), len(bad_truth))} ({len(false_appr)}/{len(bad_truth)}) | **0%** |")
    lines.append(f"| False-exception rate (good invoice flagged) | {pct(len(false_exc), len(good_truth))} ({len(false_exc)}/{len(good_truth)}) | <= 15% |")
    lines.append(f"| Straight-through rate (good invoices auto-matched) | {pct(len(stp), len(good_truth))} ({len(stp)}/{len(good_truth)}) | >= 85% |")
    lines.append(f"| Check-level accuracy (7 checks x cases) | {pct(chk_ok, chk_tot)} | >= 95% |")
    lines.append(f"| Cases that failed to process | {n-len(proc)}/{n} | 0 |")

    if mode == "llm":
        allf = [x for r in rows for x in r["field_scores"]]
        crit = [x for x in allf if x[1]]
        ung = sum(r["ungrounded"][0] for r in rows); ungt = sum(r["ungrounded"][1] for r in rows)
        lat = [t for r in rows for t in r["latency"]]
        lines.append("\n## B. Extraction metrics (LLM layer)\n")
        lines.append("| Metric | Result | Suggested target |\n|---|---|---|")
        lines.append(f"| Field accuracy (all fields) | {pct(sum(x[2] for x in allf), len(allf))} | >= 90% |")
        lines.append(f"| **Critical-field accuracy** (PO no, supplier, item code, qty, price, total, currency) | {pct(sum(x[2] for x in crit), len(crit))} | >= 95% |")
        lines.append(f"| Ungrounded-value rate (answers not found in the PDF text) | {pct(ung, ungt)} | <= 1% |")
        lines.append(f"| Documents extracted without error | {pct(3*n - sum(len(r['errors']) for r in rows), 3*n)} | 100% |")
        if lat:
            lines.append(f"| Avg / max seconds per document | {sum(lat)/len(lat):.1f}s / {max(lat):.1f}s | < 10s (includes free-tier waits) |")
        lines.append("\nWorst fields (most frequent errors):\n")
        miss = {}
        for x in allf:
            if not x[2]:
                key = re.sub(r"^line\d+\.", "line.", x[0]); miss[key] = miss.get(key, 0) + 1
        for k, v in sorted(miss.items(), key=lambda kv: -kv[1])[:8]:
            lines.append(f"- `{k}`: {v} errors")

    lines.append("\n## C. Per-case results\n")
    lines.append("| Case | Scenario | Truth | System | Pass | System flagged | Note |\n|---|---|---|---|---|---|---|")
    for r in rows:
        ok = "PASS" if r["system"] == r["truth"] else "FAIL"
        note = ""
        if r["system"] != r["truth"] and r["limitation"]:
            note = "known rule limitation"
        if r["errors"]:
            note = "; ".join(r["errors"])[:80]
        lines.append(f"| {r['id']} | {r['title']} | {r['truth']} | {r['system']} | {ok} | {', '.join(r['system_fails']) or '-'} | {note} |")
    lines.append("\n## D. Known limitations of the current matching rules (shown even with perfect extraction)\n")
    for r in rows:
        if r["limitation"]:
            lines.append(f"- **{r['id']}**: {r['limitation']}")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["oracle", "llm"], default="oracle")
    from config import DEFAULT_MODEL
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--cases", default="", help="comma list, e.g. TC02,TC10")
    a = ap.parse_args()
    rows = run(a.mode, a.model, [c.strip().upper() for c in a.cases.split(",") if c.strip()])
    md = report(rows, a.mode, a.model)
    out = HERE / "results"; out.mkdir(exist_ok=True)
    (out / f"report_{a.mode}.md").write_text(md, encoding="utf-8")
    (out / f"report_{a.mode}.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
    print("\n" + md)
    print(f"\nSaved to {out}")
