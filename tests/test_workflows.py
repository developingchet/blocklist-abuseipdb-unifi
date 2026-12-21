"""Run the workflows' shell steps against stand-ins for gh and the converter."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASH = (str(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe")
        if os.name == "nt" else shutil.which("bash"))
STUBS = r"""
sleep() { :; }
git() { :; }
python3() { echo "python3 $*" >> "$CALLS"; }
gh() {
  echo "gh $*" >> "$CALLS"
  case "$1 $2" in
    'api repos/'*) [[ -n "${WAIT_TIMER-}" ]] || return 1; echo "$WAIT_TIMER" ;;
    'workflow run') [[ "$3" != "${BROKEN_WORKFLOW-}" ]] ;;
    'issue list') echo "${OPEN_ISSUE-}" ;;
  esac
}
"""


def step(workflow, name):
    """Return one named step's YAML and its run script."""
    text = (ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
    block = text.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]
    script = []
    for line in block.split("        run: |\n", 1)[1].splitlines():
        if line and not line.startswith(" " * 10):
            break
        script.append(line)
    return block, textwrap.dedent("\n".join(script)) + "\n"


@unittest.skipUnless(BASH and Path(BASH).is_file(), "Bash is required")
class WorkflowShellTests(unittest.TestCase):
    def run_step(self, workflow, name, **variables):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script, calls = root / "step.sh", root / "calls"
            script.write_text(STUBS + step(workflow, name)[1], encoding="utf-8", newline="\n")
            calls.touch()
            env = os.environ | {
                "CALLS": calls.as_posix(), "RUNNER_TEMP": root.as_posix(),
                "GITHUB_ENV": (root / "env").as_posix(), "GITHUB_REPOSITORY": "example/mirror",
                "DEFAULT_BRANCH": "main", "RUN_URL": "https://example.test/run",
            } | variables
            # The flags GitHub uses for `shell: bash`.
            result = subprocess.run([BASH, "--noprofile", "--norc", "-eo", "pipefail", str(script)],
                                    env=env, text=True, capture_output=True)
            return result, calls.read_text().splitlines()

    @staticmethod
    def dispatched(calls):
        return [call.split()[3] for call in calls if call.startswith("gh workflow run")]

    def schedule(self, **variables):
        return self.run_step("scheduler.yml", "Dispatch the sync and the next scheduler run", **variables)

    def test_scheduler_chains_only_behind_a_wait_timer(self):
        result, calls = self.schedule(WAIT_TIMER="60")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.dispatched(calls), ["sync.yml", "scheduler.yml"])
        self.assertIn("gh api repos/example/mirror/environments/hourly-sync", "\n".join(calls))
        self.assertNotIn("::notice::", result.stdout)

    def test_scheduler_without_a_wait_timer_syncs_once_and_stops(self):
        result, calls = self.schedule(WAIT_TIMER="0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.dispatched(calls), ["sync.yml"])
        self.assertIn("::notice::", result.stdout)
        self.assertIn("environments/hourly-sync -F wait_timer=60", result.stdout)

    def test_unreadable_wait_timer_syncs_once_and_fails_the_run(self):
        for timer in ("", "not found"):
            with self.subTest(timer=timer):
                result, calls = self.schedule(WAIT_TIMER=timer)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(self.dispatched(calls), ["sync.yml"])
                self.assertIn("::error::Not starting the next run", result.stdout)

    def test_scheduler_keeps_the_chain_when_the_sync_dispatch_fails(self):
        result, calls = self.schedule(WAIT_TIMER="60", BROKEN_WORKFLOW="sync.yml")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(self.dispatched(calls)[-1], "scheduler.yml")

    def test_failed_recovery_dispatch_still_tries_both_and_raises_the_issue(self):
        result, calls = self.run_step("freshness.yml", "Dispatch a sync and the hourly scheduler",
                                      BROKEN_WORKFLOW="sync.yml")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(self.dispatched(calls)[-1], "scheduler.yml")
        block, _ = step("freshness.yml", "Open or update the overdue-mirror issue")
        self.assertIn("if: ${{ !cancelled() }}", block)

    def test_overdue_issue_is_created_once_then_commented(self):
        for number, command in (("", "gh issue create"), ("7", "gh issue comment 7")):
            with self.subTest(number=number):
                result, calls = self.run_step("freshness.yml", "Open or update the overdue-mirror issue",
                                              OPEN_ISSUE=number)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("--app github-actions", calls[0])
                self.assertTrue(any(call.startswith(command) for call in calls), calls)

    def test_passing_check_closes_only_the_workflow_accounts_issue(self):
        for number in ("20", ""):
            with self.subTest(number=number):
                result, calls = self.run_step("freshness.yml", "Close the overdue-mirror issue",
                                              OPEN_ISSUE=number)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("--app github-actions", calls[0])
                closes = [call for call in calls if call.startswith("gh issue close")]
                self.assertEqual(len(closes), 1 if number else 0, calls)
                if number:
                    self.assertIn("gh issue close 20 --repo example/mirror --comment", closes[0])
        workflow = (ROOT / ".github/workflows/freshness.yml").read_text(encoding="utf-8")
        self.assertIn("  resolve:\n    needs: check\n    if: needs.check.result == 'success'\n", workflow)

    def test_size_change_override_reaches_the_converter_only_when_requested(self):
        for requested in ("true", "false"):
            with self.subTest(requested=requested):
                result, calls = self.run_step("sync.yml", "Download, validate, and convert all feeds",
                                              FORCE_REPUBLISH="false", ACCEPT_SIZE_CHANGE=requested)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("--skip-unchanged", calls[-1])
                self.assertEqual("--accept-size-change" in calls[-1], requested == "true")


if __name__ == "__main__":
    unittest.main()
