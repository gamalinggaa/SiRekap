"""Context processor global untuk informasi profil aktif, mode tampilan, dan navigasi."""

from .models import get_user_profile

_NAV_SECTION_BY_URL = {
    "dashboard": "overview",
    "riwayat_nilai": "history",
    "statistik": "stats",
    "pengumuman": "announcements",
    "admin_dashboard": "overview",
    "data_mahasiswa": "students",
    "data_kuis": "classes",
    "kelola_nilai": "grades",
    "admin_pengumuman": "announcements",
    "daftar_nilai": "grades",
    "input_nilai": "grades",
    "edit_nilai": "grades",
    "daftar_kuis": "classes",
    "tambah_kuis": "classes",
    "edit_kuis": "classes",
    "impor_nilai_excel": "import",
    "join_class": "join_class",
    "profile": "profile",
    "user_list": "users",
    "user_create": "users",
    "user_edit": "users",
}


def auth_context(request):
    active_mode = "student"
    profile = None

    resolver_match = getattr(request, "resolver_match", None)
    url_name = resolver_match.url_name if resolver_match else ""
    nav_section = _NAV_SECTION_BY_URL.get(url_name, "")

    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        profile = get_user_profile(user)
        if profile.is_admin_panel:
            active_mode = "admin"
        elif profile.is_dual_role:
            active_mode = request.session.get("active_mode", "assistant")
        elif profile.is_asisten_dosen:
            active_mode = "assistant"
        else:
            active_mode = "student"

    return {
        "USER_PROFILE": profile,
        "ACTIVE_MODE": active_mode,
        "NAV_SECTION": nav_section,
        "SIREKAP_TEAM": "OKTO_Kelompok5 — DDP1 A",
    }
