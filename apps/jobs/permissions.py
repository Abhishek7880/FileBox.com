from rest_framework.permissions import BasePermission


class IsJobOwnerOrGuestSession(BasePermission):
    """Allows access only to the job's owning authenticated user, or the guest
    session that created it (matched via Django's session key)."""

    def has_object_permission(self, request, view, obj):
        return obj.owned_by(request)
