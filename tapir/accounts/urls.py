from django.urls import path
from django.views import generic

from tapir.accounts.views import (
    change_email,
    AdminApplyMailChangeView,
    PasswordChangeRedirectView,
    ResendVerificationEmailApiView,
    UnverifiedMembersApiView,
)

app_name = "accounts"
urlpatterns = [
    # Standard login/logout/password views should be un-namespaced because Django refers to them in a few places and
    # it's easier to do it like this than hunt down all the places and fix the references
    path(
        "password_change",
        PasswordChangeRedirectView.as_view(),
        name="password_change",
    ),
    path("email_change/<str:token>", change_email, name="change_email_confirm"),
    path(
        "admin_apply_mail_change",
        AdminApplyMailChangeView.as_view(),
        name="admin_apply_mail_change",
    ),
    path(
        "api/resend_verification_email",
        ResendVerificationEmailApiView.as_view(),
        name="resend_verification_email",
    ),
    path(
        "api/unverified_members",
        UnverifiedMembersApiView.as_view(),
        name="unverified_members",
    ),
    path(
        "link_expired",
        generic.TemplateView.as_view(template_name="accounts/link_expired.html"),
        name="link_expired",
    ),
]
