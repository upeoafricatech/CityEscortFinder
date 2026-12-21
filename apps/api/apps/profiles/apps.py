from django.apps import AppConfig


class ProfilesConfig(AppConfig):
    name = "apps.profiles"

    def ready(self):
        from .private_media import register_cleanup

        register_cleanup()
