"""Perintah idempoten untuk mengisi akun demo, kelas, kode gabung, dan contoh nilai awal."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import ClassInviteCode, UserProfile, get_user_profile
from grades.models import Kelas, Mahasiswa, MataKuliah, NilaiQuiz, Quiz


class Command(BaseCommand):
    help = "Mengisi database lokal dengan akun demo fiktif untuk autentikasi dan kelas SiRekap."

    @transaction.atomic
    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "first_name": "Admin",
                "last_name": "SiRekap",
                "email": "admin@sirekap.ui.ac.id",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("admin123")
            admin_user.save()
        admin_prof = get_user_profile(admin_user)
        admin_prof.role = UserProfile.Role.ASISTEN_DOSEN
        admin_prof.bio = "Administrator sistem SiRekap Fasilkom UI."
        admin_prof.save()

        asdos_a = self._upsert_user(
            username="asdos_ddp1a",
            first_name="Fajar",
            last_name="Pratama",
            npm="2306123456",
            email="fajar.pratama@ui.ac.id",
            role=UserProfile.Role.ASISTEN_DOSEN,
            bio="Asisten Dosen DDP1-A.",
        )
        asdos_b = self._upsert_user(
            username="asdos_ddp1b",
            first_name="Nadia",
            last_name="Putri",
            npm="2306654321",
            email="nadia.putri@ui.ac.id",
            role=UserProfile.Role.ASISTEN_DOSEN,
            bio="Asisten Dosen DDP1-B.",
        )

        dimas = self._upsert_user(
            username="dimas.wicaksono",
            first_name="Dimas",
            last_name="Wicaksono",
            npm="2606100001",
            email="dimas.wicaksono@ui.ac.id",
            role=UserProfile.Role.MAHASISWA,
            bio="Mahasiswa DDP1-A.",
        )
        sekar = self._upsert_user(
            username="sekar.ayu",
            first_name="Sekar Ayu",
            last_name="Larasati",
            npm="2606100002",
            email="sekar.ayu@ui.ac.id",
            role=UserProfile.Role.MAHASISWA,
            bio="Mahasiswa DDP1-A.",
        )
        rizky = self._upsert_user(
            username="rizky.firmansyah",
            first_name="Rizky",
            last_name="Firmansyah",
            npm="2606100003",
            email="rizky.firmansyah@ui.ac.id",
            role=UserProfile.Role.MAHASISWA,
            bio="Mahasiswa DDP1-B.",
        )

        mk_ddp1, _ = MataKuliah.objects.get_or_create(
            kode="CSGE601020",
            defaults={"nama": "Dasar-Dasar Pemrograman 1"},
        )
        mk_basdat, _ = MataKuliah.objects.get_or_create(
            kode="CSGE602070",
            defaults={"nama": "Basis Data"},
        )

        kelas_a, _ = Kelas.objects.get_or_create(mata_kuliah=mk_ddp1, nama_kelas="DDP1-A")
        kelas_a.asdos.set([asdos_a])
        self._set_invite_code(kelas_a, "DDP1A-2026", "ASDOS-DDP1A-2026")

        kelas_b, _ = Kelas.objects.get_or_create(mata_kuliah=mk_ddp1, nama_kelas="DDP1-B")
        kelas_b.asdos.set([asdos_b])
        self._set_invite_code(kelas_b, "DDP1B-2026", "ASDOS-DDP1B-2026")

        kelas_basdat, _ = Kelas.objects.get_or_create(mata_kuliah=mk_basdat, nama_kelas="Basdat-A")
        kelas_basdat.asdos.set([asdos_b])
        self._set_invite_code(kelas_basdat, "BASDATA-2026", "ASDOS-BASDATA-2026")

        # Tautkan mahasiswa & contoh asisten tingkat atas (dual-role)
        m_dimas, _ = Mahasiswa.objects.update_or_create(
            npm="2606100001",
            defaults={"nama": "Dimas Wicaksono", "kelas": kelas_a, "user": dimas},
        )
        m_sekar, _ = Mahasiswa.objects.update_or_create(
            npm="2606100002",
            defaults={"nama": "Sekar Ayu Larasati", "kelas": kelas_a, "user": sekar},
        )
        Mahasiswa.objects.update_or_create(
            npm="2606100003",
            defaults={"nama": "Rizky Firmansyah", "kelas": kelas_b, "user": rizky},
        )
        Mahasiswa.objects.update_or_create(
            npm="2306123456",
            defaults={"nama": "Fajar Pratama", "kelas": kelas_basdat, "user": asdos_a},
        )
        # Mahasiswa pra-registrasi (belum punya akun) untuk uji auto-link saat daftar
        Mahasiswa.objects.get_or_create(
            npm="2606100099",
            defaults={"nama": "Salsabila Rahma", "kelas": kelas_a, "user": None},
        )

        q1, _ = Quiz.objects.get_or_create(
            kelas=kelas_a,
            tipe="QUIZ",
            judul="Quiz 1 - Variabel & Ekspresi",
            defaults={"tanggal": date(2026, 9, 10)},
        )
        NilaiQuiz.objects.get_or_create(
            mahasiswa=m_dimas,
            quiz=q1,
            defaults={"nilai": Decimal("88.00"), "catatan_appeal": "Sangat baik."},
        )
        NilaiQuiz.objects.get_or_create(
            mahasiswa=m_sekar,
            quiz=q1,
            defaults={"nilai": Decimal("91.50"), "catatan_appeal": ""},
        )

        self.stdout.write(self.style.SUCCESS("Data demo autentikasi SiRekap berhasil dibuat!"))
        self.stdout.write("Akun demo (sandi: sirekap123):")
        self.stdout.write("  - Mahasiswa : dimas.wicaksono (2606100001), sekar.ayu (2606100002), rizky.firmansyah (2606100003)")
        self.stdout.write("  - Asisten   : asdos_ddp1a (Dual-role: Asdos DDP1-A & Mhs Basdat-A), asdos_ddp1b")
        self.stdout.write("  - Admin     : admin (sandi: admin123)")
        self.stdout.write("  - NPM Roster belum terdaftar (untuk uji auto-link saat daftar): 2606100099")

    def _upsert_user(
        self,
        *,
        username: str,
        first_name: str,
        last_name: str,
        npm: str,
        email: str,
        role: str,
        bio: str,
    ) -> User:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
            },
        )
        if created:
            user.set_password("sirekap123")
            user.save()
        prof = get_user_profile(user)
        prof.role = role
        prof.npm = npm
        prof.bio = bio
        prof.save()
        return user

    def _set_invite_code(self, kelas: Kelas, join_code: str, assistant_code: str) -> None:
        invite, _ = ClassInviteCode.objects.get_or_create(kelas=kelas)
        if invite.join_code != join_code or invite.assistant_invite_code != assistant_code:
            invite.join_code = join_code
            invite.assistant_invite_code = assistant_code
            invite.save()
