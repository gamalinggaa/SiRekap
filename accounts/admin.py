from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import ClassInviteCode, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = "Informasi Akademik & Peran SiRekap"


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class SiRekapUserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = (
        "username",
        "email",
        "get_full_name",
        "get_npm",
        "get_role",
        "get_angkatan",
        "is_active",
        "is_staff",
    )
    list_filter = ("profile__role", "profile__angkatan", "is_active", "is_staff")
    search_fields = ("username", "first_name", "last_name", "email", "profile__npm")

    @admin.display(description="NPM / NIP", ordering="profile__npm")
    def get_npm(self, obj):
        return getattr(getattr(obj, "profile", None), "npm", None) or "—"

    @admin.display(description="Peran", ordering="profile__role")
    def get_role(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.role_label if profile else "—"

    @admin.display(description="Angkatan", ordering="profile__angkatan")
    def get_angkatan(self, obj):
        return getattr(getattr(obj, "profile", None), "angkatan", None) or "—"


@admin.register(ClassInviteCode)
class ClassInviteCodeAdmin(admin.ModelAdmin):
    list_display = ("kelas", "join_code", "assistant_invite_code")
    search_fields = ("kelas__nama_kelas", "kelas__mata_kuliah__kode", "join_code")
