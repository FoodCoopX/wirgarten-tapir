from unittest.mock import MagicMock

from django.core.mail import EmailMessage

from tapir.mail.services.smtp_backend_with_dsn import SmtpBackendWithDsn
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestSmtpBackendWithDsn(TapirUnitTest):
    def test_send_messageHasEnvidAndServerSupportsDsn_requestsDsn(self):
        backend, connection = self._build_backend(server_supports_dsn=True)
        message = self._build_message()
        message.dsn_envid = "dispatch_id"

        backend._send(message)

        call_kwargs = connection.sendmail.call_args.kwargs
        self.assertEqual(["RET=HDRS", "ENVID=dispatch_id"], call_kwargs["mail_options"])
        self.assertEqual(["NOTIFY=SUCCESS,FAILURE,DELAY"], call_kwargs["rcpt_options"])

    def test_send_messageHasNoEnvid_requestsNoDsn(self):
        backend, connection = self._build_backend(server_supports_dsn=True)

        backend._send(self._build_message())

        call_kwargs = connection.sendmail.call_args.kwargs
        self.assertEqual([], call_kwargs["mail_options"])
        self.assertEqual([], call_kwargs["rcpt_options"])

    def test_send_serverDoesNotSupportDsn_requestsNoDsn(self):
        backend, connection = self._build_backend(server_supports_dsn=False)
        message = self._build_message()
        message.dsn_envid = "dispatch_id"

        backend._send(message)

        call_kwargs = connection.sendmail.call_args.kwargs
        self.assertEqual([], call_kwargs["mail_options"])
        self.assertEqual([], call_kwargs["rcpt_options"])

    @staticmethod
    def _build_backend(
        server_supports_dsn: bool,
    ) -> tuple[SmtpBackendWithDsn, MagicMock]:
        backend = SmtpBackendWithDsn(alias="test", host="localhost", port=25)
        connection = MagicMock()
        connection.has_extn.return_value = server_supports_dsn
        backend.connection = connection
        return backend, connection

    @staticmethod
    def _build_message() -> EmailMessage:
        return EmailMessage(
            subject="Subject",
            body="Body",
            from_email="sender@example.com",
            to=["recipient@example.com"],
        )
