# RAAHAT Phase 1 frontend

The `phase-1-frontend` branch depends on the Phase 1 API. Coordinate both merges before deploying. The Phase 0 server cannot provide sign-in configuration.

## Changes

- **Sign-up and sign-in** use Supabase with settings from `GET /api/config`. Sign-up sends `full_name` and supports email confirmation. Protected requests read the current session each time. The app checks `/api/me` after login, session restoration, invite acceptance and consent.
- **Patient onboarding** accepts a doctor's invite code and requires explicit consent. An emergency contact is optional. Both name and phone are required if either is entered. “Not now” signs the patient out without saving consent. An outdated version requires a reload and a new agreement.
- **Patient chat** loads account history, sends messages up to 2,000 characters and confirms before clearing history for both patient and doctor. A crisis response or failed send pins tap-to-call helplines. The app keeps help available when a session expires, checks history for crisis messages and includes the bundled helplines if the API is unavailable.
- **Doctor home** lists patients with written statuses. Doctors can create a seven-day invite, copy the code from the one-time display and confirm cancellation of an unused invite. A concurrent acceptance refreshes the list.
- **Patient details** show status, dates and the emergency contact when available. The read-only chat loads up to 50 messages at a time. “Load older messages” prepends earlier messages in chronological order.
- **Layout and build** include a mobile layout, original SVG artwork, a Vite development proxy for `/api` and Playwright tests. Only `npm run build` generates the files in `static/`. No server routes, database files or environment variables changed.

## Consent wording for Person A

1. RAAHAT is an AI companion, not your psychologist.
2. No one monitors this chat live.
3. Your doctor, **[doctor name]**, can read your full chat.

The doctor name comes from `/api/me`. If an existing consent version covers different wording, Person A should bump `CONSENT_VERSION` before release so patients are asked again. Future changes to this text also need a version bump. Phase 1 makes no promise of live alerts or emergency contact notifications.

## Run and verify

Use the README's Node version. From `frontend/`, run `npm ci`, then `npm run dev`. Open the Vite URL ending in `/static/`. The proxy expects the Phase 1 server on `http://127.0.0.1:8000`. The frontend needs no private keys or separate environment file.

For a production build and browser checks, run these commands from `frontend/`.

```sh
npm run build
npx playwright install chromium
npm test
```

With Chrome already installed, skip the browser installation and set `$env:PLAYWRIGHT_CHANNEL = 'chrome'` in PowerShell before `npm test`. The suite serves the latest build locally and mocks Supabase and the Phase 1 API. It uses fictional data and checks 375 px layouts.

## Integration handoff

The production build and TypeScript checks passed. All seven Playwright scenarios passed in Chrome, including network failures, an expired session with a crisis response, and an invite used during cancellation. The bundled helplines matched the backend list.

The local checkout contains the Phase 0 backend. The browser checks cover the supplied Phase 1 contract. Before merging, use test accounts with the Phase 1 server to verify email confirmation and role assignment, exchange an invite, accept consent, and compare both views of the same conversation. Check that clearing the patient's chat removes it from the doctor's next view. Verify the backend's expired-session crisis response with a test account.
