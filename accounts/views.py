"""Views autentikasi, registrasi, profil, pengelolaan kelas, manajemen pengguna, dan reset kata sandi."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.db.models import Count, Q, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from grades.models import Kelas, Mahasiswa

from .decorators import admin_required
from .forms import (
    AdminUserForm,
    JoinClassForm,
    LoginForm,
    ProfileUpdateForm,
    RegisterForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from .models import (
    ClassInviteCode,
    UserProfile,
    get_user_profile,
    link_existing_mahasiswa,
)


def _get_safe_redirect_url(request, fallback_name: str = "accounts:home_redirect") -> str:
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return reverse(fallback_name)


@login_required
def home_redirect_view(request):
    """Mengarahkan pengguna terautentikasi ke dashboard sesuai peran atau mode aktif."""
    profile = get_user_profile(request.user)
    if profile.is_admin_panel:
        return redirect("admin_dashboard")
    if profile.is_dual_role:
        if request.session.get("active_mode") == "student":
            return redirect("dashboard")
        return redirect("admin_dashboard")
    if profile.is_asisten_dosen:
        return redirect("admin_dashboard")
    return redirect("dashboard")


def login_view(request):
    """Halaman masuk menggunakan NPM, Username, atau Email + Kata Sandi."""
    if request.user.is_authenticated:
        return redirect("accounts:home_redirect")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        profile = get_user_profile(user)
        newly_linked = link_existing_mahasiswa(user, profile)
        if newly_linked is not None:
            messages.success(
                request,
                f"Data kelas {newly_linked.kelas.nama_kelas} untuk NPM {newly_linked.npm} otomatis terhubung ke akun Anda.",
            )
        return redirect(_get_safe_redirect_url(request))

    demo_accounts = []
    demo_mode = getattr(settings, "DEMO_MODE", settings.DEBUG)
    if demo_mode:
        demo_qs = User.objects.filter(is_active=True).select_related("profile")
        if not settings.DEBUG:
            demo_qs = demo_qs.filter(is_superuser=False, is_staff=False)
        demo_accounts = list(demo_qs.order_by("-is_superuser", "profile__role", "first_name")[:6])

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "next": request.GET.get("next", ""),
            "demo_accounts": demo_accounts,
        },
    )


def register_view(request):
    """Registrasi akun Mahasiswa atau Asisten Dosen dengan verifikasi kode."""
    if request.user.is_authenticated:
        return redirect("accounts:home_redirect")

    requested_tab = request.POST.get("account_type") or request.GET.get("role") or UserProfile.Role.MAHASISWA
    if requested_tab not in {UserProfile.Role.MAHASISWA, UserProfile.Role.ASISTEN_DOSEN}:
        requested_tab = UserProfile.Role.MAHASISWA

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            profile = get_user_profile(user)
            linked = Mahasiswa.objects.filter(user=user).select_related("kelas").first()

            if profile.is_asisten_dosen and form.matched_assistant_class:
                messages.success(
                    request,
                    f"Akun Asisten Dosen berhasil diverifikasi untuk kelas {form.matched_assistant_class.nama_kelas}.",
                )
            elif linked is not None and not form.matched_student_class:
                messages.success(
                    request,
                    f"Akun berhasil dibuat! NPM {profile.npm} otomatis terhubung ke kelas {linked.kelas.nama_kelas}.",
                )
            elif form.matched_student_class:
                messages.success(
                    request,
                    f"Akun Mahasiswa berhasil dibuat dan bergabung ke kelas {form.matched_student_class.nama_kelas}.",
                )
            else:
                messages.success(
                    request,
                    f"Akun berhasil dibuat. Selamat datang di SiRekap, {profile.display_name}!",
                )
            return redirect("accounts:home_redirect")
    else:
        form = RegisterForm(initial={"account_type": requested_tab})

    demo_codes = []
    demo_roster_npm = None
    if getattr(settings, "DEMO_MODE", settings.DEBUG):
        demo_codes = list(
            ClassInviteCode.objects.select_related("kelas")
            .order_by("kelas__mata_kuliah__kode", "kelas__nama_kelas")[:5]
        )
        unclaimed = Mahasiswa.objects.filter(user__isnull=True).order_by("npm").first()
        if unclaimed:
            demo_roster_npm = unclaimed.npm

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "active_tab": requested_tab,
            "demo_codes": demo_codes,
            "demo_roster_npm": demo_roster_npm,
        },
    )


@require_POST
def logout_view(request):
    """Keluar akun secara aman melalui POST bertoken CSRF."""
    logout(request)
    return redirect("accounts:login")


@login_required
def join_class_view(request):
    """Halaman direktori kelas dan gabung kelas menggunakan kode gabung."""
    profile = get_user_profile(request.user)
    if profile.is_admin_panel:
        messages.info(request, "Administrator dapat mengelola seluruh kelas melalui halaman admin atau daftar kelas.")

    if request.method == "POST":
        form = JoinClassForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Masukkan kode kelas yang valid.")
            return redirect("accounts:join_class")

        raw_code = form.cleaned_data["code"].strip().upper()

        # 1. Kode verifikasi asisten — khusus akun Asisten Dosen
        if profile.is_asisten_dosen:
            asst_invite = ClassInviteCode.objects.filter(assistant_invite_code__iexact=raw_code).select_related("kelas").first()
            if asst_invite is not None:
                asst_cls = asst_invite.kelas
                if Mahasiswa.objects.filter(user=request.user, kelas=asst_cls).exists():
                    messages.error(
                        request,
                        f"Anda sudah terdaftar sebagai mahasiswa di kelas {asst_cls.nama_kelas}, sehingga tidak dapat menjadi asisten pada kelas yang sama.",
                    )
                    return redirect("accounts:join_class")
                if asst_cls.asdos.filter(pk=request.user.pk).exists():
                    messages.info(
                        request,
                        f"Anda sudah terdaftar sebagai asisten pada kelas {asst_cls.nama_kelas}.",
                    )
                else:
                    asst_cls.asdos.add(request.user)
                    messages.success(
                        request,
                        f"Berhasil bergabung mengampu kelas {asst_cls.nama_kelas}.",
                    )
                return redirect("grades:daftar_kuis")

        # 2. Kode gabung mahasiswa — tersedia untuk Mahasiswa maupun kating yang mengambil kelas lain
        student_invite = ClassInviteCode.objects.filter(join_code__iexact=raw_code).select_related("kelas").first()
        if student_invite is None:
            if profile.is_asisten_dosen:
                messages.error(
                    request,
                    f"Kode '{raw_code}' tidak ditemukan. Gunakan kode asisten untuk mengampu kelas atau kode mahasiswa untuk mengikuti kelas.",
                )
            else:
                messages.error(
                    request,
                    f"Kode kelas '{raw_code}' tidak ditemukan. Periksa kembali kode dari asisten dosen Anda.",
                )
            return redirect("accounts:join_class")

        target_cls = student_invite.kelas
        if target_cls.asdos.filter(pk=request.user.pk).exists():
            messages.error(
                request,
                f"Anda adalah asisten dosen di kelas {target_cls.nama_kelas} sehingga tidak dapat bergabung sebagai mahasiswa di kelas yang sama.",
            )
            return redirect("accounts:join_class")

        if not profile.npm or len(profile.npm) > 10:
            messages.error(
                request,
                "Akun Anda memerlukan NPM 10 digit untuk bergabung sebagai peserta kelas. Hubungi Administrator untuk memperbarui NPM.",
            )
            return redirect("accounts:join_class")

        if Mahasiswa.objects.filter(user=request.user, kelas=target_cls).exists():
            messages.info(request, f"Anda sudah terdaftar pada kelas {target_cls.nama_kelas}.")
            return redirect("accounts:join_class")

        same_matkul_mhs = (
            Mahasiswa.objects.filter(
                user=request.user,
                kelas__mata_kuliah=target_cls.mata_kuliah,
            )
            .exclude(kelas=target_cls)
            .select_related("kelas")
            .first()
        )
        if same_matkul_mhs is not None:
            messages.error(
                request,
                f"Anda sudah terdaftar di kelas {same_matkul_mhs.kelas.nama_kelas} untuk mata kuliah {target_cls.mata_kuliah.nama}. Keluar dari kelas tersebut terlebih dahulu jika ingin berpindah kelas paralel.",
            )
            return redirect("accounts:join_class")

        unclaimed_mhs = (
            Mahasiswa.objects.filter(npm=profile.npm, kelas=target_cls, user__isnull=True)
            .first()
        )
        if unclaimed_mhs is not None:
            unclaimed_mhs.user = request.user
            unclaimed_mhs.save(update_fields=["user"])
        else:
            Mahasiswa.objects.create(
                user=request.user,
                npm=profile.npm,
                nama=profile.display_name,
                kelas=target_cls,
            )

        messages.success(request, f"Berhasil bergabung ke kelas {target_cls.nama_kelas}.")
        if profile.is_dual_role:
            request.session["active_mode"] = "student"
        return redirect("dashboard")

    query = request.GET.get("q", "").strip()
    classes_qs = (
        Kelas.objects.select_related("mata_kuliah", "invite_code")
        .annotate(student_count=Count("mahasiswa", distinct=True))
        .order_by("mata_kuliah__kode", "nama_kelas")
    )
    if query:
        classes_qs = classes_qs.filter(
            Q(nama_kelas__icontains=query)
            | Q(mata_kuliah__kode__icontains=query)
            | Q(mata_kuliah__nama__icontains=query)
        )

    assisted_ids = set(request.user.kelas_diampu.values_list("id", flat=True))
    enrolled_ids = set(Mahasiswa.objects.filter(user=request.user).values_list("kelas_id", flat=True))

    catalog_rows = []
    for cls in classes_qs:
        if cls.id in assisted_ids:
            relation = "assistant"
        elif cls.id in enrolled_ids:
            relation = "student"
        else:
            relation = "available"
        catalog_rows.append({"kelas": cls, "relation": relation})

    demo_codes = []
    if getattr(settings, "DEMO_MODE", settings.DEBUG):
        demo_codes = list(
            ClassInviteCode.objects.select_related("kelas")
            .order_by("kelas__mata_kuliah__kode", "kelas__nama_kelas")[:5]
        )

    return render(
        request,
        "accounts/join_class.html",
        {
            "form": JoinClassForm(),
            "catalog_rows": catalog_rows,
            "query": query,
            "demo_codes": demo_codes,
        },
    )


@login_required
@require_POST
def leave_class_view(request, kelas_id: int):
    """Mengeluarkan tautan mahasiswa dari kelas dengan tetap mempertahankan riwayat nilai."""
    kelas = get_object_or_404(Kelas, pk=kelas_id)
    next_target = request.POST.get("next", "join_class")
    redirect_name = "accounts:profile" if next_target == "profile" else "accounts:join_class"

    mhs = Mahasiswa.objects.filter(user=request.user, kelas=kelas).first()
    if mhs is None:
        messages.warning(request, f"Anda tidak terdaftar sebagai peserta pada kelas {kelas.nama_kelas}.")
        return redirect(redirect_name)

    mhs.user = None
    mhs.save(update_fields=["user"])

    profile = get_user_profile(request.user)
    if profile.is_asisten_dosen and not profile.has_student_access:
        request.session["active_mode"] = "assistant"

    messages.info(
        request,
        f"Anda telah keluar dari kelas {kelas.nama_kelas}. Data nilai yang sudah tercatat tetap aman dan Anda dapat bergabung kembali dengan kode kelas.",
    )
    return redirect(redirect_name)


@login_required
def switch_mode_view(request, mode: str):
    """Mengganti mode kerja aktif bagi asisten yang juga terdaftar sebagai mahasiswa."""
    profile = get_user_profile(request.user)
    if mode == "student" and profile.has_student_access:
        request.session["active_mode"] = "student"
        return redirect("dashboard")
    if mode == "assistant" and profile.has_assistant_access:
        request.session["active_mode"] = "assistant"
        return redirect("admin_dashboard")
    return redirect("accounts:home_redirect")


@login_required
def profile_view(request):
    """Menampilkan dan memperbarui profil serta kata sandi pengguna yang sedang login."""
    profile = get_user_profile(request.user)
    action = request.POST.get("action", "update_profile") if request.method == "POST" else ""

    if request.method == "POST" and action == "change_password":
        form = ProfileUpdateForm(user=request.user, profile=profile)
        password_form = StyledPasswordChangeForm(user=request.user, data=request.POST)
        if password_form.is_valid():
            updated_user = password_form.save()
            update_session_auth_hash(request, updated_user)
            messages.success(request, "Kata sandi Anda berhasil diperbarui.")
            return redirect("accounts:profile")
    else:
        form = ProfileUpdateForm(request.POST or None, user=request.user, profile=profile)
        password_form = StyledPasswordChangeForm(user=request.user)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, "Profil Anda berhasil diperbarui.")
            return redirect("accounts:profile")

    assisted_classes = (
        request.user.kelas_diampu.select_related("mata_kuliah").order_by("mata_kuliah__kode", "nama_kelas")
        if profile.has_assistant_access
        else []
    )
    enrolled_records = list(
        Mahasiswa.objects.filter(user=request.user).select_related("kelas__mata_kuliah")
    )

    is_admin_mode = (
        profile.is_admin_panel
        or (profile.is_dual_role and request.session.get("active_mode") != "student")
        or (profile.is_asisten_dosen and not profile.is_dual_role)
    )
    base_template = "dashboard/admin_base.html" if is_admin_mode else "dashboard/base.html"

    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile,
            "form": form,
            "password_form": password_form,
            "assisted_classes": assisted_classes,
            "enrolled_records": enrolled_records,
            "base_template": base_template,
        },
    )


@admin_required
def user_list_view(request):
    """Daftar, pencarian, dan filter akun pengguna untuk manajemen peran oleh Administrator."""
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "").strip()
    status_filter = request.GET.get("status", "").strip()

    users_qs = (
        User.objects.select_related("profile")
        .prefetch_related("kelas_diampu")
        .order_by("-is_staff", "profile__role", "first_name", "username")
    )

    if query:
        users_qs = users_qs.annotate(
            full_name=Concat("first_name", Value(" "), "last_name")
        ).filter(
            Q(username__icontains=query)
            | Q(full_name__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(profile__npm__icontains=query)
        )

    if role_filter == "admin":
        users_qs = users_qs.filter(Q(is_staff=True) | Q(is_superuser=True))
    elif role_filter in {UserProfile.Role.MAHASISWA, UserProfile.Role.ASISTEN_DOSEN}:
        users_qs = users_qs.filter(profile__role=role_filter, is_staff=False, is_superuser=False)

    if status_filter == "active":
        users_qs = users_qs.filter(is_active=True)
    elif status_filter == "inactive":
        users_qs = users_qs.filter(is_active=False)

    return render(
        request,
        "accounts/user_list.html",
        {
            "users_list": users_qs,
            "query": query,
            "role_filter": role_filter,
            "status_filter": status_filter,
        },
    )


@admin_required
def user_create_view(request):
    """Pembuatan akun pengguna baru dan penugasan peran oleh Administrator."""
    form = AdminUserForm(request.POST or None, acting_user=request.user)
    if request.method == "POST" and form.is_valid():
        created = form.save()
        prof = get_user_profile(created)
        messages.success(request, f"Pengguna '{prof.display_name}' ({prof.role_label}) berhasil ditambahkan.")
        return redirect("accounts:user_list")

    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "is_edit": False},
    )


@admin_required
def user_edit_view(request, user_id: int):
    """Pengubahan data akun, peran, dan kelas yang diampu oleh Administrator."""
    target_user = get_object_or_404(User, pk=user_id)
    form = AdminUserForm(request.POST or None, instance_user=target_user, acting_user=request.user)
    if request.method == "POST" and form.is_valid():
        updated = form.save()
        prof = get_user_profile(updated)
        messages.success(request, f"Data dan peran pengguna '{prof.display_name}' berhasil diperbarui.")
        return redirect("accounts:user_list")

    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "is_edit": True, "target_user": target_user},
    )


@admin_required
@require_POST
def user_toggle_active_view(request, user_id: int):
    """Mengaktifkan atau menonaktifkan akun pengguna lain dengan perlindungan akun sendiri."""
    target_user = get_object_or_404(User, pk=user_id)
    if target_user.pk == request.user.pk:
        messages.error(request, "Anda tidak dapat menonaktifkan akun Anda sendiri.")
        return redirect("accounts:user_list")

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=["is_active"])
    status_label = "diaktifkan" if target_user.is_active else "dinonaktifkan"
    messages.success(request, f"Akun '{target_user.username}' berhasil {status_label}.")
    return redirect("accounts:user_list")


class SiRekapPasswordResetView(PasswordResetView):
    """Permintaan tautan reset kata sandi berbasis token kriptografis Django."""

    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")

    def form_valid(self, form):
        response = super().form_valid(form)
        if settings.DEBUG and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
            email = (form.cleaned_data.get("email") or "").strip()
            matched_user = User.objects.filter(email__iexact=email, is_active=True).first()
            if matched_user is not None:
                uid = urlsafe_base64_encode(force_bytes(matched_user.pk))
                token = default_token_generator.make_token(matched_user)
                self.request.session["dev_password_reset_url"] = reverse(
                    "accounts:password_reset_confirm",
                    kwargs={"uidb64": uid, "token": token},
                )
            else:
                self.request.session.pop("dev_password_reset_url", None)
        return response


class SiRekapPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["dev_reset_url"] = (
            self.request.session.pop("dev_password_reset_url", None) if settings.DEBUG else None
        )
        return ctx


class SiRekapPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class SiRekapPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"
