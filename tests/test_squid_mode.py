"""Exercise the real build policy with simulated package transactions."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SquidModeTests(unittest.TestCase):
    def run_mode(self, mode, fail=False, restore_fail=False):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, WORK=tmp, FAIL=str(int(fail)),
                       RESTORE_FAIL=str(int(restore_fail)), MODE=mode,
                       HELPER=str(ROOT / "iso/squid-mode.sh"))
            script = """
set -eu
try_squid() {
    touch "$WORK/attempted" "$WORK/partial"
    if [ "$FAIL" = 1 ]; then echo 'solver failure'; return 7; fi
    printf '%s\\n' 'os-squid 1' 'squid 2' > "$WORK/squid-packages.txt"
}
restore_pristine_stage() {
    touch "$WORK/restored"
    [ "$RESTORE_FAIL" = 0 ] || return 9
    rm "$WORK/partial"
}
. "$HELPER"
argws_configure_squid "$MODE"
"""
            result = subprocess.run(["sh", "-c", script], env=env,
                                    capture_output=True, text=True)
            files = {p.name: p.read_text() for p in pathlib.Path(tmp).iterdir()}
            return result, files

    def test_auto_success(self):
        result, files = self.run_mode("AUTO")
        self.assertEqual(result.returncode, 0)
        self.assertIn("status=installed", files["squid-packages.txt"])
        self.assertIn("os-squid 1", files["squid-packages.txt"])
        self.assertNotIn("restored", files)

    def test_auto_fallback_restores_pristine_stage(self):
        result, files = self.run_mode("AUTO", fail=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("restored", files)
        self.assertNotIn("partial", files)
        self.assertEqual(files["squid-packages.txt"], "status=unavailable\nexit_code=7\n")
        self.assertIn("solver failure", files["squid-install.log"])

    def test_rollback_failure_blocks_iso(self):
        result, files = self.run_mode("AUTO", fail=True, restore_fail=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("squid-packages.txt", files)

    def test_required_fails_closed(self):
        result, files = self.run_mode("YES", fail=True)
        self.assertEqual(result.returncode, 7)
        self.assertNotIn("restored", files)

    def test_omit_does_not_attempt(self):
        result, files = self.run_mode("NO")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("attempted", files)
        self.assertEqual(files["squid-packages.txt"], "status=omitted-by-choice\n")

    def test_invalid_mode(self):
        result, files = self.run_mode("INVALID")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("attempted", files)
