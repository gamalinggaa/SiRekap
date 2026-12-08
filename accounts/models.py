"""Model profil pengguna, kontrol peran RBAC, dan kode undangan kelas untuk SiRekap."""

import re
import secrets

from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.db import models

npm_validator = RegexValidator(
    regex=r"^[0-9]{8,20}$",
    message="NPM/NIP harus terdiri dari 8 hingga 20 digit angka.",
)


class UserProfile(models.Model):
    """Profil akademik yang melengkapi django.contrib.auth.models.User dengan peran RBAC."""

    class Role(models.TextChoices):
        MAHASISWA = "mahasiswa", "Mahasiswa"
        ASISTEN_DOSEN = "asisten_dosen", "Asisten Dosen"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Akun Pengguna",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MAHASISWA,
        db_index=True,
        verbose_name="Peran Pengguna",
    )
    npm = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        validators=[npm_validator],
        verbose_name="NPM / NIP",
    )
    fakultas = models.CharField(
        max_length=120,
        blank=True,
        default="Fakultas Ilmu Komputer",
        verbose_name="Fakultas",
    )
    program_studi = models.CharField(
        max_length=120,
        blank=True,
        default="Ilmu Komputer",
        verbose_name="Program Studi",
    )
    angkatan = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Angkatan",
    )
    bio = models.TextField(
        max_length=300,
        blank=True,
        verbose_name="Catatan Profil",
    )

    class Meta:
        verbose_name = "Profil Pengguna"
        verbose_name_plural = "Profil Pengguna"
        ordering = ["role", "user__first_name", "user__username"]

    @staticmethod
    def infer_angkatan_from_npm(npm: str | None) -> int | None:
        """Menentukan tahun angkatan UI dari dua digit awal NPM (mis. 2406... -> 2024)."""
        if not npm:
            return None
        cleaned = str(npm).strip()
        if len(cleaned) >= 8 and cleaned[:2].isdigit():
            year = 2000 + int(cleaned[:2])
            if 2010 <= year <= 2035:
                return year
        return None

    def save(self, *args, **kwargs):
        if self.npm is not None:
            cleaned = self.npm.strip()
            self.npm = cleaned if cleaned else None
        if not self.angkatan and self.npm:
            self.angkatan = self.infer_angkatan_from_npm(self.npm)
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        full = self.user.get_full_name().strip()
        return full if full else self.user.username

    @property
    def is_admin_panel(self) -> bool:
        return bool(self.user.is_staff or self.user.is_superuser)

    @property
    def is_asisten_dosen(self) -> bool:
        if self.role == self.Role.ASISTEN_DOSEN:
            return True
        if self.user_id and self.user.kelas_diampu.exists():
            return True
        return False

    @property
    def has_assistant_access(self) -> bool:
        return self.is_asisten_dosen or self.is_admin_panel

    @property
    def is_mahasiswa(self) -> bool:
        return self.role == self.Role.MAHASISWA and not self.is_asisten_dosen

    def _has_student_npm(self) -> bool:
        return bool(self.npm and len(self.npm.strip()) <= 10)

    @property
    def has_student_access(self) -> bool:
        if self.is_admin_panel and not self._has_linked_mahasiswa():
            return False
        if self.role == self.Role.MAHASISWA:
            return True
        return self._has_linked_mahasiswa() or self._has_student_npm()

    def _has_linked_mahasiswa(self) -> bool:
        if not self.user_id:
            return False
        from grades.models import Mahasiswa

        return Mahasiswa.objects.filter(user_id=self.user_id).exists()

    @property
    def is_dual_role(self) -> bool:
        """True bagi asisten dosen ber-NPM mahasiswa agar dapat beralih ke mode mahasiswa kapan saja."""
        return (
            self.role == self.Role.ASISTEN_DOSEN
            and self.has_student_access
            and not self.is_admin_panel
        )

    @property
    def role_label(self) -> str:
        if self.is_admin_panel:
            return "Admin"
        if self.is_asisten_dosen:
            return "Asisten Dosen"
        return "Mahasiswa"

    def __str__(self) -> str:
        npm_part = f" ({self.npm})" if self.npm else ""
        return f"{self.display_name}{npm_part} [{self.role_label}]"


class ClassInviteCode(models.Model):
    """Kode gabung mahasiswa dan kode verifikasi asisten untuk setiap kelas."""

    kelas = models.OneToOneField(
        "grades.Kelas",
        on_delete=models.CASCADE,
        related_name="invite_code",
        verbose_name="Kelas",
    )
    join_code = models.CharField(
        max_length=32,
        unique=True,
        blank=True,
        verbose_name="Kode Gabung Mahasiswa",
    )
    assistant_invite_code = models.CharField(
        max_length=32,
        unique=True,
        blank=True,
        verbose_name="Kode Verifikasi Asisten",
    )

    class Meta:
        verbose_name = "Kode Akses Kelas"
        verbose_name_plural = "Kode Akses Kelas"
        ordering = ["kelas__mata_kuliah__kode", "kelas__nama_kelas"]

    def _generate_unique_code(self, prefix: str = "") -> str:
        base = re.sub(r"[^A-Z0-9]", "", self.kelas.nama_kelas.upper())[:12] or "KELAS"
        while True:
            suffix = secrets.token_hex(2).upper()
            candidate = f"{prefix}{base}-{suffix}" if prefix else f"{base}-{suffix}"
            conflict = ClassInviteCode.objects.filter(
                models.Q(join_code=candidate) | models.Q(assistant_invite_code=candidate)
            )
            if self.pk:
                conflict = conflict.exclude(pk=self.pk)
            if not conflict.exists():
                return candidate

    def save(self, *args, **kwargs):
        if not self.join_code:
            self.join_code = self._generate_unique_code()
        else:
            self.join_code = self.join_code.strip().upper()

        if not self.assistant_invite_code:
            self.assistant_invite_code = self._generate_unique_code(prefix="ASDOS-")
        else:
            self.assistant_invite_code = self.assistant_invite_code.strip().upper()

        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.kelas.nama_kelas} ({self.join_code})"


def get_user_profile(user: User) -> UserProfile:
    """Mengambil atau membuat UserProfile untuk akun User yang diberikan."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def link_existing_mahasiswa(user: User, profile: UserProfile):
    """Menghubungkan data Mahasiswa yang sudah ada berdasarkan NPM jika belum tertaut."""
    if not profile.npm:
        return None
    npm_clean = profile.npm.strip()
    if len(npm_clean) > 10:
        return None

    from grades.models import Mahasiswa

    enrolled_matkul_ids = set(
        Mahasiswa.objects.filter(user=user).values_list("kelas__mata_kuliah_id", flat=True)
    )
    unclaimed_qs = Mahasiswa.objects.filter(
        npm=npm_clean, user__isnull=True
    ).select_related("kelas", "kelas__mata_kuliah")

    first_linked = None
    for mhs in unclaimed_qs:
        if mhs.kelas.asdos.filter(pk=user.pk).exists():
            continue
        if mhs.kelas.mata_kuliah_id in enrolled_matkul_ids:
            continue
        mhs.user = user
        mhs.save(update_fields=["user"])
        enrolled_matkul_ids.add(mhs.kelas.mata_kuliah_id)
        if first_linked is None:
            first_linked = mhs

    if first_linked is not None:
        return first_linked
    return Mahasiswa.objects.filter(user=user).select_related("kelas").first()