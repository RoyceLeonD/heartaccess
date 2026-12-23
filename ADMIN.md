# HeartAccess reviewer accounts

The public map remains static. Cloudflare Pages runs the advanced-mode
_worker.js only on /admin and /admin/* via _routes.json. Use the canonical
https://heartaccess.org/admin URL. Preview and alternate hosts reject admin
requests. A static file server cannot sign users in.

## Set up production

1. Bind a private Workers KV namespace as REVIEW_INBOX in Pages production.
   The Pages worker has no route to read feedback. Review entries in the
   Cloudflare dashboard using your own administrative account.
2. Generate an independent random session secret with
   crypto.randomBytes(32).toString('base64url') in Node and store it as
   ADMIN_SESSION_KEY in the Pages secret store.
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

Reviewers submit general or element-specific comments. The private entry
contains the note, control ID, username, time, and a receipt UUID. Only the
receipt is returned. No browser or server connection to any tracker is needed.
Comments remain in the namespace until the owner removes them.

## Embedded reviews

Bind a dedicated D1 database as REVIEW_THREADS and apply scripts/threads.sql.
The toolbar loads only on the authenticated atlas. Use M to toggle Mark Up
and C to open Comment. The two controls operate independently. Pick up to
eight objects. Select again or use a chip to remove a target. Numbered boxes
stay attached while the draft is open or minimized. Escape closes the popup
or exits markup. Send with Command+Enter on Mac or Ctrl+Enter on Windows and
Linux. All new toolbar comments are shared with authenticated reviewers.
Earlier private feedback stays in KV. Feedback shows the latest 30 active
threads. Select a target to locate it or Reply to continue the discussion.
Use the question mark on the toolbar to replay the first-use guide.

The review adapter maps state codes, state-specific five-digit ZIP areas,
clinic IDs and corresponding table rows to stable keys after each redraw.
Examples include state-CO, zip-CO-80202 and clinic-CO-7397. The map position,
search text, location and page contents are never included automatically.
