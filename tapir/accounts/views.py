import base64
import json
import secrets
from urllib.parse import urlencode

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.contrib.auth.mixins import PermissionRequiredMixin, LoginRequiredMixin
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_GET
from django.views.generic import FormView
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.accounts.config import EMAIL_CHANGE_LINK_VALIDITY_MINUTES
from tapir.accounts.forms import AdminMailChangeForm
from tapir.accounts.models import EmailChangeRequest, TapirUser
from tapir.accounts.permissions import HasAccountsManagePermission
from tapir.accounts.serializers import (
    SendVerificationEmailsResponseSerializer,
    UnverifiedMembersResponseSerializer,
)
from tapir.accounts.services.email_verification_service import (
    EmailVerificationService,
)
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.accounts.services.mail_change_service import MailChangeService
from tapir.accounts.services.unverified_members_service import (
    UnverifiedMembersService,
)
from tapir.accounts.tasks import send_verification_emails
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import Member


@require_GET
def keycloak_login_redirect(request):
    next_url = request.GET.get("next")
    url = "/accounts/oidc/keycloak/login"
    if next_url:
        url += "?" + urlencode({"next": next_url})
    return HttpResponseRedirect(url)


@transaction.atomic
def change_email(request, **kwargs):
    data = json.loads(base64.b64decode(kwargs["token"]))
    user_id = data["user"]
    new_email = data["new_email"]
    matching_change_request = EmailChangeRequest.objects.filter(
        new_email=new_email, secret=data["secret"], user_id=user_id
    ).order_by("-created_at")
    cache = {}

    link_validity = relativedelta(minutes=EMAIL_CHANGE_LINK_VALIDITY_MINUTES)
    now = timezone.now()
    if matching_change_request.exists() and now < (
        matching_change_request[0].created_at + link_validity
    ):
        user = TapirUser.objects.get(id=user_id)
        MailChangeService.apply_mail_change(
            user=user, new_email=new_email, actor=user, cache=cache
        )
        return HttpResponseRedirect(
            reverse_lazy("wirgarten:member_detail", kwargs={"pk": user.id})
            + "?email_changed=true"
        )

    return HttpResponseRedirect(reverse_lazy("accounts:link_expired"))


class AdminApplyMailChangeView(LoginRequiredMixin, PermissionRequiredMixin, FormView):
    permission_required = Permission.Accounts.MANAGE
    form_class = AdminMailChangeForm

    def __init__(self):
        super().__init__()
        self.cache = {}

    def form_valid(self, form):
        self.user = get_object_or_404(TapirUser, id=form.cleaned_data["user_id"])
        new_email = form.cleaned_data["new_email"]
        MailChangeService.apply_mail_change(
            user=self.user,
            new_email=new_email,
            actor=self.request.user,
            cache=self.cache,
        )

        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("wirgarten:member_detail", kwargs={"pk": self.user.id})


class PasswordChangeRedirectView(View):
    """
    Sends the user to Keycloak's "update password" page.

    This used to be done in the browser with keycloak.js, which Keycloak no longer
    serves from version 26 on. A plain redirect to the authorization endpoint with
    kc_action=UPDATE_PASSWORD does the same and works with Keycloak 23 and 26.
    """

    def get(self, request, *args, **kwargs):
        config = settings.KEYCLOAK_ADMIN_CONFIG
        redirect_uri = (
            request.build_absolute_uri(reverse("index")) + "?passwordchanged=true"
        )
        params = {
            "client_id": config["FRONTEND_CLIENT_ID"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "response_mode": "fragment",
            "scope": "openid",
            "kc_action": "UPDATE_PASSWORD",
            "state": secrets.token_urlsafe(16),
        }
        public_url = config["PUBLIC_URL"].rstrip("/")
        realm = config["REALM_NAME"]
        return HttpResponseRedirect(
            f"{public_url}/realms/{realm}/protocol/openid-connect/auth?{urlencode(params)}"
        )


class ResendVerificationEmailApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsManagePermission]

    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str, required=True)],
        responses={200: str},
    )
    def post(self, request: Request):
        member = get_object_or_404(Member, id=request.query_params.get("member_id"))
        KeycloakUserManager.create_keycloak_user_if_necessary(
            user=member, initial_password=None
        )
        EmailVerificationService.send_verification_email(
            user=member, actor=request.user
        )
        return Response("OK")


class UnverifiedMembersApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasAccountsManagePermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: UnverifiedMembersResponseSerializer})
    def get(self, request: Request):
        members = UnverifiedMembersService.get_active_unverified_members(
            cache=self.cache
        )
        return Response(
            UnverifiedMembersResponseSerializer(
                {
                    "members": members,
                    "estimated_duration_seconds": UnverifiedMembersService.estimate_sending_duration_seconds(
                        member_count=len(members)
                    ),
                    "sending_in_progress": UnverifiedMembersService.is_sending_in_progress(),
                }
            ).data
        )

    @extend_schema(responses={200: SendVerificationEmailsResponseSerializer, 409: str})
    def post(self, request: Request):
        if UnverifiedMembersService.is_sending_in_progress():
            return Response(
                "Es läuft bereits ein Versand der Verifizierungs-Emails.",
                status=status.HTTP_409_CONFLICT,
            )
        members = UnverifiedMembersService.get_active_unverified_members(
            cache=self.cache
        )
        send_verification_emails.delay(
            member_ids=[member.id for member in members], actor_id=request.user.id
        )
        return Response(
            SendVerificationEmailsResponseSerializer(
                {
                    "member_count": len(members),
                    "estimated_duration_seconds": UnverifiedMembersService.estimate_sending_duration_seconds(
                        member_count=len(members)
                    ),
                }
            ).data
        )
