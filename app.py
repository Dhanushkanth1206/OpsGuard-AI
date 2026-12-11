import json
import os
import time

import pandas as pd
import streamlit as st

from config import DEFAULT_MODEL, get_api_key, groq_status
from extraction import extract_document
from llm_explainer import explain_result
from matching import reconcile_documents


def show_table(df):
    """Works on both old and new Streamlit versions."""
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True)


@st.cache_data(ttl=300, show_spinner=False)
def cached_status(model, key):
    """Check the key/model at most once every 5 minutes (not on every click)."""
    return groq_status(model)


st.set_page_config(page_title="OpsGuard AI", page_icon="🧾", layout="wide")
st.title("🧾 OpsGuard AI — Three-Way Invoice Matching")
st.caption("Upload a Purchase Order, Goods Receipt Note and Invoice. A Qwen model (via Groq) "
           "extracts the fields; Python performs the matching; the model explains exceptions. "
           "The model runs on Groq's free cloud API.")

with st.sidebar:
    st.header("Settings")
    key_in = st.text_input("Groq API key", type="password",
                           help="Free key from console.groq.com/keys. You can also put it in the .env file.")
    if key_in.strip():
        os.environ["GROQ_API_KEY"] = key_in.strip()   # kept in memory only, not saved to disk
    model_name = st.text_input("Groq model", value=DEFAULT_MODEL,
                               help="qwen/qwen3.8-27b (default), openai/gpt-oss-20b, openai/gpt-oss-120b")
    ok, message = cached_status(model_name, get_api_key())
    (st.success if ok else st.error)(message)
    st.info("Free tier is rate limited (the docs list about 30 requests/min and 8,000 tokens/min for "
            "these models). The app waits and retries automatically, so a run can pause briefly.")
    st.warning("Privacy: the text of your PDFs is sent to Groq's servers. Use sample data unless "
               "your company allows cloud AI.")
    st.markdown("**Workflow**\n1. Upload three text-based PDFs\n2. Extract structured fields\n"
                "3. Validate and match\n4. Review exception explanations")

c1, c2, c3 = st.columns(3)
with c1:
    po_file = st.file_uploader("1. Purchase Order (PO)", type=["pdf"], key="po")
with c2:
    grn_file = st.file_uploader("2. Goods Receipt Note (GRN)", type=["pdf"], key="grn")
with c3:
    invoice_file = st.file_uploader("3. Supplier Invoice", type=["pdf"], key="invoice")

if st.button("Extract and reconcile", type="primary",
             disabled=not all([po_file, grn_file, invoice_file])):
    for k in ("extracted", "result", "explanation"):
        st.session_state.pop(k, None)
    try:
        jobs = [("Purchase Order", po_file, "purchase_order"),
                ("Goods Receipt", grn_file, "goods_receipt"),
                ("Invoice", invoice_file, "invoice")]
        extracted = {}
        progress = st.progress(0.0, text="Starting...")
        for i, (label, f, doc_type) in enumerate(jobs):
            progress.progress(i / 4, text=f"Reading {label} with {model_name}...")
            t0 = time.time()
            extracted[doc_type] = extract_document(f.getvalue(), f.name, doc_type, model_name)
            st.write(f"✔ {label} extracted in {time.time() - t0:.0f}s")
        st.session_state["extracted"] = extracted

        progress.progress(0.75, text="Running deterministic three-way matching...")
        result = reconcile_documents(extracted["purchase_order"], extracted["goods_receipt"],
                                     extracted["invoice"])
        st.session_state["result"] = result

        progress.progress(0.85, text="Generating a plain-English explanation...")
        st.session_state["explanation"] = explain_result(
            extracted["purchase_order"], extracted["goods_receipt"], extracted["invoice"],
            result, model_name)
        progress.progress(1.0, text="Done")
    except Exception as exc:
        st.error(f"Could not complete processing: {exc}")
        st.info("Check the sidebar: the API key must be valid and the model available. "
                "PDFs must contain selectable text (not scanned images).")

if "extracted" in st.session_state:
    docs = st.session_state["extracted"]
    st.divider()
    st.header("1. Extracted information")
    st.caption("Small local models can make mistakes - always compare these fields with the PDFs.")
    tabs = st.tabs(["Purchase Order", "Goods Receipt", "Invoice"])
    for tab, key in zip(tabs, ["purchase_order", "goods_receipt", "invoice"]):
        with tab:
            st.json(docs[key])

if "result" in st.session_state:
    result = st.session_state["result"]
    docs = st.session_state["extracted"]
    st.divider()
    st.header("2. Three-way matching result")
    if result["status"] == "MATCHED":
        st.success("MATCHED — no rule violations were found.")
    else:
        st.error("EXCEPTION — one or more checks failed. Review before approving or paying.")
    a, b, c = st.columns(3)
    a.metric("Checks passed", result["checks_passed"])
    b.metric("Checks failed", result["checks_failed"])
    c.metric("Overall status", result["status"])
    show_table(pd.DataFrame(result["checks"]).astype(str))
    st.subheader("3. LLM explanation")
    st.markdown(st.session_state.get("explanation", "No explanation was generated."))
    with st.expander("View complete machine-readable result"):
        st.json(result)
    st.download_button("Download reconciliation report (JSON)",
                       data=json.dumps({"documents": docs, "reconciliation": result,
                                        "explanation": st.session_state.get("explanation")}, indent=2),
                       file_name="opsguard_reconciliation_report.json",
                       mime="application/json")
    st.warning("Prototype only: matching is a decision-support check. A human must review exceptions; "
               "this app does not approve invoices or make payments.")
