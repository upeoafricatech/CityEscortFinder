"""Install transaction-coupled audit triggers for the directory's business tables."""

from django.db import migrations


MODULES = {"accounts", "announcements", "locations", "profiles", "subscriptions"}
HOUSEKEEPING = {"updated_at", "last_activity_at", "next_check_at"}


def tables(apps):
    for model in apps.get_models(include_auto_created=True):
        opts = model._meta
        if opts.app_label in MODULES or opts.db_table in {"auth_group", "auth_group_permissions"}:
            yield opts


def subject_expression(opts, row, quote):
    fields = {f.name: f for f in opts.local_fields}
    if opts.label_lower == "accounts.user":
        return f"{row}.{quote(opts.pk.column)}"
    for key in ("owner", "user"):
        if key in fields:
            return f"{row}.{quote(fields[key].column)}"
    for key in ("profile", "subscription", "agency"):
        field = fields.get(key)
        if field and field.is_relation:
            parent = field.remote_field.model._meta
            owner = next((f for f in parent.local_fields if f.name == "owner"), None)
            if owner:
                return (f"(SELECT p.{quote(owner.column)} FROM {quote(parent.db_table)} p "
                        f"WHERE p.{quote(parent.pk.column)} = {row}.{quote(field.column)})")
    return None


def install(apps, editor):
    pg = editor.connection.vendor == "postgresql"
    quote = editor.quote_name
    for opts in tables(apps):
        table = quote(opts.db_table)
        cols = [f for f in opts.local_fields if not f.primary_key and f.name not in HOUSEKEEPING]
        # Compare values only inside the trigger. Persist field names, never contents.
        compare = "IS DISTINCT FROM" if pg else "IS NOT"
        changed = " || ".join(
            f"CASE WHEN NEW.{quote(f.column)} {compare} OLD.{quote(f.column)} "
            f"THEN '{f.name}, ' ELSE '' END" for f in cols
        ) or "''"
        for verb, action, row in (("INSERT", "create", "NEW"), ("UPDATE", "update", "NEW"), ("DELETE", "delete", "OLD")):
            name = f"audit_{opts.db_table}_{action}"
            fields = f"rtrim({changed}, ', ')" if verb == "UPDATE" else "''"
            when = f"WHEN (({changed}) <> '')" if verb == "UPDATE" else ""
            pk = f"CAST({row}.{quote(opts.pk.column)} AS text)"
            if opts.auto_created:
                pk = " || ':' || ".join(f"CAST({row}.{quote(f.column)} AS text)" for f in cols)
            subject = subject_expression(opts, row, quote)
            owner = f"COALESCE(replace(CAST({subject} AS text), '-', ''), '')" if subject else "''"
            if pg:
                lookup = lambda key: f"context->>'{key}'"  # noqa: E731
                stamp = "clock_timestamp()"
            else:
                lookup = lambda key: f"activity_context('{key}')"  # noqa: E731
                stamp = "strftime('%Y-%m-%d %H:%M:%f', 'now')"
            insert = f"""
                INSERT INTO activity_activityevent
                (occurred_at, source, actor_key, subject_key, action, resource, record_key, fields, operation, request_key)
                VALUES ({stamp}, COALESCE(NULLIF({lookup('source')}, ''), 'system'), COALESCE({lookup('actor_key')}, ''),
                        {owner}, '{action}', '{opts.label_lower}', {pk}, {fields},
                        COALESCE({lookup('operation')}, ''), COALESCE({lookup('request_key')}, ''));
            """
            if pg:
                editor.execute(f"""
                    CREATE FUNCTION {quote(name)}() RETURNS trigger LANGUAGE plpgsql AS $$
                    DECLARE context jsonb := COALESCE(NULLIF(current_setting('directory.activity', true), ''), '{{}}')::jsonb;
                    BEGIN {insert} RETURN NULL; END $$;
                """, params=None)
                editor.execute(f"CREATE TRIGGER {quote(name)} AFTER {verb} ON {table} FOR EACH ROW "
                               f"{when} EXECUTE FUNCTION {quote(name)}()", params=None)
            else:
                editor.execute(f"CREATE TRIGGER {quote(name)} AFTER {verb} ON {table} FOR EACH ROW "
                               f"{when} BEGIN {insert} END", params=None)


def uninstall(apps, editor):
    for opts in tables(apps):
        for action in ("create", "update", "delete"):
            name = editor.quote_name(f"audit_{opts.db_table}_{action}")
            if editor.connection.vendor == "postgresql":
                editor.execute(f"DROP TRIGGER IF EXISTS {name} ON {editor.quote_name(opts.db_table)}")
                editor.execute(f"DROP FUNCTION IF EXISTS {name}()")
            else:
                editor.execute(f"DROP TRIGGER IF EXISTS {name}")


def import_history(apps, editor):
    Event = apps.get_model("activity", "ActivityEvent")
    history = apps.get_model("admin", "LogEntry").objects.using(editor.connection.alias)
    batch = []
    for entry in history.select_related("content_type").order_by("pk").iterator():
        if not entry.content_type:
            continue
        resource = f"{entry.content_type.app_label}.{entry.content_type.model}"
        batch.append(Event(
            occurred_at=entry.action_time, source="staff", actor_key=entry.user_id.hex,
            action={1: "create", 2: "update", 3: "delete"}.get(entry.action_flag, "request"),
            resource=resource, record_key=(entry.object_id or "")[:64], operation="Historical admin entry",
        ))
        if len(batch) == 500:
            Event.objects.using(editor.connection.alias).bulk_create(batch)
            batch.clear()
    Event.objects.using(editor.connection.alias).bulk_create(batch)


def remove_import(apps, editor):
    apps.get_model("activity", "ActivityEvent").objects.using(editor.connection.alias).filter(
        operation="Historical admin entry",
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("activity", "0001_initial"), ("accounts", "0008_user_last_activity_at"),
        ("locations", "0008_agency_rosters_and_capacity"), ("profiles", "0022_trash_retention"),
        ("subscriptions", "0015_bank_paybill_checkout"), ("announcements", "0003_dashboard_notifications"),
        ("admin", "0003_logentry_add_action_flag_choices"),
    ]
    operations = [
        migrations.RunPython(install, uninstall),
        migrations.RunPython(import_history, remove_import),
    ]
