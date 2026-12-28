# Stoneway Operations — Streamlit Edition v3

A GitHub-ready Python application for project management, employee and client views, and the quote → contract → invoice → payment workflow. The blue table layout follows the supplied Stoneway sample. The green logo is an approximate wordmark; replace with the official standalone artwork before public use.

## Deploy your demo on Streamlit Community Cloud

1. Create a private GitHub repository named `stoneway-streamlit` (or use your existing Stoneway repo).
2. Extract the ZIP and upload **the contents of the extracted folder**, not the ZIP and not a nested enclosing folder. Keep `app.py`, `stoneway_data.py`, `documents.py`, and `requirements.txt` at the repository root. Preserve `.streamlit/config.toml` if possible.
3. Open https://share.streamlit.io and sign in using GitHub. Authorize the repository if prompted.
4. Choose **Create app → Yup, I have an app**. Select the repository, branch `main` and file path `app.py`.
5. Deploy. Streamlit generates a `streamlit.app` URL. Keep the app private and use sample data during design.
6. Commit future code changes to that same GitHub repo and branch; Streamlit updates the deployed app. Use the Streamlit app link to review changes.

No Render account is required. The default demo mode uses fictional sample projects and a **per-session** workspace. Refreshing or restarting the Streamlit session may reset demo data; it is not a shared business database. The role selector is a demonstration only. Do not upload real customer records or confidential files unless secure shared mode is configured and reviewed.

## Run locally

Python 3.11 or 3.12 recommended. Open a terminal in the directory containing `app.py`:

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501.

## Updating from v1 or v2 (preserve existing quotes)

Before committing the updated code, if using the demonstration workspace, open **Company settings → Export records (JSON)** and save the backup. A code redeploy can clear Streamlit demo session data. After updating, use **Company settings → Restore a previous demo backup** to restore the previous export. Restoration replaces the current demo records and retains original quote numbers, contents and revision history. Keep the backup file; do not upload customer records to GitHub. A configured shared database is retained and does not require restoring a demo backup. Existing contracts without terms are not silently rewritten: create a new revision to add clauses. Old quotes without a recorded approximate start date display a dash; create a new revision to enter it rather than treating an old completion date as a start date.

## Workflow

- **Projects:** Create and edit projects, client contact, project schedule, team assignment, progress and completion. Upload pictures and PDF designs; mark individual files shared with the client.
- **Quote:** Select a project, fill the formatted quotation editor, including the approximate start date. Line items, discount, HST and totals update automatically; review the live preview. Save the quote as Draft and download the formatted PDF. Record sent and accepted statuses after they actually occur.
- **Contract:** In Quotes, select the accepted quotation and press **Create contract**, or use **Contracts → New contract from accepted quote**. Review the source quote number/revision and exact accepted pricing. Confirm planned start and target completion dates, enter authorized signatories and edit the standard terms/special conditions. Press **Create contract agreement** to allocate a new contract number and create a draft. The PDF preserves the blue-table pricing layout on page one and adds a linked terms-and-conditions page, including client/company signature and date boxes. Additional lengthy clauses may flow to later pages. Company settings → Standard contract terms controls defaults for future contracts only. Every contract revision retains its own clause snapshot. Record Signed only after both parties actually sign the agreement outside the app; electronic signatures are not collected.
- **Invoice:** Convert the signed contract into a draft invoice, then review and mark issued. Record actual deposits/partial payments manually, with date, method and reference. The outstanding balance updates automatically.
- **Revision history:** A new revision requires a reason, keeps the prior document snapshots and returns the current document to Draft. Existing downstream records remain linked to the original source revision; they are not silently rewritten.
- **Payment ledger:** Track unpaid, partially paid, paid and overdue invoices. Quotes and contracts display Required deposit, without a balance-after-deposit row or HST registration number. HST remains in the commercial totals. Invoices retain the HST registration number, actual payments and balance due. Required deposits entered on quote/contract are payment terms, not money received. Record actual receipts against invoices.
- **Client:** Read only assigned active projects, current non-draft documents, shared files and schedule. Completing or cancelling a project removes future client access. Copies already downloaded cannot be recalled.
- **Employees:** Read all projects, schedules and team files; commercial records are administrator-only by default.

