from django.apps import AppConfig


class PhiaConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'phia'
def ready(self):
    import phia.signals