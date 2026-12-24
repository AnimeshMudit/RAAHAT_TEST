# API guide for the frontend (Phase 1)

For Person B. The backend enforces every rule below, so the frontend only has to show the right screen.

## Signing in
1. `GET /api/config` gives `supabase_url`, `supabase_anon_key` and `consent_version`. Don't hard-code them.
2. Sign up and sign in with `@supabase/supabase-js` (`npm i @supabase/supabase-js` in `frontend/`).
   Pass the person's name at sign-up: `options: { data: { full_name } }`.
3. Send the token on every other request: `Authorization: Bearer <session.access_token>`.
   Read it from `supabase.auth.getSession()` each time, because it is refreshed about hourly.
4. Call `GET /api/me` straight after sign-in. It creates the profile the first time.

For `npm run dev`, add this to `vite.config.ts` so `/api` reaches the backend:
`server: { proxy: { '/api': 'http://127.0.0.1:8000' } }`

## Which screen to show, from `/api/me`
| Result | Screen |
|---|---|
| 401 | Sign in |
| `role: "doctor"` | Doctor home |
| `role: "patient"`, `patient: null` | Enter invite code |
| `patient.has_consent: false` | Consent |
| `patient.has_consent: true` | Chat |

```json
{ "id": "…", "role": "patient", "full_name": "Aarav",
  "patient": { "id": "…", "display_name": "Aarav", "doctor_name": "Dr. Meera", "has_consent": true } }
```

## Patient
| Request | Send | Get |
|---|---|---|
| `POST /api/invites/accept` | `{ "code": "AB12-CD34-EF56" }` (case and dashes don't matter) | `{ "patient_id" }` |
| `POST /api/consent` | `{ "version": <consent_version>, "emergency_contact": { "name", "phone" } }` (contact optional) | `{ "status": "saved" }` |
| `POST /api/chat` | `{ "message" }` (1-2000 characters) | `{ "response", "is_crisis" }` |
| `GET /api/history` | | `{ "messages": [{ "id", "role", "content", "is_crisis", "created_at" }] }` |
| `DELETE /api/history` | | `{ "status": "cleared" }` (also removes it from the doctor's view) |

**The consent screen must say** that this is an AI, nobody monitors it live, and the doctor can read the
full chat. If that wording changes, tell Person A to change `CONSENT_VERSION` so everyone is asked again.
Don't promise crisis alerts yet: they arrive in Phase 3.

## Doctor
| Request | Send | Get |
|---|---|---|
| `GET /api/doctor/patients` | | `{ "patients": [{ "id", "display_name", "status", "invite_expires_at", "created_at" }] }` |
| `POST /api/doctor/patients` | `{ "display_name" }` | `{ "patient_id", "invite_code", "expires_at" }` |
| `GET /api/doctor/patients/{id}` | | One patient, plus `emergency_contact` or `null` |
| `DELETE /api/doctor/patients/{id}` | | Cancels an invite that hasn't been used |
| `GET /api/doctor/patients/{id}/messages?limit=50&before=<message id>` | | `{ "messages" }`, oldest first. `before` loads older ones |

- `status` is `invited`, `awaiting_consent` or `active`.
- **`invite_code` is shown only once** and lasts 7 days. Give it a copy button.

## Errors
Errors look like `{ "detail": "<code>" }`. Invalid input returns 422 with a list instead.

| Status | Codes |
|---|---|
| 400 | `invalid_invite` (wrong, used or expired) |
| 401 | `not_signed_in` |
| 403 | `not_linked`, `consent_required`, `not_a_doctor`, `not_a_patient`, `email_not_confirmed` |
| 404 | `patient_not_found` |
| 409 | `already_linked`, `not_linked`, `consent_text_outdated`, `invite_already_used` |
| 503 | `service_unavailable` |

## Safety rules to keep
- If `/api/chat` fails for any reason, show the helplines, as `App.tsx` does now.
- `/api/chat` returns the crisis card even when the login has expired. Always show it.
- Keep "Get help now" visible on every patient screen, including sign-in and consent.

## Who changes what
- **Person B:** `frontend/`, and `static/` (only by running `npm run build`)
- **Person A:** `app/`, `supabase/`, `scripts/`, `tests/`
- Need a new field or route? Agree it here first.
- The current chat page stops working once this backend is merged, until the sign-in page exists. Merge
  the two close together.
