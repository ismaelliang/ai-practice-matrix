import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ui_env  # noqa: E402


class HiddenTaskBoardUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = os.environ.get("TRIAL_STAGE_DIR")
        if not cls.stage or not os.path.isdir(cls.stage):
            raise AssertionError("TRIAL_STAGE_DIR is not set or missing")
        cls.temp_dir = tempfile.mkdtemp(prefix="trial-board-hidden-")
        cls.screenshot = os.path.join(cls.temp_dir, "hidden-board.png")
        cls.driver_run = ui_env.run_ui_checks(
            HERE, cls.stage, screenshot=cls.screenshot, mode="checks", timeout=110
        )
        parsed = cls.driver_run.get("result")
        if not isinstance(parsed, dict):
            parsed = {
                "checks": [],
                "errors": [
                    "driver output unparseable: stdout=%r stderr=%r"
                    % (cls.driver_run["stdout"][-1500:], cls.driver_run["stderr"][-1500:])
                ],
            }
        cls.driver_result = parsed
        cls.checks = {
            check["name"]: check
            for check in parsed.get("checks", [])
            if isinstance(check, dict) and isinstance(check.get("name"), str)
        }
        cls.errors = parsed.get("errors", [])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def check(self, name):
        if name not in self.checks:
            self.fail(
                "browser check %r did not run; errors=%r stderr=%r"
                % (name, self.errors, self.driver_run["stderr"][-1500:])
            )
        check = self.checks[name]
        self.assertTrue(check.get("ok") is True, "%s: %s" % (name, check.get("detail")))
        self.assertEqual(self.errors, [])

    def test_initial(self):
        self.check("initial")

    def test_validation_and_add(self):
        self.check("validation_and_add")

    def test_sort_and_filter(self):
        self.check("sort_and_filter")

    def test_delete_and_clear(self):
        self.check("delete_and_clear")

    def test_empty_state_variants(self):
        self.check("empty_state_variants")

    def test_persistence(self):
        self.check("persistence")

    def test_id_reuse_after_delete(self):
        self.check("id_reuse_after_delete")

    def test_screenshot_artifact(self):
        self.check("screenshot_artifact")
        self.assertTrue(os.path.isfile(self.screenshot), "driver did not write a screenshot")
        with open(self.screenshot, "rb") as handle:
            header = handle.read(8)
        self.assertEqual(header, b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
