# Set up app funding with owner approval

Run the bundled helper from the app workspace. Find the existing OAuth client in the app’s configuration. Read the actual Vercel project and team from its deployment link, or use `vercel project inspect` for a linked project. Use those values to run the helper yourself. Use the [hosted helper](https://aipass.one/skills/aipass-app-credit/scripts/setup_funding_key.py) when the skill was loaded from the website.

For an existing Vercel backend, use the project and team it already deploys to. The helper checks the project with the authorized CLI before it requests approval.

```bash
python3 /path/to/setup_funding_key.py --client-id CLIENT_ID \
  --vercel-project PROJECT --vercel-scope TEAM --environment production
```

The default variable is `AIPASS_FUNDING_KEY`. Use `--secret` if the backend reads another server-only variable. Use `--replace` for an explicitly requested replacement. When the backend uses a gitignored local environment file, pass `--env-file .env.local` instead of the Vercel options. For an existing Google Secret Manager integration, pass `--project PROJECT_ID`, optionally with `--firebase-cli` or `--account EMAIL`.

Keep the helper running and give the owner its printed AI Pass URL immediately. The owner reviews the app, destination and $0.10 one-time starter allowance per verified app user, then approves once. An existing welcome campaign keeps its amount. The helper issues one key, writes it directly to the selected destination, and reports the public key ID. The owner does not handle the key. If the approval expires before issuance, request a new approval when the owner is ready. If storage is uncertain after issuance, check the destination and key list before retrying.

For a live integration, deploy the backend with the new variable and verify the scoped key with the [status endpoint](developer-guide.md#2-configure-the-backend-boundary). If the app already uses a configurable grant key, set it to `welcome` for this path. Otherwise omit `grantKey` from the token request. AI Pass creates the default allowance when a verified user first needs a token. The app owner’s wallet pays for recorded usage. Keep any existing key active until the new deployment passes verification.
