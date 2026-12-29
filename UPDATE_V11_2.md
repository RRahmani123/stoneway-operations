# Stoneway V11.2 — official logo update

Requires the preceding V11.1 application update. Upload these four items together to the existing GitHub repository root (not to a new folder):

- app.py
- documents.py
- managed_auth.py
- stoneway_logo.jpg (new original image asset)

Keep V11.1 stoneway_data.py, V11.0 requirements.txt and existing Streamlit configuration/database unchanged. If you have not yet installed V11.1, update to V11.1 first. Back up records before redeploying.

The original JPEG is copied without modification and shown on the application sidebar, login and administrator verification screens, the first page of commercial document previews, and the first page of quotation, agreement and invoice PDFs. Existing page layouts, continuation pages, records, calculations, project access and document workflows are retained. The image must be uploaded with the three code files.

41 regression tests passed, along with a simulated secure multi-user test and an image-embedding/aspect-ratio validation for quote, invoice and contract PDFs. No live Streamlit deployment or live SMS testing has been performed.
