---
name: aipass-app-credit
description: Set up AI Pass App Funding or AI Credit Management when an app owner pays for their users' AI. Use for app funding keys, developer-funded requests, per-user allowances, or a Vercel backend that needs AIPASS_FUNDING_KEY. Users keep the app's existing sign-in.
---

# AI Pass app-funded credits

Keep the app's Google, Apple or other verified login. Its backend authenticates the user and uses a server-held app funding key to obtain execution-only OAuth credentials bound to that app, app-local user and allowance. AI Pass reserves and settles actual AI expenses in the owner's wallet and reports each user's usage. The user does not need a personal AI Pass wallet or a second login for this mode.

Start [owner approval](references/funding-setup.md) as soon as the existing AI Pass client and backend destination are known. Run the helper yourself and give the owner the approval link while it waits. It can write the approved key to Vercel or a local backend env file. Use the Google Cloud path only for apps that already use Secret Manager.

Read [the developer guide](references/developer-guide.md) for the token exchange, allowances, reporting and revocation.

## Implementation workflow

1. Inspect existing authentication, AI routes, subscriptions and hosting. Reuse the client ID from app configuration or `.aipass/config.json`. If there is no client yet, start the [normal AI Pass setup approval](https://aipass.one/skills/aipass-integration/SKILL.md) to create it with the app’s actual callbacks.
2. On the backend, verify the app session and derive a stable subject from it. Use the verified Firebase UID or equivalent app-local ID, never a subject or email accepted directly from the device. Email equality does not grant another person's wallet authority.
3. Reuse an existing working `AIPASS_FUNDING_KEY`. When a key is needed, use the funding approval for the existing client and the backend’s destination. The owner approves the app, destination and variable name. AI Pass enrolls the app if needed and issues one key. Keep it server-side.
4. Map a verified entitlement to a stable grant key and expiry. For the optional **Welcome campaign**, claim `POST /v1/sponsored/apps/{clientId}/users/{subject}/welcome/claim` from the backend after user verification. Any app identity provider works. Use the returned `welcome` grant. Prepare it with `createOnly:true` so repeated logins/status requests do not reset spending or undo a developer's pause. Read current aggregate user limits; write them only as an intentional policy change. Keep plan prices, grants and per-user limits configurable.
5. Implement a protected token-exchange endpoint in the app backend. Authenticate the caller, check entitlement and any app integrity requirements, derive the subject and grant server-side, call AI Pass's issuance endpoint and return only the ordinary execution token response to that user with `Cache-Control: no-store`. Do not create an arbitrary-subject token broker.
6. Use the issued bearer for nonstreaming chat or transcription. Choose a compatible catalog model in the inference request. Bind local token storage to the host account and funding mode; clear it on logout/account switch. Follow existing client TTLs and refresh rotation, serializing refresh per token family and persisting both returned tokens atomically. Refresh does not renew an allowance or switch its grant.
7. Read usage and remaining permission through the backend, and render them in the app's own terms. AI Pass owns the AI expense ledger; the app still owns purchase verification and entitlements. Do not debit a second AI-cost ledger for the same accepted request. The developer can also manage users and export statements in `/panel/ai-credit`.
8. Revoke grant-bound authorization families on refund or entitlement removal. Check entitlements on future issuance too. For a new subscription period, prepare its grant and obtain credentials bound to that period using the existing host login. Never make token refresh refill credits.

## Billing boundaries

- A public client ID authorizes no spending. The scoped app funding key and AI Pass's stored app/user/grant binding determine the payer. Caller-supplied payer or user headers do not change it.
- Fund the owner wallet and prepare a grant for each user. Admission uses estimated holds and checks the grant and per-user limits. Actual accepted provider cost can exceed the estimate and remains billable.
- Use one stable request ID per logical operation. Do not retry a possibly accepted request with a new ID, alternate provider or personal-wallet payer. On ambiguous results, show pending/recovery behavior instead of claiming success or sending duplicate work.
- Connecting a personal wallet requires a separate explicit AI Pass OAuth consent and app permission. Google/Apple login alone never authorizes it. Do not silently fall back to that wallet.
- Startup promotion approval records shared/per-user, one-time/monthly terms, but actual platform-funded issuance/renewal is not implemented. Do not manufacture platform credits or hand a platform owner key to an applicant.
- `APP_FUNDING_DISABLED` means the target AI Pass deployment has app-funded execution paused. Report the activation dependency. A new key or allowance cannot activate platform spending. Verify without a paid request until the owner authorizes a funded test.

## Verify and report

Use synthetic identities and mocked provider responses first. Verify that one user cannot choose another subject, that owner keys stay server-side, repeated grant preparation preserves limits/pauses, concurrent refresh is serialized, and a denied/ambiguous request does not trigger another payer or duplicate call. Check refund revocation and per-period renewal behavior against the app's verified entitlement state.

Report the chosen client and subject mapping, payer, grant lifecycle, secret names (never values), tests run and pending activation or paid verification. A build or mocked test is not a verified funded production integration.
