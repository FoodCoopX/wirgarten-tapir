from rest_framework import permissions

from tapir.wirgarten.constants import Permission


class HasInvoiceAdminPermission(permissions.BasePermission):
    """Invoicing is managed by whoever may view payments: the same permission as the page."""

    def has_permission(self, request, view):
        return request.user.has_perm(Permission.Payments.VIEW)
