#!/usr/bin/env python3
"""Ask for one AI Pass approval and deliver the key to the existing backend environment."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import stat
import sys
import time
import urllib.error
import urllib.request

ORIGIN = "https://aipass.one"
SECRET_MANAGER = "https://secretmanager.googleapis.com/v1"
SCOPE = "app-funding:provision"
DEVICE = "/api/v1/agent-auth/device"
TOKEN = "/api/v1/agent-auth/token"
ISSUE = "/api/v1/agent-control/app-funding/key"
CONFIRM = "/api/v1/agent-control/app-funding/confirm-delivery"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ApiError(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


def request_json(url, body, bearer=None, *, method="POST"):
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "User-Agent": "AI-Pass-Funding-Setup/1.0"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, headers=headers, method=method)
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=20) as response:
            return None if response.status == 204 else json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            code = json.load(exc).get("error")
        except (ValueError, AttributeError):
            code = None
        raise ApiError(exc.code, code) from None


def post(path, body=None, bearer=None):
    response = request_json(ORIGIN + path, body or {}, bearer)
    return response["data"] if response is not None else None

def wait_for_approval(device):
    deadline = time.monotonic() + min(device["expiresIn"], 600)
    interval = max(5, device["interval"])
    while time.monotonic() + interval < deadline:
        time.sleep(interval)
        try:
            grant = post(TOKEN, {"deviceCode": device["deviceCode"]})
        except ApiError as exc:
            if exc.code == "authorization_pending":
                continue
            if exc.code == "slow_down" or exc.status == 429:
                interval += 5
                continue
            if exc.code in ("access_denied", "expired_token"):
                raise RuntimeError("Approval was declined or expired.") from None
            raise
        if grant["scopes"] != [SCOPE]:
            raise RuntimeError("AI Pass returned an unexpected approval scope.")
        return grant["accessToken"]
    raise RuntimeError("The AI Pass approval window expired.")


def google_access_token(gcloud, account):
    command = [gcloud, "auth", "print-access-token", "--quiet", "--no-log-http"]
    if account:
        command.extend(["--account", account])
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=25, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError("Google Cloud login could not be verified.") from None
    token = result.stdout.strip()
    if result.returncode != 0 or not re.fullmatch(r"[A-Za-z0-9._~-]+", token):
        raise RuntimeError("Google Cloud login is required for the approved Secret Manager project.")
    return token


def save_to_secret_manager(target, funding_key, google_token):
    project_url = f"{SECRET_MANAGER}/projects/{target['projectId']}/secrets"
    name = target["secretName"]
    version_url = f"{project_url}/{name}:addVersion"
    payload = {"payload": {"data": base64.b64encode(funding_key.encode()).decode()}}
    try:
        request_json(version_url, payload, google_token)
    except ApiError as exc:
        if exc.status != 404:
            raise
    else:
        return

    try:
        request_json(f"{project_url}?secretId={name}", {"replication": {"automatic": {}}}, google_token)
    except ApiError as exc:
        if exc.status != 409:  # A concurrent explicitly approved setup created the same secret.
            raise
    request_json(version_url, payload, google_token)

def save_with_firebase_cli(firebase, target, funding_key):
    command = [firebase, "functions:secrets:set", target["secretName"],
               "--project", target["projectId"], "--data-file", "-", "--non-interactive", "--json"]
    try:
        result = subprocess.run(command, input=funding_key, capture_output=True, text=True,
                                timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError("Firebase CLI did not confirm the secret write.") from None
    if result.returncode != 0:
        raise RuntimeError("Firebase CLI did not confirm the secret write.")


def vercel_project(cli, scope, project):
    try:
        result = subprocess.run([cli, "--scope", scope, "project", "inspect", project,
                                 "--json", "--non-interactive"], capture_output=True, text=True,
                                timeout=25, check=True)
        resolved = json.loads(result.stdout)
        project_id = resolved["id"]
        name = resolved["name"]
        if not re.fullmatch(r"prj_[A-Za-z0-9]+", project_id) or project not in (name, project_id):
            raise ValueError("different project")
        return project_id, name
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        raise RuntimeError("The signed-in Vercel CLI could not verify the selected project and team.") from None


def save_to_vercel(cli, scope, project_id, environment, secret_name, funding_key, replace):
    command = [cli, "--scope", scope, "env", "add", secret_name, environment,
               "--project", project_id, "--sensitive", "--yes"]
    if replace:
        command.append("--force")
    try:
        subprocess.run(command, input=funding_key, capture_output=True, text=True,
                       timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Vercel did not confirm the secret write.") from None


def has_env_key(contents, secret_name):
    return re.search(rf"(?m)^\s*(?:export[ \t]+)?{re.escape(secret_name)}[ \t]*=", contents) is not None


def verify_env_file(file, secret_name):
    if os.name != "posix":
        raise RuntimeError("The local env file destination requires a POSIX host.")
    file = Path(os.path.abspath(os.path.expanduser(file)))
    try:
        root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True,
                                           stderr=subprocess.DEVNULL, timeout=5).strip()).resolve()
        relative = file.resolve().relative_to(root)
        if file != root / relative or not file.parent.is_dir():
            raise ValueError("The env file must be inside the current project without symlinks.")
        if subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", str(relative)],
                          capture_output=True, timeout=5).returncode:
            raise ValueError("The env file must be ignored and untracked in this repository.")
        if file.exists():
            if not stat.S_ISREG(file.stat().st_mode):
                raise ValueError("The env file must be a regular file.")
            if has_env_key(file.read_text(), secret_name):
                raise ValueError(f"{secret_name} already exists in this file. Reuse the key or rotate it explicitly.")
        return file, relative
    except (OSError, ValueError, subprocess.SubprocessError):
        raise RuntimeError("Use a gitignored backend env file inside this project without an existing key.") from None


def save_to_env_file(file, secret_name, funding_key):
    import fcntl

    file, _ = verify_env_file(file, secret_name)
    flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(file, flags, 0o600), "a+", encoding="utf-8") as target:
        if not stat.S_ISREG(os.fstat(target.fileno()).st_mode):
            raise RuntimeError("The env file must be a regular file.")
        fcntl.flock(target.fileno(), fcntl.LOCK_EX)
        target.seek(0)
        if has_env_key(target.read(), secret_name):
            raise RuntimeError(f"{secret_name} already exists in this file.")
        os.fchmod(target.fileno(), 0o600)
        target.write(f"\n{secret_name}={funding_key}\n")


def funding_status(client_id, funding_key):
    url = f"{ORIGIN}/v1/sponsored/apps/{client_id}/status"
    try:
        result = request_json(url, None, funding_key, method="GET")
    except ApiError as exc:
        if exc.status in (401, 403):
            raise RuntimeError("AI Pass rejected the newly issued key. Check App funding before retrying.") from None
        return None
    except (OSError, ValueError):
        return None
    return result if isinstance(result, dict) else None


def confirm(bearer):
    for attempt in range(3):
        try:
            post(CONFIRM, bearer=bearer)
            return True
        except ApiError as exc:
            if exc.status != 429 and not 500 <= exc.status < 600:
                return False
        except OSError:
            pass
        if attempt < 2:
            time.sleep(2)
    return False


def provision(gcloud, target, google_account, firebase=None, delivery=None):
    google_token = google_access_token(gcloud, google_account) if gcloud else None
    destination = target.get("destination") or f"{target['projectId']}/{target['secretName']}"
    fingerprint = hashlib.sha256(json.dumps(target, sort_keys=True).encode()).hexdigest()
    device = post(DEVICE, {"agentName": "AI Pass funding setup", "projectFingerprint": fingerprint,
                           "requestedScopes": [SCOPE], "fundingKeyTarget": target})
    user_code = device["userCode"]
    if not re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", user_code):
        raise RuntimeError("AI Pass returned an invalid approval code.")
    approval_url = f"{ORIGIN}/agent/authorize?user_code={user_code}"
    if device.get("verificationUriComplete") != approval_url:
        raise RuntimeError("AI Pass returned an unexpected approval URL.")
    print(f"Approve the funding setup at {approval_url}", flush=True)
    bearer = wait_for_approval(device)
    result = post(ISSUE, bearer=bearer)
    issued = result["credential"]
    key_id = int(issued["key"]["id"])
    returned = result["target"]
    if (any(returned.get(k) != value for k, value in target.items())
            or not re.fullmatch(r"afk_[A-Za-z0-9_-]{43}", issued["token"])):
        raise RuntimeError(f"Unexpected response for issued key #{key_id}. Review it in App funding.")
    status = funding_status(target["clientId"], issued["token"])
    try:
        if delivery is not None:
            delivery(issued["token"])
        elif firebase is not None:
            save_with_firebase_cli(firebase, target, issued["token"])
        else:
            save_to_secret_manager(target, issued["token"], google_token)
    except ApiError as exc:
        raise RuntimeError(f"The key destination returned HTTP {exc.status} for key #{key_id}. "
                           "Check write permissions and the destination before retrying.") from None
    except (OSError, RuntimeError, ValueError):
        raise RuntimeError(f"Delivery for key #{key_id} could not be confirmed. "
                           "Check the destination and App funding before retrying.") from None
    if not confirm(bearer):
        raise RuntimeError(f"Key #{key_id} was stored in {destination}. "
                           "AI Pass did not confirm delivery. Check App funding before retiring an existing key.")
    print(f"Stored app funding key #{key_id} in {destination}.")
    if status is None:
        print("AI Pass credential status could not be verified.")
    elif status.get("modelApiEnabled") is True:
        print("AI Pass verified the funding key for backend model requests, including Fal.")
    else:
        print("AI Pass verified the funding key. This deployment does not advertise direct model access.")
    if status and status.get("oauthEnabled") is True:
        print("App-funded device OAuth is active.")
    if target["retireKeyId"] is not None:
        print(f"Retired funding key #{target['retireKeyId']}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-id", required=True)
    store = parser.add_mutually_exclusive_group(required=True)
    store.add_argument("--vercel-project", help="Existing Vercel project name or ID")
    store.add_argument("--env-file", help="Gitignored env file loaded by your local backend")
    store.add_argument("--project", help="Google Cloud/Firebase project for Secret Manager")
    parser.add_argument("--secret", default="AIPASS_FUNDING_KEY", help="Backend variable or secret name")
    parser.add_argument("--vercel-scope", help="Vercel team slug")
    parser.add_argument("--environment", choices=("production", "preview"), default="production")
    parser.add_argument("--replace", action="store_true", help="Replace the selected Vercel environment variable")
    parser.add_argument("--account", help="Authorized Google Cloud CLI login")
    parser.add_argument("--firebase-cli", action="store_true", help="Use the signed-in Firebase CLI for the secret write")
    parser.add_argument("--retire-key-id", type=int, help="Revoke this app's key after the new version is stored")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._~-]{1,255}", args.client_id):
        parser.error("Provide a valid AI Pass OAuth client ID.")
    if args.retire_key_id is not None and args.retire_key_id <= 0:
        parser.error("Provide a positive key ID to retire.")
    if (args.account or args.firebase_cli) and not args.project:
        parser.error("Google Cloud and Firebase options are only available with --project.")
    if args.firebase_cli and args.account:
        parser.error("Use --account with the Google Cloud CLI only.")
    if (args.vercel_scope or args.replace or args.environment != "production") and not args.vercel_project:
        parser.error("Vercel options require --vercel-project.")
    if args.retire_key_id and not args.project:
        parser.error("Switch and verify the backend before retiring the old key in App funding.")
    if args.project and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", args.project):
        parser.error("Provide a valid Google Cloud project ID.")
    secret_pattern = r"[A-Za-z0-9_-]{1,255}" if args.project else r"[A-Za-z_][A-Za-z0-9_]{0,254}"
    if not re.fullmatch(secret_pattern, args.secret) or args.secret.startswith(("NEXT_PUBLIC_", "VITE_", "PUBLIC_")):
        parser.error("Use a valid server-only secret name.")

    gcloud = firebase = delivery = destination = None
    try:
        if args.vercel_project:
            if not args.vercel_scope or not re.fullmatch(r"[A-Za-z0-9_-]+", args.vercel_scope):
                parser.error("Provide the Vercel team slug with --vercel-scope.")
            if not re.fullmatch(r"[A-Za-z0-9._-]+", args.vercel_project):
                parser.error("Provide a valid Vercel project name or ID.")
            cli = shutil.which("vercel")
            if cli is None:
                parser.error("Use the Vercel CLI already authorized for this project.")
            project_id, project_name = vercel_project(cli, args.vercel_scope, args.vercel_project)
            action = f"{args.environment} replacement" if args.replace else args.environment
            destination = f"Vercel {args.vercel_scope}/{project_name} ({action})"
            def delivery(key):
                save_to_vercel(cli, args.vercel_scope, project_id, args.environment, args.secret, key, args.replace)
        elif args.env_file:
            file, relative = verify_env_file(args.env_file, args.secret)
            destination = f"Local {relative}"
            def delivery(key):
                save_to_env_file(file, args.secret, key)
        elif args.firebase_cli:
            firebase = shutil.which("firebase")
        else:
            gcloud = shutil.which("gcloud")
        if args.project and not (gcloud or firebase):
            parser.error("Use an authorized Google Cloud or Firebase CLI for Secret Manager.")
        if destination and not re.fullmatch(r"[-A-Za-z0-9._:/() ]{1,120}", destination):
            parser.error("The destination must fit on the AI Pass approval screen.")
        target = {"clientId": args.client_id, "projectId": args.project, "secretName": args.secret,
                  "retireKeyId": args.retire_key_id}
        if destination:
            target["destination"] = destination
        provision(gcloud, target, args.account, firebase=firebase, delivery=delivery)
    except ApiError as exc:
        print(f"AI Pass setup request failed (HTTP {exc.status}). Check the approval and App funding panel.", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError):
        print("Funding setup could not be confirmed. Check App funding before requesting another key.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
