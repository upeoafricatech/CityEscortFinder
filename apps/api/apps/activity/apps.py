from django.apps import AppConfig
from django.db.backends.signals import connection_created


class ActivityConfig(AppConfig):
    name = "apps.activity"

    def ready(self):
        from .context import prepare_sqlite

        connection_created.connect(prepare_sqlite, dispatch_uid="activity.sqlite_context")
