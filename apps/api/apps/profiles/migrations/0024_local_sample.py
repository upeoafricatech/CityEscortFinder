from importlib import import_module

from django.db import migrations, models


def refresh(apps, editor):
    class Table:
        def get_models(self, **kwargs):
            return [apps.get_model("profiles", "Profile")]

    audit = import_module("apps.activity.migrations.0002_record_changes")
    audit.uninstall(Table(), editor)
    audit.install(Table(), editor)


class Migration(migrations.Migration):
    # SQLite rebuilds the table for a unique field. Cross-table audit triggers
    # refer to its original name during the temporary rename.
    def _run(self, operation, state, editor, collect_sql):
        if editor.connection.vendor != "sqlite":
            return operation(state, editor, collect_sql)
        with editor.connection.cursor() as cursor:
            previous = cursor.execute("PRAGMA legacy_alter_table").fetchone()[0]
            cursor.execute("PRAGMA legacy_alter_table = ON")
            try:
                return operation(state, editor, collect_sql)
            finally:
                cursor.execute(f"PRAGMA legacy_alter_table = {previous}")

    def apply(self, project_state, schema_editor, collect_sql=False):
        return self._run(super().apply, project_state, schema_editor, collect_sql)

    def unapply(self, project_state, schema_editor, collect_sql=False):
        return self._run(super().unapply, project_state, schema_editor, collect_sql)


    dependencies = [
        ('profiles', '0023_listing_edit'),
    ]

    operations = [
        migrations.RunPython(migrations.RunPython.noop, refresh),
        migrations.AddField(
            model_name='profile',
            name='local_sample',
            field=models.SlugField(editable=False, max_length=40, null=True, unique=True),
        ),
        migrations.RunPython(refresh, migrations.RunPython.noop),
    ]
