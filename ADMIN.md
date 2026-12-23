# HeartAccess reviewer accounts

The public map remains static. Cloudflare Pages runs the advanced-mode
_worker.js only on /admin and /admin/* via _routes.json. Use the canonical
https://heartaccess.org/admin URL. Preview and alternate hosts reject admin
requests. A static file server cannot sign users in.

## Set up production

1. Deploy the matching dxStudio FastAPI intake. Expose only its HTTPS POST
   /api/intake/heartaccess to this integration. Set DX_FEEDBACK_URL to that
   URL and DX_STUDIO_URL to the SSO-protected dxStudio UI root in Pages.
2. Generate two independent secrets with crypto.randomBytes(32).toString('base64url')
   in Node. Set one as ADMIN_SESSION_KEY. Put the second in DX_FEEDBACK_TOKEN
   and the private operator's DX_HEARTACCESS_TOKEN. Use secret storage, never
   static assets, workflow output or repository files.
3. Run node scripts/issue-admin.mjs alice in a private terminal. Send only the
   resulting username and password to that person privately. Add the generated
   JSON entry to the ADMIN_USERS secret, preserving the other users. Maintain
   the complete JSON in a password manager since Pages hides secret values.
   Use only generated passwords. The verifier assumes a random 256-bit value.
4. Rate limit POST /admin/login and /admin/feedback on the zone. Run
   node --test tests/admin.test.mjs and the existing build and publication
   checks. Deploy through the existing owner-only Pages workflow. Confirm
   public map access, unauthorized denial, successful login and sign-out.

Rotate a password by replacing that entry with a fresh generated record.
Remove a person by deleting their entry. Redeploy after binding changes.
The worker checks the current verifier on every request. Sign-out clears the
browser cookie. A copied session remains usable until expiry (one hour),
account rotation/removal, or rotation of the session key.

## Reviewer scope

Select a control with an ID and enter a note. The worker sends the control
identifier, note, reviewer username and fixed site context. Never include
patient details. The page does not send search values, screenshots, cookies
or location history. The returned feedback link requires separate dxStudio
access. A reviewer cannot publish atlas changes, access the private operator
or create board tickets using HeartAccess credentials alone. After an
uncertain submission, check with the operator before resending.
