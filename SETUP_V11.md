# Stoneway Operations V11 — secure user access

V11 retains the existing projects, schedules, file approvals, notifications, quote/contract/invoice workflow, document revisions, task pricing and deposits. It adds managed, individually authenticated accounts and project-scoped permissions.

## 1. Protect your existing records before updating

- If the app currently uses demo mode, open **Company settings → Export records (JSON)** and save the backup privately before uploading new code. A Streamlit redeploy can clear demo-session data.
- If you already use a persistent PostgreSQL database, back up that database before migrating. Keep the same DATABASE_URL to retain its existing business records; do not reset it. The secure owner must sign in and finish MFA before the legacy workspace switches to managed authentication.
- If you start with a new empty secure database, use **Company settings → Import existing business records (one-time, owner only)** after the owner's first login to import a previous JSON records export. Existing passwords and account assignments are not imported from a demo backup; create real accounts and assign projects separately.
- Never upload company data, client photos, backup files, passwords, provider keys or .streamlit/secrets.toml to GitHub.

## 2. Set up Supabase (one-time)

1. Open https://supabase.com/dashboard and create a project, or use your existing Supabase project.
2. In Authentication settings, enable email/password and phone login. Disable public self-registration. Use verified email identities. Enable authenticator (TOTP) MFA where the settings require it.
3. Configure a supported SMS provider in the Phone authentication settings, such as Twilio. Follow Supabase's [phone verification guide](https://supabase.com/docs/guides/auth/phone-login?showSmsProvider=Twilio). Set safe sending/rate limits and spending controls; check phone-country support, provider fees and any trial restrictions. This is a real external SMS service, not a simulated code. The app currently does not submit CAPTCHA tokens; arrange compatible anti-abuse protection before public use.
4. In the Supabase Authentication → Users area, create the company's owner account with a verified email and strong unique password. Verify the email belongs to the intended owner before marking it confirmed. Copy the owner user's UUID and email. Keep the password private.
5. From Supabase Connect, obtain a PostgreSQL connection string. Use a connection with TLS and privileges to initialize/own the workspace table. For Streamlit hosting, the session pooler is an option if direct IPv6 connectivity is unavailable. Keep the existing persistent database connection string if migrating an existing workspace. The app enables row-level security and removes public/API-role grants on its workspace table. Do not expose the database directly; disable unnecessary Data API access, and verify that anon and authenticated roles cannot read or write the table. The database connection and secret key are server-only.
6. Copy the Supabase project HTTPS URL, publishable key and secret key (legacy anon and service_role keys are also supported in their respective slots). Treat the secret key and PostgreSQL credentials as confidential.

## 3. Update GitHub

Extract this ZIP and replace/upload these **five files together in one commit** at the root of the existing Stoneway repository:

- app.py
- stoneway_data.py
- documents.py
- managed_auth.py (new)
- requirements.txt

Keep other repository files, including .streamlit configuration, unchanged. This guide is for setup; uploading it is optional. Open the existing Streamlit deployment after it has rebuilt. If you see an incompatible version error, check that all five files came from this release.

## 4. Set the Streamlit app secrets

Open your deployed app → **Manage app → Settings → Secrets** (see the [Streamlit secrets guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)).

Use this template, replacing every placeholder privately with your actual values:

```toml
STONEWAY_MODE = "secure"
DATABASE_URL = "postgresql://YOUR_DATABASE_CONNECTION/postgres?sslmode=require"
SUPABASE_URL = "https://YOUR_PROJECT_REF.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "YOUR_PUBLISHABLE_KEY"
SUPABASE_SECRET_KEY = "YOUR_SERVER_ONLY_SECRET_KEY"
STONEWAY_OWNER_UID = "YOUR_OWNER_AUTH_USER_UUID"
STONEWAY_OWNER_EMAIL = "owner@yourcompany.ca"
```

Use the real provider connection URI, not the illustrative one. URL-encode any password characters as required. If your URI already contains a query string, append parameters with & rather than a second ?. The example uses sslmode=require for encrypted connectivity; prefer sslmode=verify-full with properly configured trusted CA for production-grade server certificate verification. Secure mode requires PostgreSQL and valid provider configuration; it will not fall back to demo mode on failure.

