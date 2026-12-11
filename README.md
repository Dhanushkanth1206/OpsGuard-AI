# OpsGuard AI — PDF Three-Way Invoice Matching

OpsGuard AI is a Streamlit prototype that extracts structured information from a **Purchase Order (PO)**, **Goods Receipt Note (GRN)** and **supplier Invoice**, then runs deterministic Python checks to identify mismatches. A Groq-hosted language model (Qwen by default) extracts document fields and explains exceptions in plain English.

> **Important:** This is a decision-support prototype, not an accounts-payable approval or payment system. Always verify extracted values against the original PDFs and have a human review exceptions.

## Demo screenshots

### 1. Upload the three documents
![Upload PO, GRN and Invoice](screenshots/01-upload-three-documents.webp)

### 2. Review extracted information
![Extracted document information](screenshots/02-extracted-information.webp)

### 3. Successful match
![Successful three-way match](screenshots/03-successful-three-way-match.webp)

### 4. Exception detection
![Exception detected](screenshots/04-exception-detected.webp)

### 5. LLM explanation
![LLM explanation for mismatches](screenshots/05-llm-exception-explanation.webp)

## How it works

1. Upload text-based PDF files for the PO, GRN and Invoice.
2. The extraction module sends document text to the configured Groq model and requests structured fields.
3. Python matching rules compare references, supplier, item code, received/invoiced quantity, unit price, currency and totals.
4. The app displays `MATCHED` or `EXCEPTION`, the individual checks, and a plain-English explanation of failed checks.
5. Download the machine-readable reconciliation report as JSON.

## Project structure

```text
opsguard_groq/
├── app.py                       # Streamlit user interface and workflow
├── config.py                    # Groq API and model configuration
├── extraction.py                # PDF text extraction and structured field extraction
├── llm_utils.py                 # Groq API request/retry helpers
├── llm_explainer.py              # LLM-generated exception explanations
├── matching.py                  # Deterministic three-way matching rules
├── requirements.txt             # Runtime dependencies
├── .env.example                 # Environment-variable template (no real key)
├── .gitignore                   # Excludes secrets and local environments
├── README.md                    # Setup, usage and project documentation
├── screenshots/                 # Application screenshots shown above
└── test_suite/
    ├── TEST_PLAN.md              # Test scenarios and expected behaviour
    ├── generate_test_data.py     # Test PDF generation utility
    ├── ground_truth.json         # Expected extraction/matching data
    ├── evaluate.py               # Oracle and LLM evaluation runner
    ├── requirements-dev.txt      # Test/evaluation dependencies
    └── test_data/                # PO, GRN and Invoice PDFs for test cases
```

## Requirements

- Windows 10/11, macOS or Linux
- Python 3.10 or newer (Python 3.11 recommended)
- Internet connection
- Groq API key and a model currently available to your Groq account

The LLM runs on Groq's cloud infrastructure; it is **not** downloaded or run locally. No GPU is required.

## Setup on Windows (PowerShell)

Open PowerShell in the extracted `opsguard_groq` project folder:

```powershell
# 1. Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Create your local environment file
Copy-Item .env.example .env

# 4. Open .env and add your Groq API key
notepad .env

# 5. Start the app
streamlit run app.py
```

In `.env`, replace the placeholder with your own key:

```dotenv
GROQ_API_KEY=your_actual_groq_api_key
GROQ_MODEL=qwen/qwen3.8-27b
MAX_PDF_CHARS=10000
GROQ_TIMEOUT=60
GROQ_REASONING_EFFORT=auto
```

Do not include quotation marks around the key unless required by your environment. Keep `.env` private. You can alternatively enter the key in the app's password field in the sidebar.

## Setup on macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add GROQ_API_KEY
streamlit run app.py
```

## Test suite

The included `test_suite` contains synthetic PO, GRN and Invoice PDFs for multiple matching and exception scenarios.

Run the rule-based/oracle evaluation (does not call the LLM):

```bash
python test_suite/evaluate.py --mode oracle
```

Run selected cases through the LLM pipeline (uses Groq API calls):

```bash
python test_suite/evaluate.py --mode llm --cases TC01,TC03
```

Run all LLM cases:

```bash
python test_suite/evaluate.py --mode llm
```

See [`test_suite/TEST_PLAN.md`](test_suite/TEST_PLAN.md) for scenario descriptions and evaluation details. Check `python test_suite/evaluate.py --help` if options differ in your local copy.

## Upload this project to GitHub

1. Extract `opsguard_groq_github.zip`.
2. Open the extracted `opsguard_groq` folder.
3. Confirm that `.env` does **not** exist in the project folder. Keep `.env.example`.
4. Create a new **public or private** repository on GitHub, for example `opsguard-ai`.
5. In PowerShell, navigate into the extracted project folder and run:

```powershell
git init
git add .
git status
```

6. Inspect `git status`. Make sure `.env`, `.venv/`, `__pycache__/` and real API keys are not listed.
7. Commit and connect the GitHub repository:

```powershell
git commit -m "Initial commit: OpsGuard AI three-way invoice matching"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/opsguard-ai.git
git push -u origin main
```

Replace `YOUR-USERNAME` with your GitHub username and use the repository URL shown by GitHub. If Git asks you to authenticate, complete the browser sign-in flow.

### GitHub web upload alternative

You can also create a repository on GitHub, choose **Add file → Upload files**, and upload the contents of the extracted project folder. Git is recommended because it is easier to update the project later.

## Baseline rule-engine evaluation

The included oracle test run was executed against the bundled synthetic test data. The current matching rules passed **7 of 10 scenarios (70% decision accuracy)**. The evaluation also found a **false-approval case**: TC10 (a later line item is over-billed, but the current matcher checks only the first line). TC05 and TC09 are false exceptions caused by exact supplier-name comparison and GST-inclusive invoice total comparison, respectively.

The detailed baseline output is included in [`test_suite/results/report_oracle.md`](test_suite/results/report_oracle.md). These results are important limitations, not production performance claims. Fix the false-approval and false-exception cases and rerun the test suite before presenting the project as reliable for invoice approval.

## Security and privacy

- **Never commit `.env` or an API key.** `.gitignore` excludes `.env`; verify with `git status` before committing.
- If a key was accidentally committed or shared, revoke it in the Groq console and create a replacement. Removing it in a later commit does not make the exposed key safe.
- PDF text is sent to Groq for extraction and explanation. Do not upload confidential supplier or company documents unless you are authorized to use that service.
- Use the synthetic sample PDFs in `test_suite/test_data/` for demonstrations.

## Current prototype limitations

- Scanned/image-only PDFs may not work because extraction expects selectable text.
- LLM extraction can be incorrect; verify the extracted JSON against the source PDFs.
- Matching coverage is limited to the implemented rules. Review `matching.py` and `test_suite/TEST_PLAN.md` for the actual checks and known test cases.
- A `MATCHED` result only means the configured checks passed; it is not proof that a document is genuine or that an invoice should be paid.
- Groq model IDs, availability and rate limits can change. Check the Groq console/model documentation and select a model available to your account.

## Disclaimer

Built as a learning and portfolio project to demonstrate PDF processing, LLM-assisted structured extraction, deterministic validation, exception reporting and a Streamlit interface. It is not intended for production financial decisions.
