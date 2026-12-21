from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from apps.accounts.models import ConsoleAccess, User
from apps.accounts.roles import STAFF_IDENTITIES
from apps.activity.models import ActivityEvent

from .console_roles import assign_permissions
from .staff_access import console_role, eligible_email, eligible_owner, pending_owner

ACTIONS = {
    "role": ("Change role", "Changing permissions signs this person out on every device."),
    "signout": ("End sessions", "All signed-in devices will need to sign in again."),
    "reset-factor": ("Reset authenticator", "Confirm identity independently first. Existing sessions will end and setup will require the work email."),
    "suspend": ("Suspend", "This blocks console sign-in and ends existing sessions. Access can be restored."),
    "restore": ("Restore access", "This allows the administrator to sign in again with their password."),
    "revoke": ("Revoke invitation", "The invitation code will stop working. A new invitation will be required."),
    "delete": ("Delete account", "This permanently removes the staff account and ends its sessions. This cannot be undone."),
}


def access_state(person):
    if pending_owner(person):
        return "Invited"
    if eligible_owner(person) and person.has_usable_password():
        return "Active"
    if (not person.is_active and person.has_usable_password() and person.is_staff and console_role(person)
            and (person.console_access_granted or eligible_email(person.email)) and person.trashed_at is None):
        return "Suspended"
    return "Restricted"


def available_actions(person, actor):
    if person.pk == actor.pk:
        return ()
    state = access_state(person)
    if state == "Invited":
        return ("revoke",)
    if state == "Suspended":
        return ("restore", "delete")
    if state == "Active":
        return ("role", "signout", "reset-factor", "suspend", "delete")
    return ("delete",)


@require_GET
def staff_directory(request, site):
    query = request.GET.get("q", "").strip()
    people = User.objects.filter(STAFF_IDENTITIES).select_related("console").order_by("email")
    if query:
        people = people.filter(email__icontains=query)
    states = ("Active", "Invited", "Suspended", "Restricted")
    state = request.GET.get("access")
    if request.GET.get("order") == "recent":
        people = people.filter(last_login__isnull=False).order_by("-last_login", "email")
    elif request.GET.get("order") == "never":
        people = people.filter(last_login__isnull=True)
    if state in states:
        people = [person for person in people if access_state(person) == state]
    page = Paginator(people, 35).get_page(request.GET.get("page"))
    rows = [{
        "person": person, "state": access_state(person),
        "actions": [(key, ACTIONS[key][0]) for key in available_actions(person, request.user)],
    } for person in page]
    return render(request, "admin/staff_directory.html", {
        **site.each_context(request), "title": "Admin", "rows": rows, "states": states, "page": page, "query": query,
    })


@require_http_methods(["GET", "POST"])
def staff_action(request, site, pk, action):
    if action not in ACTIONS:
        raise Http404
    with transaction.atomic():
        people = User.objects.filter(STAFF_IDENTITIES)
        if request.method == "POST":
            # Lock both ends in a stable order so two owners cannot remove one another simultaneously.
            locked = {u.pk: u for u in people.select_for_update().filter(pk__in=[request.user.pk, pk]).order_by("pk")}
            actor = locked.get(request.user.pk)
            if not actor or not actor.is_superuser or not eligible_owner(actor) or actor.sessions_revoked_at != request.user.sessions_revoked_at:
                raise PermissionDenied
            person = locked.get(pk)
            if not person:
                raise Http404
        else:
            person = get_object_or_404(people, pk=pk)
        if action not in available_actions(person, request.user):
            raise PermissionDenied
        label, warning = ACTIONS[action]
        if request.method == "POST":
            if action in {"revoke", "delete"}:
                try:
                    with transaction.atomic():
                        person.delete()
                except ProtectedError:
                    messages.error(request, "Linked records require this account to be retained. Use suspension to block sign-in.")
                    return redirect("admin:staff-directory")
            else:
                if action == "role":
                    role = request.POST.get("role")
                    if role not in ConsoleAccess.Role.values:
                        raise PermissionDenied
                    person.is_superuser = role == "admin"
                    person.save(update_fields=["is_superuser"])
                    ConsoleAccess.objects.update_or_create(user=person, defaults={"role": role})
                    person.groups.clear()
                    assign_permissions(person, role)
                    ActivityEvent.objects.create(source="staff", actor_key=actor.pk.hex, action="request",
                                                 resource="console.role", record_key=str(person.pk), operation=role)
                if action == "reset-factor":
                    ConsoleAccess.objects.filter(user=person).update(authenticator="", last_step=-1, enrolled_at=None)
                if action in {"suspend", "restore"}:
                    person.is_active = action == "restore"
                person.sessions_revoked_at = timezone.now()
                person.save(update_fields=["is_active", "sessions_revoked_at"])
            result = {"role": "Role updated", "signout": "Sessions ended", "reset-factor": "Authenticator reset", "revoke": "Invitation revoked", "delete": "Account deleted",
                      "suspend": "Access suspended", "restore": "Access restored"}[action]
            messages.success(request, f"{result} for {person.email}.")
            return redirect("admin:staff-directory")
    return render(request, "admin/staff_confirm.html", {
        **site.each_context(request), "roles": ConsoleAccess.Role.choices, "role": console_role(person), "title": label, "person": person, "warning": warning, "action": action,
    })
