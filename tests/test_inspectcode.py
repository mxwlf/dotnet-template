"""Check that the JetBrains inspection gate fails closed."""
import importlib.util
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "eng/scripts/inspectcode.py"
spec = importlib.util.spec_from_file_location("inspectcode", SCRIPT)
inspectcode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inspectcode)


class InspectionGateTests(unittest.TestCase):
    """Exercise the inspection report and process boundary without installing a tool."""

    def run_gate(self, report, returncode=0):
        """Run the gate with a simulated inspection process."""
        def run(command, **_kwargs):
            self.assertIn("--properties=Configuration=Debug", command)
            path = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--output=")))
            if report is not None:
                path.write_text(report, encoding="utf-8")
            return types.SimpleNamespace(returncode=returncode)

        with patch.object(inspectcode.subprocess, "run", side_effect=run), patch.object(inspectcode.sys, "argv", [str(SCRIPT), "Debug"]):
            return inspectcode.main()

    def test_clean_report_passes(self):
        self.assertEqual(0, self.run_gate(json.dumps({"version": "2.1.0", "runs": [{"results": []}]})))

    def test_warning_fails(self):
        finding = {"level": "warning", "ruleId": "PrimaryConstructorParameterCaptureDisallowed",
                   "message": {"text": "capture"}, "locations": [{"physicalLocation": {
                       "artifactLocation": {"uri": "example.cs"}, "region": {"startLine": 3}}}]}
        self.assertEqual(1, self.run_gate(json.dumps({"version": "2.1.0", "runs": [{"results": [finding]}]})))

    def test_missing_or_invalid_report_fails(self):
        self.assertEqual(1, self.run_gate(None))
        self.assertEqual(1, self.run_gate("invalid"))
        self.assertEqual(1, self.run_gate('{"version":"2.1.0","runs":[]}'))

    def test_tool_failure_propagates(self):
        self.assertEqual(7, self.run_gate(None, returncode=7))


if __name__ == "__main__":
    unittest.main()
