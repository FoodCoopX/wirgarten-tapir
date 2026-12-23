"""Thin client for the local Mustang validation container (see ``docker/mustang``).

The container bundles the Mustang CLI behind a two-route HTTP API. The caller uploads the PDF
itself, so the file never leaves the container it is checked in and no shared volume is needed —
and pytest does not need a Java toolchain.

The conformance test runs only with ``INVOICE_VALIDATION=1``; with the flag set an unreachable
validator fails the test instead of skipping it. Set ``MUSTANG_URL`` when the container is not
reachable under the compose service name.
"""

import base64
import os
from dataclasses import dataclass, field

import requests

DEFAULT_MUSTANG_URL = "http://mustang:8090"
REQUEST_TIMEOUT_SECONDS = 300
PING_TIMEOUT_SECONDS = 5


@dataclass
class ValidationResult:
    valid: bool
    report: str = ""
    errors: list[str] = field(default_factory=list)
    # The notices of a valid file (e.g. the XRechnung notices), see docker/mustang/api_server.py.
    notices: list[str] = field(default_factory=list)


class MustangValidator:
    @classmethod
    def get_url(cls) -> str:
        return os.environ.get("MUSTANG_URL", DEFAULT_MUSTANG_URL).rstrip("/")

    @classmethod
    def is_available(cls) -> bool:
        try:
            response = requests.get(
                f"{cls.get_url()}/ping", timeout=PING_TIMEOUT_SECONDS
            )
        except requests.RequestException:
            return False
        return response.status_code == 200

    @classmethod
    def validate(cls, content: bytes, file_name: str) -> ValidationResult:
        response = requests.post(
            f"{cls.get_url()}/validate",
            json={
                "file_name": file_name,
                "content": base64.b64encode(content).decode("ascii"),
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        return ValidationResult(
            valid=bool(payload.get("valid")),
            report=payload.get("report", ""),
            errors=list(payload.get("errors", [])),
            notices=list(payload.get("notices", [])),
        )
