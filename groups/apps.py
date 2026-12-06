from django.apps import AppConfig
from django.db.backends.signals import connection_created


def register_unicode_search(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "FRAME_FOLD", 1, str.casefold, deterministic=True,
        )


class GroupsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "groups"

    def ready(self):
        connection_created.connect(register_unicode_search, dispatch_uid="frame_unicode_search")
