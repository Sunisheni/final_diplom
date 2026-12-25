from django.apps import AppConfig


class BackendConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'backend'

    def ready(self):
        # Подключаем сигналы приложения (отправка письма при сбросе пароля)
        import backend.signals  # noqa