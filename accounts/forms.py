"""Form autentikasi, registrasi, gabung kelas, profil, reset sandi, dan manajemen pengguna."""

import re

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator
from django.db import transaction

from grades.models import Kelas, Mahasiswa

from .models import ClassInviteCode, UserProfile, get_user_profile, link_existing_mahasiswa, npm_validator

username_validator = RegexValidator(
    regex=r"^[a-zA-Z0-9._-]{3,40}$",
    message="Username hanya boleh berisi huruf, angka, titik (.), garis bawah (_), atau tanda hubung (-) (3–40 karakter).",
)


class LoginForm(forms.Form):
    """Form login menggunakan NPM, Username, atau Email + Kata Sandi."""

    identifier = forms.CharField(
        label="NPM, Username, atau Email",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: 2606123456 atau budi.santoso…",
                "autocomplete": "username",
                "spellcheck": "false",
            }
        ),
    )
    password = forms.CharField(
        label="Kata Sandi",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Masukkan kata sandi…",
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user_cache = None

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get("identifier") or "").strip()
        password = cleaned.get("password") or ""

        if identifier and password:
            username_to_auth = identifier
            if "@" in identifier:
                matched = User.objects.filter(email__iexact=identifier).first()
                if matched:
                    username_to_auth = matched.username
            elif identifier.isdigit():
                matched_prof = UserProfile.objects.filter(npm=identifier).select_related("user").first()
                if matched_prof:
                    username_to_auth = matched_prof.user.username
                else:
                    matched_mhs = Mahasiswa.objects.filter(npm=identifier, user__isnull=False).select_related("user").first()
                    if matched_mhs:
                        username_to_auth = matched_mhs.user.username

            user = authenticate(self.request, username=username_to_auth, password=password)
            if user is None:
                raise forms.ValidationError(
                    "NPM/username/email atau kata sandi tidak cocok. Periksa kembali lalu coba lagi."
                )
            if not user.is_active:
                raise forms.ValidationError(
                    "Akun Anda sedang dinonaktifkan. Hubungi administrator."
                )
            self.user_cache = user

        return cleaned

    def get_user(self):
        return self.user_cache


