from django.http import Http404, HttpRequest, HttpResponse
from django.views import View

from tapir.core.mailman_templates.mailman_template_name import MailmanTemplateName
from tapir.core.services.mailman.mailing_list_template_text_builder import (
    MailingListTemplateTextBuilder,
)
from tapir.core.services.mailman.mailman_template_credentials_provider import (
    MailmanTemplateCredentialsProvider,
)


class MailmanTemplateView(View):
    # Mailman fetches the texts from here.
    # The version in the URL is not used by Tapir, it is only here to busts Mailman's cache.
    def get(
        self, request: HttpRequest, version: str, list_id: str, template_name: str
    ) -> HttpResponse:
        if not MailmanTemplateCredentialsProvider.is_authorization_header_valid(
            authorization_header=request.headers.get("Authorization")
        ):
            response = HttpResponse(status=401)
            response["WWW-Authenticate"] = 'Basic realm="mailman_templates"'
            return response

        if template_name not in MailmanTemplateName:
            raise Http404(f"Unknown template {template_name}")

        text = MailingListTemplateTextBuilder.build_text(
            template_name=MailmanTemplateName(template_name),
            list_id=list_id,
            cache={},
        )
        return HttpResponse(text, content_type="text/plain; charset=utf-8")
