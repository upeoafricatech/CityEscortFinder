from datetime import timedelta

from .models import MembershipPlan, Subscription


def membership_window(owner_id, country_id, at, *, lock=False, audience=MembershipPlan.Audience.INDIVIDUAL):
    terms = (
        Subscription.objects.filter(
            owner_id=owner_id,
            plan__audience=audience,
            country_id=country_id,
            status=Subscription.Status.ACTIVE,
            ends_at__gt=at,
        )
        .select_related("plan", "receipt")
        .order_by("starts_at", "pk")
    )
    if lock:
        terms = terms.select_for_update(of=("self",))
    return continuous_membership_window(list(terms), at)


def continuous_membership_window(terms, at):
    current = max(
        (term for term in terms if term.starts_at <= at),
        key=lambda term: (term.ends_at, term.pk),
        default=None,
    )
    if current is None:
        return None, at, []

    end = current.ends_at
    queued = []
    for term in terms:
        if term.starts_at <= at:
            continue
        if term.starts_at > end:
            break
        queued.append(term)
        end = max(end, term.ends_at)
    return current, end, queued


def bonus_receipt(term):
    if not term or not term.plan or not term.plan.bonus_days:
        return None
    receipt = getattr(term, "receipt", None)
    return receipt if receipt and receipt.refunded_at is None else None


def extend_with_bonus(term, receipt, queued, at):
    extra = timedelta(days=MembershipPlan.BONUS_DAYS)
    previous_end = term.ends_at
    term.ends_at += extra
    term.save(update_fields=["ends_at", "updated_at"])
    for renewal in queued:
        if renewal.starts_at >= previous_end:
            renewal.starts_at += extra
            renewal.ends_at += extra
            renewal.save(update_fields=["starts_at", "ends_at", "updated_at"])
    receipt.bonus_claimed_at = at
    receipt.save(update_fields=["bonus_claimed_at"])