class RegisterForm(forms.Form):
    """
    Form pendaftaran dua jalur peran terverifikasi:
    - Mahasiswa: wajib NPM (10 digit) dan opsional kode kelas / tautan otomatis ke data kelas.
    - Asisten Dosen: wajib Kode Verifikasi Asisten yang sah agar peran tetap terjaga.
    """

    ACCOUNT_TYPE_CHOICES = [
        (UserProfile.Role.MAHASISWA, "Mahasiswa"),
        (UserProfile.Role.ASISTEN_DOSEN, "Asisten Dosen"),
    ]
    PROGRAM_CHOICES = [
        ("Ilmu Komputer", "Ilmu Komputer"),
        ("Sistem Informasi", "Sistem Informasi"),
        ("Ilmu Komputer (KKI)", "Ilmu Komputer (KKI)"),
    ]

    account_type = forms.ChoiceField(
        label="Daftar Sebagai",
        choices=ACCOUNT_TYPE_CHOICES,
        initial=UserProfile.Role.MAHASISWA,
        widget=forms.HiddenInput(),
    )
    full_name = forms.CharField(
        label="Nama Lengkap",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: Budi Santoso…",
                "autocomplete": "name",
            }
        ),
    )
    npm = forms.CharField(
        label="NPM / NIP",
        max_length=20,
        validators=[npm_validator],
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: 2606123456…",
                "inputmode": "numeric",
            }
        ),
    )
    username = forms.CharField(
        label="Username",
        max_length=40,
        validators=[username_validator],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: budi.santoso…",
                "autocomplete": "username",
                "spellcheck": "false",
            }
        ),
    )
    email = forms.EmailField(
        label="Email UI / Aktif",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "nama@ui.ac.id…",
                "autocomplete": "email",
                "spellcheck": "false",
            }
        ),
    )
    program_studi = forms.ChoiceField(
        label="Program Studi",
        choices=PROGRAM_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    class_code = forms.CharField(
        label="Kode Kelas (Opsional)",
        max_length=32,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: DDP1A-2026 (bisa diisi nanti)…",
                "spellcheck": "false",
            }
        ),
    )
    invite_code = forms.CharField(
        label="Kode Verifikasi Asisten Dosen",
        max_length=32,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Masukkan kode undangan dari Admin/Dosen…",
                "spellcheck": "false",
            }
        ),
    )
    password1 = forms.CharField(
        label="Kata Sandi",
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Minimal 8 karakter…",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Konfirmasi Kata Sandi",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ulangi kata sandi…",
                "autocomplete": "new-password",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.matched_student_class: Kelas | None = None
        self.matched_assistant_class: Kelas | None = None

    def clean_username(self):
        val = self.cleaned_data["username"].strip().lower()
        if User.objects.filter(username__iexact=val).exists():
            raise forms.ValidationError("Username ini sudah digunakan. Pilih username lain.")
        return val

    def clean_email(self):
        val = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=val).exists():
            raise forms.ValidationError("Email ini sudah terdaftar. Silakan masuk dengan akun Anda.")
        return val

    def clean_npm(self):
        val = self.cleaned_data["npm"].strip()
        if UserProfile.objects.filter(npm=val).exists():
            raise forms.ValidationError("NPM/NIP ini sudah terdaftar pada akun lain.")
        return val

    def clean(self):
        cleaned = super().clean()
        account_type = cleaned.get("account_type") or UserProfile.Role.MAHASISWA
        npm = (cleaned.get("npm") or "").strip()
        pw1 = cleaned.get("password1")
        pw2 = cleaned.get("password2")

        if account_type == UserProfile.Role.MAHASISWA and npm and not re.match(r"^[0-9]{10}$", npm):
            self.add_error("npm", "NPM mahasiswa UI harus terdiri dari 10 digit angka.")

        if pw1 and pw2 and pw1 != pw2:
            self.add_error("password2", "Konfirmasi kata sandi tidak sama.")
        elif pw1:
            validate_password(pw1)

        if account_type == UserProfile.Role.ASISTEN_DOSEN:
            code = (cleaned.get("invite_code") or "").strip().upper()
            if not code:
                self.add_error(
                    "invite_code",
                    "Kode verifikasi asisten dosen wajib diisi agar peran dapat diverifikasi.",
                )
            else:
                invite = ClassInviteCode.objects.filter(assistant_invite_code__iexact=code).select_related("kelas").first()
                if invite is None:
                    self.add_error(
                        "invite_code",
                        "Kode verifikasi asisten tidak valid. Minta kode resmi dari Admin atau Dosen pengampu.",
                    )
                else:
                    self.matched_assistant_class = invite.kelas
        else:
            join_code = (cleaned.get("class_code") or "").strip().upper()
            if join_code:
                invite = ClassInviteCode.objects.filter(join_code__iexact=join_code).select_related("kelas").first()
                if invite is None:
                    self.add_error(
                        "class_code",
                        "Kode kelas tidak ditemukan. Periksa kembali atau kosongkan untuk gabung nanti.",
                    )
                else:
                    self.matched_student_class = invite.kelas

        return cleaned

    @transaction.atomic
    def save(self) -> User:
        account_type = self.cleaned_data["account_type"]
        assigned_role = (
            UserProfile.Role.ASISTEN_DOSEN
            if (account_type == UserProfile.Role.ASISTEN_DOSEN and self.matched_assistant_class is not None)
            else UserProfile.Role.MAHASISWA
        )

        full_name = self.cleaned_data["full_name"].strip()
        parts = full_name.split()
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password1"],
            first_name=first_name,
            last_name=last_name,
            is_staff=False,
            is_superuser=False,
        )

        profile = get_user_profile(user)
        profile.role = assigned_role
        profile.npm = self.cleaned_data["npm"]
        profile.program_studi = self.cleaned_data["program_studi"]
        profile.fakultas = "Fakultas Ilmu Komputer"
        profile.save()

        if assigned_role == UserProfile.Role.ASISTEN_DOSEN and self.matched_assistant_class is not None:
            self.matched_assistant_class.asdos.add(user)
        elif assigned_role == UserProfile.Role.MAHASISWA:
            linked = link_existing_mahasiswa(user, profile)
            if linked is None and self.matched_student_class is not None:
                Mahasiswa.objects.create(
                    user=user,
                    npm=profile.npm[:10],
                    nama=full_name,
                    kelas=self.matched_student_class,
                )

        return user


class JoinClassForm(forms.Form):
    """Form bergabung ke kelas dengan memasukkan kode gabung mahasiswa atau asisten."""

    code = forms.CharField(
        label="Kode Kelas",
        max_length=32,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: DDP1A-2026…",
                "spellcheck": "false",
            }
        ),
    )