Keep the hosted app private initially. Remove old login secrets after a verified successful migration (retain a secure backup as appropriate); managed workspaces refuse legacy-password sign-in. If the app is intended for phone-only clients, the hosted URL eventually needs to be reachable without a separate Streamlit account; that hosting access is distinct from Stoneway's own authentication. Only change the hosting sharing settings once you have verified real authentication and authorization using separate test accounts and reviewed deployment security. Keep the source repository private if desired.

## 5. First owner login and user management

1. Open the app. Choose administrator login and use your confirmed email and password.
2. Scan the enrollment QR in an authenticator app and enter its current code. The owner must complete the authenticator step to establish the workspace owner role. Each additional administrator must also use MFA. See the [Supabase TOTP guide](https://supabase.com/docs/guides/auth/auth-mfa/totp).
3. Go to **Users & Access → Add or link a user**.

### Employee and client

- Choose **Create phone OTP account** and Employee or Client.
- Enter the person's name, verified mobile number (e.g., +1 613 555 0100, example only), and assigned active project(s).
- Confirm that the person is authorized and the contact details are correct, then add the account.
- Share the app URL privately. The employee/client selects phone login, enters their registered number, requests an SMS code, then enters the one-time verification code. There is no reusable project access PIN and no self-registration.
- Employees can see assigned active projects, schedules and the appropriate project files, submit photos/documents for approval, and update work progress/task status. Clients see their own assigned active projects and client-visible approved files and issued documents, not internal records or other projects. The admin makes the final decision to close a project. Project access ends when its status is closed.
- To link a legacy account, select it while registering or linking the matching identity. If the phone identity was created but workspace registration failed, use **Link existing Supabase identity** with its UUID to finish setup, rather than attempting to create a duplicate.

### Additional administrators

- The owner (not a regular administrator) can add, edit or revoke other administrator accounts.
- Create and verify the new administrator's email identity in the Supabase Authentication dashboard. Share any initial password privately using a safe channel. In the Stoneway app, choose **Link existing Supabase identity**, choose Administrator, and enter the name, verified email and matching Auth UUID. They sign in with their password and enroll their own authenticator. They can change their password in **Users & Access**.
- Automatic email invitations, password reset, and account-recovery screens are not included in V11. Handle recovery or verified identity changes through the provider dashboard with appropriate identity verification; do not bypass MFA.

### Assignment and account changes

Use **Users & Access → Edit assignments or revoke access**. Admins manage employee and client assignments; only the owner manages other administrators. Removing a project assignment or disabling an account blocks subsequent server access, and the dashboard refresh guard checks changes periodically. Files already downloaded cannot be recalled. Review the **Access and work activity** section.

## 6. Verify before using real company records

Use fictional test accounts in separate browser sessions:

- Owner: confirmed email/password, TOTP enrollment, login and sign out.
- Additional administrator: email/password/MFA, no ability to manage other administrators.
- Employee: request real SMS OTP, see only assigned project; upload a file and update progress.
- Client: request real SMS OTP, see only own assigned project; confirm unapproved uploads are not visible until an admin approves them.
- Admin: verify upload notifications, approval, editing/revocation, and project closure.
- Employee/client: try an unregistered number, incorrect/expired code, disabled account, unassigned project and a closed project; confirm each is denied.
- Confirm actual database persistence across a redeploy and that original documents, revisions and payments remain intact.

## Release verification and limitations

38 model/document regression tests passed, plus a simulated provider multi-user Streamlit test. Live Supabase SMS, Twilio delivery, PostgreSQL migrations, production hosting and email/password recovery have not been independently verified. Start with test data and a proper security review before granting real clients access. The existing architecture stores a single workspace payload with a 28 MB cap and 3 MB/file limit; plan a migration to a normalized database and private object storage as your company grows. The app's activity log is bounded, not a comprehensive immutable security audit; use provider logs and monitoring as well. Local login throttling is session-based; configure provider rate limits and additional compatible abuse controls before a wider deployment.
