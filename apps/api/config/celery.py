import os

from celery import Celery
from celery.contrib.django.task import DjangoTask

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


class DirectoryTask(DjangoTask):
    def __call__(self, *args, **kwargs):
        from uuid import uuid4

        from apps.activity.context import audit_context

        with audit_context({"source": "system", "operation": self.name, "request_key": str(uuid4())}):
            return super().__call__(*args, **kwargs)


app = Celery("directory", task_cls=DirectoryTask)
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