class ProfileUpdateForm(forms.Form):
    """Form pembaruan profil dengan daftar kolom yang aman (peran & NPM tetap terkunci)."""

    first_name = forms.CharField(
        label="Nama Depan",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        label="Nama Belakang",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"class": "form-control", "spellcheck": "false"}),
    )
    program_studi = forms.CharField(
        label="Program Studi",
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    bio = forms.CharField(
        label="Catatan Profil",
        max_length=300,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Tulis informasi singkat (opsional)…",
            }
        ),
    )

    def __init__(self, *args, user=None, profile=None, **kwargs):
        self.user = user
        self.profile = profile or (get_user_profile(user) if user else None)
        if user is not None and "initial" not in kwargs:
            kwargs["initial"] = {
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
                "program_studi": self.profile.program_studi if self.profile else "",
                "bio": self.profile.bio if self.profile else "",
            }
        super().__init__(*args, **kwargs)

    def clean_email(self):
        val = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=val)
        if self.user is not None:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("Email ini sudah digunakan oleh akun lain.")
        return val

    def save(self):
        self.user.first_name = self.cleaned_data["first_name"].strip()
        self.user.last_name = self.cleaned_data["last_name"].strip()
        self.user.email = self.cleaned_data["email"]
        self.user.save(update_fields=["first_name", "last_name", "email"])

        self.profile.program_studi = self.cleaned_data["program_studi"].strip() or "Ilmu Komputer"
        self.profile.bio = self.cleaned_data["bio"].strip()
        self.profile.save(update_fields=["program_studi", "bio"])
        return self.user


class StyledPasswordChangeForm(PasswordChangeForm):
    """Form ubah kata sandi dari halaman Profil Saya."""

    old_password = forms.CharField(
        label="Kata Sandi Saat Ini",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "current-password",
                "placeholder": "Masukkan kata sandi saat ini…",
            }
        ),
    )
    new_password1 = forms.CharField(
        label="Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Minimal 8 karakter…",
            }
        ),
    )
    new_password2 = forms.CharField(
        label="Konfirmasi Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Ulangi kata sandi baru…",
            }
        ),
    )


class StyledPasswordResetForm(PasswordResetForm):
    """Form permintaan tautan reset kata sandi."""

    email = forms.EmailField(
        label="Alamat Email Terdaftar",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "autocomplete": "email",
                "placeholder": "Contoh: budi.santoso@ui.ac.id…",
                "spellcheck": "false",
            }
        ),
    )


class StyledSetPasswordForm(SetPasswordForm):
    """Form penetapan kata sandi baru setelah membuka tautan reset yang valid."""

    new_password1 = forms.CharField(
        label="Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Minimal 8 karakter…",
            }
        ),
    )
    new_password2 = forms.CharField(
        label="Konfirmasi Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Ulangi kata sandi baru…",
            }
        ),
    )


