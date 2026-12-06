import base64
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

skill_dir = Path(__file__).resolve().parent.parent / "skills/aipass-app-credit"
spec = importlib.util.spec_from_file_location("funding_setup", skill_dir / "scripts/setup_funding_key.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

TARGET = {"clientId": "owned-app", "projectId": "test-project", "secretName": "APP_KEY", "retireKeyId": 17}
DEVICE = {"userCode": "ABCD-EFGH", "deviceCode": "private-device-code", "expiresIn": 600, "interval": 5,
          "verificationUriComplete": setup.ORIGIN + "/agent/authorize?user_code=ABCD-EFGH"}
AUTHORIZATION = {"scopes": [setup.SCOPE], "accessToken": "private-setup-bearer"}
CREDENTIAL = "afk_" + "x" * 43
ISSUED = {"target": TARGET, "credential": {"key": {"id": 18}, "token": CREDENTIAL}}


class FundingSetupTest(unittest.TestCase):
    def setUp(self):
        self.status = setup.funding_status
        status_patch = patch.object(setup, "funding_status", return_value={"modelApiEnabled": True, "oauthEnabled": True})
        status_patch.start()
        self.addCleanup(status_patch.stop)

    def test_read_only_status_checks_the_exact_app_with_the_issued_key(self):
        with patch.object(setup, "request_json", return_value={"oauthEnabled": False}) as request:
            self.assertEqual(self.status("owned-app", CREDENTIAL), {"oauthEnabled": False})
        request.assert_called_once_with(setup.ORIGIN + "/v1/sponsored/apps/owned-app/status",
                                        None, CREDENTIAL, method="GET")

    def test_one_approval_delivers_key_directly_before_confirmation(self):
        output = io.StringIO()
        with patch.object(setup, "post", side_effect=[DEVICE, AUTHORIZATION, ISSUED, None]) as post, \
                patch.object(setup.time, "sleep"), patch.object(setup, "request_json") as google, \
                patch.object(setup.subprocess, "run") as run, contextlib.redirect_stdout(output):
            run.return_value.returncode = 0
            run.return_value.stdout = "private-google-bearer"
            setup.provision("/test/gcloud", TARGET, "authorized@example.test")

        self.assertEqual(run.call_args.args[0], ["/test/gcloud", "auth", "print-access-token",
                                                "--quiet", "--no-log-http", "--account", "authorized@example.test"])
        google.assert_called_once_with(
            setup.SECRET_MANAGER + "/projects/test-project/secrets/APP_KEY:addVersion",
            {"payload": {"data": base64.b64encode(CREDENTIAL.encode()).decode()}}, "private-google-bearer")
        self.assertEqual([call.args[0] for call in post.call_args_list],
                         [setup.DEVICE, setup.TOKEN, setup.ISSUE, setup.CONFIRM])
        self.assertNotIn(CREDENTIAL, output.getvalue())
        self.assertNotIn(DEVICE["deviceCode"], output.getvalue())
        self.assertNotIn("private-google-bearer", output.getvalue())
        self.assertIn("Retired funding key #17.", output.getvalue())

    def test_vercel_approval_writes_the_full_key_to_the_verified_project_on_stdin(self):
        target = {"clientId": "owned-app", "projectId": None, "secretName": "APP_KEY", "retireKeyId": None,
                  "destination": "Vercel team/fileyab (production)"}
        response = {**ISSUED, "target": target}
        output = io.StringIO()
        with patch.object(setup, "post", side_effect=[DEVICE, AUTHORIZATION, response, None]) as post, \
                patch.object(setup.time, "sleep"), patch.object(setup.subprocess, "run") as run, \
                contextlib.redirect_stdout(output):
            setup.provision(None, target, None, delivery=lambda key: setup.save_to_vercel(
                "/test/vercel", "team", "prj_Synthetic", "production", "APP_KEY", key, True))
        self.assertEqual(run.call_args.args[0], [
            "/test/vercel", "--scope", "team", "env", "add", "APP_KEY", "production",
            "--project", "prj_Synthetic", "--sensitive", "--yes", "--force"])
        self.assertEqual(run.call_args.kwargs["input"], CREDENTIAL)
        self.assertNotIn(CREDENTIAL, output.getvalue())
        self.assertEqual([call.args[0] for call in post.call_args_list],
                         [setup.DEVICE, setup.TOKEN, setup.ISSUE, setup.CONFIRM])

    @unittest.skipUnless(os.name == "posix", "local env delivery uses POSIX file permissions")
    def test_local_delivery_rejects_unignored_paths_and_preserves_existing_env_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / ".gitignore").write_text(".env.local\n")
            with contextlib.chdir(repo):
                with self.assertRaises(RuntimeError):
                    setup.verify_env_file("ordinary.txt", "APP_KEY")
                env_file = repo / ".env.local"
                env_file.write_text("PORT=3000\n")
                setup.save_to_env_file(env_file, "APP_KEY", CREDENTIAL)
                self.assertIn("PORT=3000\n", env_file.read_text())
                self.assertIn(f"APP_KEY={CREDENTIAL}\n", env_file.read_text())
                self.assertEqual(env_file.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(RuntimeError):
                    setup.save_to_env_file(env_file, "APP_KEY", "different-key")

    def test_creates_only_the_approved_missing_secret(self):
        with patch.object(setup, "request_json", side_effect=[setup.ApiError(404, None), None, None]) as google:
            setup.save_to_secret_manager(TARGET, CREDENTIAL, "private-google-bearer")
        self.assertEqual(google.call_args_list[1].args[:2], (
            setup.SECRET_MANAGER + "/projects/test-project/secrets?secretId=APP_KEY",
            {"replication": {"automatic": {}}}))
        self.assertEqual(google.call_args_list[0], google.call_args_list[2])

    def test_firebase_cli_receives_the_secret_over_stdin(self):
        output = io.StringIO()
        with patch.object(setup, "post", side_effect=[DEVICE, AUTHORIZATION, ISSUED, None]) as post, \
                patch.object(setup.time, "sleep"), patch.object(setup.subprocess, "run") as run, \
                contextlib.redirect_stdout(output):
            run.return_value.returncode = 0
            run.return_value.stdout = CREDENTIAL
            setup.provision(None, TARGET, None, firebase="/test/firebase")

        self.assertEqual(run.call_args.args[0], [
            "/test/firebase", "functions:secrets:set", "APP_KEY", "--project", "test-project",
            "--data-file", "-", "--non-interactive", "--json"])
        self.assertEqual(run.call_args.kwargs["input"], CREDENTIAL)
        self.assertNotIn(CREDENTIAL, output.getvalue())
        self.assertEqual(post.call_args_list[-1].args[0], setup.CONFIRM)

    def test_decline_never_issues_or_stores_a_key(self):
        with patch.object(setup, "post", side_effect=[DEVICE, setup.ApiError(400, "access_denied")]) as post, \
                patch.object(setup.time, "sleep"), patch.object(setup, "google_access_token", return_value="google-token"), \
                patch.object(setup, "save_to_secret_manager") as save, \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "declined"):
                setup.provision("/test/gcloud", TARGET, None)
        save.assert_not_called()
        self.assertEqual(post.call_count, 2)

    def test_failed_or_mismatched_storage_never_confirms_retirement(self):
        mismatch = {**ISSUED, "target": {**TARGET, "projectId": "different-project"}}
        for response, expected_calls in ((mismatch, 0), (ISSUED, 1)):
            with self.subTest(expected_calls=expected_calls):
                with patch.object(setup, "post", side_effect=[DEVICE, AUTHORIZATION, response]) as post, \
                        patch.object(setup.time, "sleep"), patch.object(setup, "google_access_token", return_value="google-token"), \
                        patch.object(setup, "save_to_secret_manager", side_effect=setup.ApiError(403, None)) as save, \
                        contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(RuntimeError, "#18"):
                        setup.provision("/test/gcloud", TARGET, None)
                self.assertEqual(save.call_count, expected_calls)
                self.assertEqual([call.args[0] for call in post.call_args_list],
                                 [setup.DEVICE, setup.TOKEN, setup.ISSUE])

    def test_confirmation_retries_only_the_confirmation(self):
        with patch.object(setup, "post", side_effect=[setup.ApiError(503, None), None]) as post, \
                patch.object(setup.time, "sleep"):
            self.assertTrue(setup.confirm("synthetic-setup"))
        self.assertEqual([call.args[0] for call in post.call_args_list], [setup.CONFIRM, setup.CONFIRM])


if __name__ == "__main__":
    unittest.main()
