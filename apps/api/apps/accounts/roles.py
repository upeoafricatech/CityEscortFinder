from django.db.models import Q

STAFF_IDENTITIES = Q(is_staff=True) | Q(is_superuser=True) | Q(console_access_granted=True)


def is_member_account(user):
    return (
        user.is_authenticated
        and user.is_active
        and user.trashed_at is None
        and not (user.is_staff or user.is_superuser or user.console_access_granted)
    )