class AdminUserForm(forms.Form):
    """Form manajemen akun, peran, dan penugasan kelas asisten oleh Administrator."""

    PROGRAM_CHOICES = [
        ("Ilmu Komputer", "Ilmu Komputer"),
        ("Sistem Informasi", "Sistem Informasi"),
        ("Ilmu Komputer (KKI)", "Ilmu Komputer (KKI)"),
    ]

    username = forms.CharField(
        label="Username",
        max_length=40,
        validators=[username_validator],
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Contoh: budi.santoso…"}),
    )
    first_name = forms.CharField(
        label="Nama Depan",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nama depan…"}),
    )
    last_name = forms.CharField(
        label="Nama Belakang",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nama belakang…"}),
    )
    email = forms.EmailField(
        label="Email",
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "nama@ui.ac.id…"}),
    )
    npm = forms.CharField(
        label="NPM / NIP",
        max_length=20,
        required=False,
        validators=[npm_validator],
        widget=forms.TextInput(attrs={"class": "form-control sr-mono", "placeholder": "Contoh: 2606123456…"}),
    )
    role = forms.ChoiceField(
        label="Peran Utama",
        choices=UserProfile.Role.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    program_studi = forms.ChoiceField(
        label="Program Studi",
        choices=PROGRAM_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    angkatan = forms.IntegerField(
        label="Angkatan",
        required=False,
        min_value=2010,
        max_value=2035,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Otomatis dari NPM"}),
    )
    kelas_diampu = forms.ModelMultipleChoiceField(
        label="Kelas yang Diampu (Asisten Dosen)",
        queryset=Kelas.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )
    is_active = forms.BooleanField(
        label="Akun Aktif",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    is_staff = forms.BooleanField(
        label="Hak Administrator (Staff)",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    password = forms.CharField(
        label="Kata Sandi",
        required=False,
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Minimal 8 karakter (kosongkan saat edit jika tetap)…",
                "autocomplete": "new-password",
            }
        ),
    )

    def __init__(self, *args, instance_user=None, acting_user=None, **kwargs):
        self.instance_user = instance_user
        self.acting_user = acting_user
        if instance_user is not None and "initial" not in kwargs:
            prof = get_user_profile(instance_user)
            kwargs["initial"] = {
                "username": instance_user.username,
                "first_name": instance_user.first_name,
                "last_name": instance_user.last_name,
                "email": instance_user.email,
                "npm": prof.npm or "",
                "role": prof.role,
                "program_studi": prof.program_studi or "Ilmu Komputer",
                "angkatan": prof.angkatan,
                "kelas_diampu": list(instance_user.kelas_diampu.values_list("pk", flat=True)),
                "is_active": instance_user.is_active,
                "is_staff": instance_user.is_staff,
            }
        super().__init__(*args, **kwargs)
        self.fields["kelas_diampu"].queryset = Kelas.objects.select_related("mata_kuliah").order_by(
            "mata_kuliah__kode", "nama_kelas"
        )
        if self.instance_user is None:
            self.fields["password"].required = True

    def clean_username(self):
        val = self.cleaned_data["username"].strip().lower()
        qs = User.objects.filter(username__iexact=val)
        if self.instance_user is not None:
            qs = qs.exclude(pk=self.instance_user.pk)
        if qs.exists():
            raise forms.ValidationError("Username ini sudah digunakan.")
        return val

    def clean_email(self):
        val = (self.cleaned_data.get("email") or "").strip().lower()
        if not val:
            return ""
        qs = User.objects.filter(email__iexact=val)
        if self.instance_user is not None:
            qs = qs.exclude(pk=self.instance_user.pk)
        if qs.exists():
            raise forms.ValidationError("Email ini sudah terdaftar pada akun lain.")
        return val

    def clean_npm(self):
        val = (self.cleaned_data.get("npm") or "").strip()
        if not val:
            return None
        qs = UserProfile.objects.filter(npm=val)
        if self.instance_user is not None:
            qs = qs.exclude(user=self.instance_user)
        if qs.exists():
            raise forms.ValidationError("NPM/NIP ini sudah terdaftar pada akun lain.")
        return val

    def clean(self):
        cleaned = super().clean()
        if self.instance_user is not None and self.acting_user is not None and self.instance_user.pk == self.acting_user.pk:
            if not cleaned.get("is_active", True):
                self.add_error("is_active", "Anda tidak dapat menonaktifkan akun Anda sendiri.")
            if not cleaned.get("is_staff", False):
                self.add_error("is_staff", "Anda tidak dapat mencabut hak administrator akun Anda sendiri.")
        return cleaned

    @transaction.atomic
    def save(self) -> User:
        is_new = self.instance_user is None
        user = self.instance_user or User()
        user.username = self.cleaned_data["username"]
        user.first_name = self.cleaned_data["first_name"].strip()
        user.last_name = (self.cleaned_data.get("last_name") or "").strip()
        user.email = self.cleaned_data.get("email") or ""
        user.is_active = bool(self.cleaned_data.get("is_active", True))
        user.is_staff = bool(self.cleaned_data.get("is_staff", False))

        raw_password = self.cleaned_data.get("password")
        if raw_password:
            user.set_password(raw_password)
        elif is_new:
            raise ValueError("Kata sandi wajib diisi untuk akun baru.")
        user.save()

        profile = get_user_profile(user)
        profile.role = self.cleaned_data["role"]
        profile.npm = self.cleaned_data.get("npm")
        profile.program_studi = self.cleaned_data["program_studi"]
        profile.angkatan = self.cleaned_data.get("angkatan")
        profile.save()

        selected_classes = list(self.cleaned_data.get("kelas_diampu") or [])
        if profile.role == UserProfile.Role.ASISTEN_DOSEN or user.is_staff:
            user.kelas_diampu.set(selected_classes)
            if selected_classes:
                from grades.models import Mahasiswa
                Mahasiswa.objects.filter(user=user, kelas__in=selected_classes).update(user=None)
        else:
            user.kelas_diampu.clear()

        if profile.role in {UserProfile.Role.MAHASISWA, UserProfile.Role.ASISTEN_DOSEN}:
            link_existing_mahasiswa(user, profile)

        return user
