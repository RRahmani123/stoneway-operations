# Stoneway Operations — V11.3 contract terms update

## Installation (from V11.2)
1. Back up your workspace records in **Company settings → Workspace backup**. Back up any production database and configuration using your established process.
2. Extract the update ZIP. In your existing GitHub repository, replace **app.py**, **stoneway_data.py**, and **documents.py** together in one commit (same folder as the originals).
3. Leave managed_auth.py, stoneway_logo.jpg, requirements.txt, secrets, storage and other existing files unchanged. This update expects the V11.2 logo and V11.2 authentication module already present.
4. Wait for Streamlit to redeploy. Confirm the sidebar displays the V11.3 version. Open Contracts → New contract from accepted quote.

## What changed
- The standard contract now contains 19 editable clauses, a payment schedule, planned start/target completion, project type, and signature names and spaces for both parties.
- The previous *unmodified* default template migrates automatically. If your company customized its template, it is preserved. To adopt the revised terms: **Company settings → Standard contract terms → Edit reusable terms and conditions → Load revised Stoneway default terms for review → Save contract terms template**.
- New contracts copy the selected template; prior revisions and their terms are preserved. For an existing agreement, create a new revision, then **Terms and conditions — editable clauses → Load current company terms** if you wish to apply the current template. Obtain both parties' agreement and signatures for any change; do not overwrite a signed historical agreement. Historical PDF typography may change, but the saved terms and figures do not.
- The quote's accepted scope and price are retained; the contract has its own number and linked project ID / source quote revision.
- A new agreement defaults to Residential, Net 7. Selecting Commercial defaults to Net 28. The days field is editable; Net 30 or other longer terms are permitted only when lawful. The default invoice due date on contract conversion uses the recorded number of days from the draft date; confirm the actual invoice receipt date and adjust before issue. Older agreements without a recorded payment period retain the earlier Net 30 software default.
- The terms preserve statutory holdbacks and interest limitations; the application does not calculate or automatically withhold statutory holdbacks, assess interest, or handle statutory notices. Progress payment milestones are editable contract text, not an automatic progress-billing ledger.
- The previous conflicting terms are consolidated: standard quote validity seven days (unless otherwise stated); residential invoice Net 7; commercial Net 28 where Ontario prompt-payment requirements apply; simple interest of 2% per month (24% annually) when lawful; written change orders rather than unilateral increases; no blanket deposit forfeiture or automatic $1,000 penalties. These business defaults are editable and should be confirmed.
- The existing voluntary residential cancellation policy is retained as 15 calendar days from receipt of the signed agreement, without limiting statutory rights, with appropriate refund wording. This is separate from the app's existing 15-day post-completion client portal expiry. Provide the client a retainable signed copy and other required documents before access expires.
- Interlock workmanship: three years for installation-related breakage, one year for installation-related sinking, tilting or movement. Confirm those durations are actually offered; enter project-specific renovation warranty coverage in special conditions. No automatic warranty waiver, no once-only warranty claim restriction and no blanket marketing consent.
- The contract PDF can span multiple pages; each page identifies the project, agreement, revision and page. Terms follow the commercial schedule and signature fields follow the clauses.

## Before using with real clients
This is a draft commercial template for review by an Ontario construction/consumer-contract lawyer, not a certification of legal compliance. The company must confirm its legal name and business address, the client's details, agreement date and place, relevant contracting personnel, precise scope/specifications, exclusions, taxes, payment milestones, subcontractors, permits and warranties. Enter project-specific details under Special conditions; attach any required prescribed cancellation notice separately (not supplied by this update), and keep signed copies and supporting notices outside the portal. Verify the applicable Construction Act holdback and payment rules. For commercial, residential, condominium, multi-contractor or other special situations, adapt as applicable. The 15-day voluntary residential cancellation window, quote validity, interest rate and warranty durations are business choices drawn from the supplied draft, not statements of universal legal requirements.

Official references:
- Ontario, Guide for home renovation and roofing businesses: https://www.ontario.ca/page/guide-home-renovation-and-roofing-businesses
- Ontario, Consumer Protection Act, 2002: https://www.ontario.ca/laws/statute/02c30
- Ontario, General Regulation O. Reg. 17/05: https://www.ontario.ca/laws/regulation/050017
- Ontario, Construction Act: https://www.ontario.ca/laws/statute/90c30
- Canada, Interest Act: https://laws-lois.justice.gc.ca/eng/acts/I-15/

The accompanying sample PDF is fictional and for layout demonstration only; do not sign or issue it.
