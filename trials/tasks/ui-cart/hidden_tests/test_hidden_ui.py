import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ui_env  # noqa: E402


class HiddenCartUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = os.environ.get("TRIAL_STAGE_DIR")
        if not cls.stage or not os.path.isdir(cls.stage):
            raise AssertionError("TRIAL_STAGE_DIR is not set or missing")
        cls.temp_dir = tempfile.mkdtemp(prefix="trial-ui-hidden-")
        cls.screenshot = os.path.join(cls.temp_dir, "hidden-cart.png")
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

    def test_initial_empty_state(self):
        self.check("initial_empty_state")

    def test_add_and_totals(self):
        self.check("add_and_totals")

    def test_promo_save10_edge(self):
        self.check("promo_save10_edge")

    def test_quantity_controls(self):
        self.check("quantity_controls")

    def test_promo_validation(self):
        self.check("promo_validation")

    def test_persistence(self):
        self.check("persistence")

    def test_screenshot_artifact(self):
        self.check("screenshot_artifact")
        self.assertTrue(os.path.isfile(self.screenshot), "driver did not write a screenshot")
        with open(self.screenshot, "rb") as handle:
            header = handle.read(8)
        self.assertEqual(header, b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
