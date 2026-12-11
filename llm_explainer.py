import json

from llm_utils import LLMError, groq_chat


def explain_result(po, grn, invoice, result, model_name):
    failed = [x for x in result["checks"] if x["status"] == "FAIL"]
    if not failed:
        return ("All configured prototype checks passed. This is not payment approval; "
                "verify the source documents and business policy before proceeding.")

    names = ", ".join(x["check"] for x in failed)
    prompt = f"""Explain these invoice reconciliation exceptions to an accounts-payable user.
Use only the data below. Do not invent facts or recommend automatic payment.
For each failed check give three short bullets: what did not match, why it matters, what a human should verify next.
Mention uncertainty if a value is null. Be concise.

SUPPLIER: {json.dumps(po.get('supplier_name'))}
PO NUMBER: {json.dumps(po.get('po_number'))}
FAILED CHECKS: {json.dumps(failed, ensure_ascii=False)}"""
    try:
        text = groq_chat([{"role": "user", "content": prompt}], model_name,
                         temperature=0.2, max_tokens=900)
        return text or f"The model returned no explanation. Failed checks: {names}"
    except LLMError as exc:
        return f"LLM explanation unavailable: {exc}\n\nFailed checks: {names}"
