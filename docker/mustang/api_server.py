"""Minimal HTTP API in front of the Mustang CLI.

Only used by the invoice conformance tests and the optional post-render validation. The caller
uploads the PDF as base64 and this server runs the Mustang CLI on a temporary copy (Mustang checks
the XML/profile *and* the PDF/A container) and returns the report as JSON. Keeping the API this
small means the caller needs no Java toolchain of its own, and no shared volume: the file only
lives inside this container while it is being checked.

Every request and every outcome is logged, so ``docker compose logs mustang`` shows what was
validated and whether it came out OK, with warnings or as a failure.
"""

import base64
import json
import logging
import os
import re
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

logger = logging.getLogger("mustang.api")

MUSTANG_JAR = os.environ.get("MUSTANG_JAR", "/opt/mustang/Mustang-CLI.jar")
PORT = int(os.environ.get("MUSTANG_PORT", "8090"))
TIMEOUT_SECONDS = int(os.environ.get("MUSTANG_TIMEOUT_SECONDS", "180"))

# Mustang answers with an XML report: one <summary status="valid|invalid"/> per checked section and
# one <notice type="27" ...> per warning, e.g. the XRechnung notices (BR-DE-15, BR-DE-21) that a
# valid EN 16931 invoice may carry. Its exit code is 0 as soon as the file is accepted.
SUMMARY_STATUS_PATTERN = re.compile(r'<summary\s+status="(?P<status>[a-z]+)"')
NOTICE_PATTERN = re.compile(r"<notice\b[^>]*>(?P<message>.*?)</notice>", re.DOTALL)

OUTCOME_OK = "ok"
OUTCOME_WARNING = "warning"
OUTCOME_FAILED = "failed"


def classify_outcome(exit_code: int | None, report: str) -> tuple[str, list[str]]:
    """OK / WARNING / FAILED and the notices, from the exit code and the report."""
    if exit_code != 0 or "invalid" in SUMMARY_STATUS_PATTERN.findall(report):
        return OUTCOME_FAILED, []
    notices = [
        match.group("message").strip() for match in NOTICE_PATTERN.finditer(report)
    ]
    if notices:
        return OUTCOME_WARNING, notices
    return OUTCOME_OK, []


def _rejected(identifier: str, reason: str) -> dict:
    """A request the validator refuses before the CLI even runs (bad payload, timeout)."""
    logger.error("Validation FAILED for %s: %s", identifier, reason)
    return {
        "valid": False,
        "outcome": OUTCOME_FAILED,
        "notices": [],
        "report": "",
        "errors": [reason],
        "exit_code": None,
    }


def validate_content(file_name: str, content: bytes) -> dict:
    """Validate an uploaded file; it only exists in this container while it is checked."""
    with tempfile.TemporaryDirectory(prefix="mustang-") as directory:
        target = os.path.join(directory, os.path.basename(file_name) or "invoice.pdf")
        with open(target, "wb") as file:
            file.write(content)
        return _validate_file(target, file_name)


def _validate_file(target: str, identifier: str) -> dict:
    # The Mustang CLI has no --source option: it takes the files to validate from stdin with
    # --listfromstdin (the other option is a directory with -d).
    command = [
        "java",
        "-jar",
        MUSTANG_JAR,
        "--action",
        "validate",
        "--listfromstdin",
    ]
    try:
        completed = subprocess.run(
            command,
            input=f"{target}\n",
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return _rejected(identifier, "Mustang validation timed out")

    report = "\n".join(
        part for part in (completed.stdout, completed.stderr) if part
    ).strip()
    exit_code = completed.returncode
    outcome, notices = classify_outcome(exit_code, report)
    valid = outcome != OUTCOME_FAILED

    if outcome == OUTCOME_FAILED:
        logger.error("Validation FAILED for %s (exit code %s)", identifier, exit_code)
    elif outcome == OUTCOME_WARNING:
        logger.warning(
            "Validation WARNING for %s: the file is valid, but it has %s notice(s): %s",
            identifier,
            len(notices),
            "; ".join(notices),
        )
    else:
        logger.info("Validation OK for %s", identifier)

    return {
        "valid": valid,
        "outcome": outcome,
        "notices": notices,
        "report": report,
        "errors": (
            [] if valid else [line for line in report.splitlines() if line.strip()]
        ),
        "exit_code": exit_code,
    }


class ValidationHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _respond(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.rstrip("/")
        known_route = path in ("", "/ping")
        # Log a constant instead of the request path: the path is caller controlled.
        logger.info(
            "Request: GET %s from %s",
            "ping" if known_route else "unknown",
            self.client_address[0],
        )
        if known_route:
            self._respond(200, {"status": "ok"})
        else:
            self._respond(
                404, {"valid": False, "report": "", "errors": ["unknown path"]}
            )

    def do_POST(self) -> None:
        if self.path.rstrip("/") != "/validate":
            logger.info("Request: POST unknown path from %s", self.client_address[0])
            self._respond(
                404, {"valid": False, "report": "", "errors": ["unknown path"]}
            )
            return

        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            logger.error(
                "Validation FAILED: invalid JSON body from %s", self.client_address[0]
            )
            self._respond(
                400, {"valid": False, "report": "", "errors": ["invalid JSON body"]}
            )
            return

        file_name = payload.get("file_name")
        encoded_content = payload.get("content")
        if not file_name or not encoded_content:
            logger.error(
                "Validation FAILED: 'file_name' or 'content' missing in the request body"
            )
            self._respond(
                400,
                {
                    "valid": False,
                    "report": "",
                    "errors": ["missing 'file_name' or 'content'"],
                },
            )
            return
        try:
            content = base64.b64decode(encoded_content, validate=True)
        except ValueError:
            logger.error("Validation FAILED: 'content' is not valid base64")
            self._respond(
                400,
                {"valid": False, "report": "", "errors": ["'content' is not base64"]},
            )
            return

        logger.info(
            "Request: validate %s (%d bytes) from %s",
            os.path.basename(str(file_name)),
            len(content),
            self.client_address[0],
        )
        self._respond(200, validate_content(file_name, content))

    def log_message(self, format: str, *args) -> None:
        logger.debug("HTTP %s", format % args)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("Mustang validation API on :%s", PORT)
    # Plain HTTP is intended for this local, isolated test container.
    ThreadingHTTPServer(("0.0.0.0", PORT), ValidationHandler).serve_forever()  # NOSONAR