The demonstration deliberately includes a fictional flooring example with subtotal CAD 5,140.00, HST CAD 668.20 (13%), total CAD 5,808.20, and a CAD 1,500.00 recorded deposit.

## Optional shared mode (pilot only)

This version includes an optional transactional SQLite or PostgreSQL store and password-hashed sign-ins for admin/employee/client roles. For a cloud pilot, use a **durable PostgreSQL database**, not an ephemeral Community Cloud filesystem. The database connection must be reachable by your Streamlit host; use TLS, restricted credentials and database backups. Do not commit credentials to GitHub.

In the Streamlit app's settings → Secrets (or locally via private `.streamlit/secrets.toml`, which is gitignored), configure:

```toml
STONEWAY_MODE = "shared"
STONEWAY_ADMIN_EMAIL = "admin@example.com"
STONEWAY_ADMIN_PASSWORD = "REPLACE-WITH-A-STRONG-UNIQUE-PASSWORD"
DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
# STONEWAY_SEED_DEMO = "1" # optional; seeds fictional sample records on first initialization
```

On local machines, omit DATABASE_URL to create `data/stoneway.sqlite3`. Real shared mode starts with a blank workspace by default. The bootstrap admin password is used only on initial database creation and is hashed. Set a strong unique password (at least 12 characters). After setup, use Company settings → Employee and client access to create accounts and assign clients to projects; disable accounts to revoke subsequent reads. Users can use the sidebar refresh button to view updates saved by another user. The application writes workspace state transactionally with revision checks. Passwords and database credentials must never be placed in GitHub. Export business records for backup in Company settings; that JSON omits password hashes.

## Contract template review

The editable terms are sample business clauses, not an Ontario-compliant legal agreement. Confirm your actual scope, material responsibilities, deposit/milestone schedule, warranty terms, permits, contractor address, required consumer notices and cancellation provisions before use. Some consumer agreements need prescribed information and mandatory cancellation disclosures based on where/how they were formed. The sample assumes the remaining balance is due at completion, subject to applicable law and other special conditions; edit if your company uses milestone billing. Consult a local lawyer before using the template with real clients. Ontario's official home renovation [consumer guidance](https://www.ontario.ca/page/your-rights-when-starting-home-renovations-or-repairs) and [business guidance](https://www.ontario.ca/page/guide-home-renovation-and-roofing-businesses) describe relevant requirements.

## Important production limitations

This is a functional development/pilot application, not a finished production SaaS. Its first version stores a single workspace in a database JSON record, with an overall 28 MB limit and up to 3 MB per file. For production, separate projects, documents, revisions and payments into relational tables and move photos/designs to secure object storage. A full security review, MFA/recovery, HTTPS, independent rate limiting, backups and restore testing, robust concurrency audit, and formal role policies are recommended before storing real customer data. Streamlit private app access and in-app sign-in are separate controls. Client portal invitation email, online payment processing and e-signatures are not implemented. The app records actual approvals and payments; it does not send, sign or collect them. Verify official company details, HST treatment/registration, and legal agreement terms before issuing documents. Only one linked contract per quote and one linked invoice per contract are supported in v1; progress invoicing and change orders are future enhancements. Historical revisions are preserved by application workflows; this is not an independently tamper-proof accounting audit.

## Code files

- `app.py`: Streamlit project management, schedules, client/employee previews, document editor, revisions and payments
- `stoneway_data.py`: calculations, immutable-revision workflow, role scoping, demo data, optional transactional database and accounts
- `documents.py`: HTML and ReportLab PDF templates
- `requirements.txt`: Python dependencies
- `.streamlit/config.toml`: green workspace theme
- `tests/test_stoneway.py`: calculation, access isolation, revision, conversion, payment, PDF and SQLite tests

Run the model and PDF tests:

```sh
python -m unittest discover -s tests -v
```
