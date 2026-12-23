"""The Mustang API classifies and logs every validation as OK, WARNING or FAILED.

The API server is not part of the Django package (it runs in the mustang container, see
``docker/mustang``), so it is loaded by path here. What is asserted is the classification the log
lines and the response use: a valid file is OK, a valid file with notices is a WARNING and anything
the CLI rejects is a FAILED.
"""

import importlib.util
from pathlib import Path

from tapir.wirgarten.tests.test_utils import TapirUnitTest

API_SERVER_PATH = (
    Path(__file__).resolve().parents[4] / "docker" / "mustang" / "api_server.py"
)

VALID_REPORT = """<?xml version="1.0" encoding="UTF-8"?>
<validation filename="invoice.pdf">
  <summary status="valid"/>
</validation>"""

REPORT_WITH_NOTICES = """<?xml version="1.0" encoding="UTF-8"?>
<validation filename="invoice.pdf">
  <messages>
    <notice type="27" criterion="...">[BR-DE-15] Das Element "Buyer reference" fehlt.</notice>
    <notice type="27" criterion="...">[BR-DE-21] Die Spezifikationskennung passt nicht.</notice>
  </messages>
  <summary status="valid"/>
</validation>"""

INVALID_REPORT = """<?xml version="1.0" encoding="UTF-8"?>
<validation filename="invoice.pdf">
  <summary status="invalid"/>
</validation>"""


class TestMustangApiServerOutcome(TapirUnitTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        spec = importlib.util.spec_from_file_location(
            "mustang_api_server", API_SERVER_PATH
        )
        cls.api_server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.api_server)

    def test_classifyOutcome_validReportWithoutNotices_isOk(self):
        outcome, notices = self.api_server.classify_outcome(0, VALID_REPORT)

        self.assertEqual("ok", outcome)
        self.assertEqual([], notices)

    def test_classifyOutcome_validReportWithNotices_isAWarning(self):
        outcome, notices = self.api_server.classify_outcome(0, REPORT_WITH_NOTICES)

        self.assertEqual("warning", outcome)
        self.assertEqual(2, len(notices))
        self.assertIn("[BR-DE-15]", notices[0])

    def test_classifyOutcome_rejectedReport_isFailed(self):
        outcome, _ = self.api_server.classify_outcome(0, INVALID_REPORT)

        self.assertEqual("failed", outcome)

    def test_classifyOutcome_nonZeroExitCode_isFailedEvenWithAValidReport(self):
        outcome, _ = self.api_server.classify_outcome(1, VALID_REPORT)

        self.assertEqual("failed", outcome)

    def test_classifyOutcome_requestRejectedBeforeTheCli_isFailed(self):
        outcome, _ = self.api_server.classify_outcome(None, "")

        self.assertEqual("failed", outcome)

    def test_rejected_logsAndReportsAFailure(self):
        with self.assertLogs("mustang.api", level="ERROR") as logs:
            payload = self.api_server._rejected("invoice.pdf", "file not found")

        self.assertEqual("failed", payload["outcome"])
        self.assertFalse(payload["valid"])
        self.assertEqual([], payload["notices"])
        self.assertEqual(["file not found"], payload["errors"])
        self.assertIn("Validation FAILED for invoice.pdf", logs.output[0])
