# Stoneway Operations — V11.1 client contact login and access expiry

## Installation

This is an update for the existing **V11.0** application, not a full standalone app. Before updating, export/back up business records (including a database backup if using persistent storage). Replace these three files together in one GitHub commit:

- app.py
- stoneway_data.py
- managed_auth.py

Keep V11.0 documents.py, requirements.txt, .streamlit configuration and your existing database/secrets unchanged. If you have not installed V11.0 yet, first put all five V11.0 files in the root, then replace these three with the V11.1 versions in the same deployment. The app intentionally retains the V11.0 document renderer. Do not upload this ZIP itself.

## Client setup without Add user

When creating a project, enter the client's mobile contact number. The default choice, **Confirm phone & enable client access**, means saving confirms that the number belongs to the intended recipient. Leave the phone blank or disable the portal if you do not yet know or have verified the number. The client opens the same app URL, chooses employee/client phone login, and verifies the SMS code. The app creates/links the client account automatically after successful verification. A verified phone can access every eligible project explicitly confirmed for that number. Do not reuse a number across unrelated clients or employee/customer roles.

For existing projects, open **Projects → Edit project details → Client portal access**, choose **Confirm phone & enable client access**, confirm the number and save. Existing V11.0 authenticated clients are migrated without re-confirmation only where their linked phone exactly matches their prior project assignment and recorded project phone. Other historic contact numbers require confirmation; a business backup import also requires confirmation. This prevents inadvertently exposing records to an incorrect or recycled number. Changing the number with "Keep current access" removes authorization until the new number is expressly confirmed. Use "Disable client access" to revoke an individual project's portal immediately. Disabled client accounts cannot activate again on their own. Employee and administrator account registration remains in Users & Access.

## 15-day completion grace period

- The administrator marks a project **Completed** in Edit project details when the contracted work is actually complete. The app records the actual completion time automatically. Signing a contract or reaching the planned completion date does not start the timer.
- The client retains read-only access to the project, approved shared files and issued commercial documents for exactly 15 elapsed days after that recorded completion time.
- The expiry is visible in the client portal and the administrator's Users & Access project list, in Ontario local time. Editing an already-completed project does not restart the timer.
- Once the deadline passes, the project is automatically denied. If no other authorized projects remain, that client cannot sign in. Clients with other eligible projects retain access to those projects only. Login and subsequent app reruns re-evaluate permissions; the periodic session guard checks for changes or expiry about every 15 seconds. Files already downloaded cannot be recalled.
- Cancelled projects lose access immediately. Reopening a project restores access only for its confirmed contact, provided the account is not disabled; a new completion records a new timestamp. Previously completed projects without a reliable actual completion timestamp remain closed rather than starting a new, invented grace period.
- Admin access, internal company records, quotes, contracts, invoices, revisions, payment tracking and file approval rules remain intact. The 15-day grace period applies to clients, not employees or administrators.

## Deployment and testing

V11.1 still needs the working Supabase and SMS settings in V11.0's setup guide. Public signup should remain disabled. The provider identity is provisioned server-side only for an eligible confirmed project contact, and access requires verified phone OTP. Configure provider rate limits, spending limits and appropriate abuse protection before public use.

41 unit/regression tests passed and a simulated multi-user Streamlit test verified owner MFA, employee registration, auto client activation from the project contact, completed-project grace access, expiry, and revocation. Live Supabase, PostgreSQL and real SMS delivery have not been verified in this environment. Test separately using private fictional/test projects before granting real clients access.
