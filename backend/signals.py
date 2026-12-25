from django.core.mail import send_mail
from django.dispatch import receiver
from django_rest_passwordreset.signals import reset_password_token_created


@receiver(reset_password_token_created)
def password_reset_token_created(sender, instance, reset_password_token, *args, **kwargs):
    """Отправляем письмо с токеном сброса пароля."""
    send_mail(
        'Сброс пароля',
        f'Ваш токен для сброса пароля: {reset_password_token.key}',
        'noreply@retail.local',
        [reset_password_token.user.email],
        fail_silently=True,
    )