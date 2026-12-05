from django.apps import AppConfig
from django.db.models.signals import post_save


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Autentikasi & Pengguna"

    def ready(self):
        from django.contrib.auth.models import User

        post_save.connect(_ensure_user_profile, sender=User, dispatch_uid="accounts.ensure_user_profile")
        post_save.connect(_ensure_kelas_invite_code, sender="grades.Kelas", dispatch_uid="accounts.ensure_kelas_invite_code")


def _ensure_user_profile(sender, instance, created, **kwargs):
    if kwargs.get("raw"):
        return
    from .models import UserProfile

    UserProfile.objects.get_or_create(user=instance)


def _ensure_kelas_invite_code(sender, instance, created, **kwargs):
    if kwargs.get("raw"):
        return
    from .models import ClassInviteCode

    ClassInviteCode.objects.get_or_create(kelas=instance)
