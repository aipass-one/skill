# Set up app funding with owner approval

Run the bundled helper from the app workspace. Read the OAuth client ID from its existing configuration. Use the [hosted helper](https://aipass.one/skills/aipass-app-credit/scripts/setup_funding_key.py) when the skill was loaded from the website.

For an existing Vercel backend, use the project and team it already deploys to. The helper checks the project with the authorized CLI before it requests approval.

```bash
python3 /path/to/setup_funding_key.py --client-id CLIENT_ID \
  --vercel-project PROJECT --vercel-scope TEAM --environment production
```

The default variable is `AIPASS_FUNDING_KEY`. Use `--secret` if the backend reads another server-only variable. Use `--replace` for an explicitly requested replacement. When the backend uses a gitignored local environment file, pass `--env-file .env.local` instead of the Vercel options. For an existing Google Secret Manager integration, pass `--project PROJECT_ID`, optionally with `--firebase-cli` or `--account EMAIL`.

Keep the helper running and give the owner its printed AI Pass URL immediately. The owner reviews the app and destination and approves once. The helper issues one key, writes it directly to the selected destination, and reports the public key ID. The owner does not handle the key. If the approval expires before issuance, request a new approval when the owner is ready. If storage is uncertain after issuance, check the destination and key list before retrying.

For a live integration, deploy the backend with the new variable, verify its configuration, and then revoke any old key in **App funding**. A key writes no balance or allowance. Prepare a grant for each eligible app account from its verified entitlement. App-funded execution requires platform activation as well as an enabled app policy and sufficient funds.
