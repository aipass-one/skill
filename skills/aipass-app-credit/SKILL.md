---
name: aipass-app-credit
description: Set up AI Pass App Funding or AI Credit Management for apps that pay for their users. Use for app-funded Fal image generation, image edits, video, speech, chat, embeddings, decisions, or a Vercel backend with AIPASS_FUNDING_KEY. Start owner approval and use the app's existing sign-in.
---

# AI Pass App Funding

Use the server-held `AIPASS_FUNDING_KEY` for the public AI Pass model catalog, including Fal kitchen renders. The app owner pays. Customers sign in to the app with its existing authentication.

1. Find the app's AI Pass client ID, hosting destination, and AI request handler. Reuse an existing funding key. If the key is missing, run the [setup helper](references/funding-setup.md) and give the owner its approval link. The helper delivers the key to the existing Vercel project or a gitignored backend env file. Choose Google Secret Manager only when the app already uses it.
2. Check `GET /v1/sponsored/apps/{clientId}/status` with that key as a bearer. HTTP 200 confirms the app and key match. Look for `modelApiEnabled: true` before connecting the model route. If the field is absent, that deployment predates direct funding-key inference. Report the deployment gap and keep the same key.
3. Verify the app session in the backend. Derive `X-AIPass-Subject` from the signed-in account on every submission, status, result and cancel request. The approved starter campaign creates one welcome allowance per user. For a paid plan set `X-AIPass-Grant` from the verified entitlement. Send just the funding key for a server job. Its expense appears as **App usage** and draws from the owner’s available wallet. If you already have the user’s app-funded OAuth access token, send it in `X-AIPass-Execution-Token` in place of subject and grant headers on every job operation. AI Pass attributes that expense to the linked app account and checks its allowance. Keep user attribution on retries.
4. Send requests to `https://aipass.one/v1`. Use `Authorization: Bearer <funding key>` for model discovery and the normal inference endpoints. Select the catalog model and its advertised method. Fal accepts the same key with the official SDK's `Key` scheme on `/v1/fal/proxy` and the mirrored `/v1/fal/{endpoint}` route. Keep the key in the backend.
5. For a Fal queue submit, persist the request ID and reuse the same grant to poll, retrieve or cancel. Use one stable `Idempotency-Key` per logical operation. A 402 means the wallet or allowance cannot cover the request. Preserve the chosen payer and surface the funding error. A 401 on a model route after an authenticated status check calls for checking the route, scheme, deployed capability and runtime secret binding.
6. Verify the exact app operation. A read-only status check proves authentication. A provider simulation proves wiring. Report a live render only after retrieving the actual result.

For an app that calls AI directly from the device, the [developer guide](references/developer-guide.md) also covers issuing and refreshing narrowly scoped execution tokens for chat and transcription. Route other models through the app backend using the existing funding key. The guide covers grants, limits, usage and revocation.
