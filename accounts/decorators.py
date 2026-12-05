"""Dekorator pembatasan hak akses berbasis peran (RBAC) di sisi server."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import get_user_profile


def role_required(*allowed_roles):
    """Memastikan pengguna terautentikasi memiliki salah satu peran yang diizinkan."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            profile = get_user_profile(request.user)
            if profile.role not in allowed_roles and not profile.is_admin_panel:
                raise PermissionDenied(
                    "Anda tidak memiliki hak akses untuk membuka halaman ini."
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def mahasiswa_required(view_func):
    """Membatasi akses untuk Mahasiswa dan asisten yang juga terdaftar sebagai mahasiswa."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        profile = get_user_profile(request.user)
        if not profile.has_student_access:
            raise PermissionDenied(
                "Anda tidak memiliki hak akses untuk membuka halaman mahasiswa ini."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def asisten_required(view_func):
    """Membatasi akses khusus untuk Asisten Dosen atau Administrator."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        profile = get_user_profile(request.user)
        if not profile.has_assistant_access:
            raise PermissionDenied(
                "Halaman ini khusus untuk Asisten Dosen."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def admin_required(view_func):
    """Membatasi akses khusus untuk Administrator SiRekap."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied(
                "Halaman ini khusus untuk Administrator SiRekap."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped
