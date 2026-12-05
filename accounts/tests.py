"""Unit tests untuk modul accounts: autentikasi, registrasi, RBAC, kelas, manajemen user, reset sandi, dan header keamanan."""

from datetime import date
from decimal import Decimal
import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import ClassInviteCode, UserProfile, get_user_profile
from grades.models import Kelas, Mahasiswa, MataKuliah, NilaiQuiz, Quiz


class AccountsModuleTests(TestCase):
    def setUp(self):
        self.mk_ddp = MataKuliah.objects.create(
            kode="CSGE601020",
            nama="Dasar-Dasar Pemrograman 1",
        )
        self.mk_basdat = MataKuliah.objects.create(
            kode="CSGE602070",
            nama="Basis Data",
        )
        self.kelas_ddp = Kelas.objects.create(
            mata_kuliah=self.mk_ddp,
            nama_kelas="DDP1-A",
        )
        self.kelas_basdat = Kelas.objects.create(
            mata_kuliah=self.mk_basdat,
            nama_kelas="Basdat-A",
        )
        self.invite_ddp = ClassInviteCode.objects.get(kelas=self.kelas_ddp)
        self.invite_ddp.join_code = "DDP1A-2026"
        self.invite_ddp.assistant_invite_code = "ASDOS-DDP1A-2026"
        self.invite_ddp.save()

        self.invite_basdat = ClassInviteCode.objects.get(kelas=self.kelas_basdat)
        self.invite_basdat.join_code = "BASDATA-2026"
        self.invite_basdat.assistant_invite_code = "ASDOS-BASDATA-2026"
        self.invite_basdat.save()

        self.admin_user = User.objects.create_user(
            username="admin_sirekap",
            email="admin@ui.ac.id",
            password="Password123!",
            first_name="Admin",
            last_name="SiRekap",
            is_staff=True,
            is_superuser=True,
        )
        self.student = User.objects.create_user(
            username="dimas.wicaksono",
            email="dimas.wicaksono@ui.ac.id",
            password="Password123!",
            first_name="Dimas",
            last_name="Wicaksono",
        )
        self.student_profile = get_user_profile(self.student)
        self.student_profile.role = UserProfile.Role.MAHASISWA
        self.student_profile.npm = "2606100001"
        self.student_profile.save()
        self.student.profile.refresh_from_db()

        self.assistant = User.objects.create_user(
            username="asdos_ddp1a",
            email="fajar.pratama@ui.ac.id",
            password="Password123!",
            first_name="Fajar",
            last_name="Pratama",
        )
        self.assistant_profile = get_user_profile(self.assistant)
        self.assistant_profile.role = UserProfile.Role.ASISTEN_DOSEN
        self.assistant_profile.npm = "2306123456"
        self.assistant_profile.save()
        self.assistant.profile.refresh_from_db()
        self.kelas_ddp.asdos.add(self.assistant)

    def test_login_supports_npm_username_and_email_and_redirects_by_role(self):
        # Login dengan NPM
        resp_npm = self.client.post(
            reverse("accounts:login"),
            {"identifier": "2606100001", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_npm, reverse("dashboard"))
        self.client.post(reverse("accounts:logout"))

        # Login dengan Email
        resp_email = self.client.post(
            reverse("accounts:login"),
            {"identifier": "dimas.wicaksono@ui.ac.id", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_email, reverse("dashboard"))
        self.client.post(reverse("accounts:logout"))

        # Login dengan Username sebagai Asisten Dosen
        resp_asdos = self.client.post(
            reverse("accounts:login"),
            {"identifier": "asdos_ddp1a", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_asdos, reverse("admin_dashboard"))
        self.client.post(reverse("accounts:logout"))

        # Login sebagai Admin
        resp_admin = self.client.post(
            reverse("accounts:login"),
            {"identifier": "admin_sirekap", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_admin, reverse("admin_dashboard"))

    def test_register_mahasiswa_with_optional_class_join_code(self):
        resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": UserProfile.Role.MAHASISWA,
                "full_name": "Bintang Ramadhan",
                "npm": "2606912345",
                "username": "bintang.ramadhan",
                "email": "bintang@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "class_code": "DDP1A-2026",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
                "is_staff": "true",
                "is_superuser": "true",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard"))
        created = User.objects.get(username="bintang.ramadhan")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertEqual(created.profile.role, UserProfile.Role.MAHASISWA)
        self.assertTrue(Mahasiswa.objects.filter(user=created, kelas=self.kelas_ddp, npm="2606912345").exists())

    def test_register_asisten_requires_valid_invite_code(self):
        bad_resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": UserProfile.Role.ASISTEN_DOSEN,
                "full_name": "Penyusup Iseng",
                "npm": "2606999888",
                "username": "penyusup",
                "email": "penyusup@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "invite_code": "KODE-PALSU",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="penyusup").exists())

        ok_resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": UserProfile.Role.ASISTEN_DOSEN,
                "full_name": "Dimas Saputra",
                "npm": "2306987654",
                "username": "dimas.saputra",
                "email": "dimas.saputra@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "invite_code": "ASDOS-DDP1A-2026",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(ok_resp, reverse("admin_dashboard"))
        asdos = User.objects.get(username="dimas.saputra")
        self.assertEqual(asdos.profile.role, UserProfile.Role.ASISTEN_DOSEN)
        self.assertFalse(asdos.is_staff)
        self.assertTrue(self.kelas_ddp.asdos.filter(pk=asdos.pk).exists())

    def test_register_mahasiswa_auto_links_existing_npm_roster_and_nilai(self):
        quiz_ddp = Quiz.objects.create(
            kelas=self.kelas_ddp,
            tipe="QUIZ",
            judul="Quiz 1 DDP1",
            tanggal=date(2026, 9, 10),
        )
        pre_mhs = Mahasiswa.objects.create(
            npm="2606556677",
            nama="Salsabila Rahma",
            kelas=self.kelas_ddp,
        )
        NilaiQuiz.objects.create(
            mahasiswa=pre_mhs,
            quiz=quiz_ddp,
            nilai=Decimal("92.50"),
        )

        resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": UserProfile.Role.MAHASISWA,
                "full_name": "Salsabila Rahma",
                "npm": "2606556677",
                "username": "salsabila.rahma",
                "email": "salsabila@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "class_code": "",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard"))
        salsa = User.objects.get(username="salsabila.rahma")
        pre_mhs.refresh_from_db()
        self.assertEqual(pre_mhs.user, salsa)
        self.assertEqual(NilaiQuiz.objects.filter(mahasiswa=pre_mhs).count(), 1)

    def test_join_class_enforces_student_vs_assistant_codes(self):
        self.client.force_login(self.student)
        page_resp = self.client.get(reverse("accounts:join_class"))
        self.assertEqual(page_resp.status_code, 200)
        self.assertEqual(page_resp.context["NAV_SECTION"], "join_class")
        self.assertContains(page_resp, "DDP1-A")
        self.assertNotContains(page_resp, "ASDOS-DDP1A-2026")

        # Mahasiswa tidak boleh memakai kode asisten untuk eskalasi hak akses
        self.client.post(reverse("accounts:join_class"), {"code": "ASDOS-DDP1A-2026"})
        self.assertFalse(self.kelas_ddp.asdos.filter(pk=self.student.pk).exists())
        self.assertFalse(Mahasiswa.objects.filter(user=self.student, kelas=self.kelas_ddp).exists())

        # Mahasiswa bergabung memakai kode gabung mahasiswa
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        self.assertTrue(Mahasiswa.objects.filter(user=self.student, kelas=self.kelas_ddp).exists())

    def test_leave_class_requires_post_preserves_nilai_and_rejoin(self):
        mhs = Mahasiswa.objects.create(
            user=self.student,
            npm="2606100001",
            nama="Dimas Wicaksono",
            kelas=self.kelas_ddp,
        )
        quiz = Quiz.objects.create(
            kelas=self.kelas_ddp,
            tipe="QUIZ",
            judul="Quiz 1",
            tanggal=date(2026, 9, 10),
        )
        NilaiQuiz.objects.create(mahasiswa=mhs, quiz=quiz, nilai=Decimal("90.00"))

        self.client.force_login(self.student)
        leave_url = reverse("accounts:leave_class", args=[self.kelas_ddp.id])

        self.assertEqual(self.client.get(leave_url).status_code, 405)

        resp = self.client.post(leave_url, {"next": "join_class"})
        self.assertRedirects(resp, reverse("accounts:join_class"))
        self.assertFalse(Mahasiswa.objects.filter(user=self.student).exists())
        self.assertTrue(NilaiQuiz.objects.filter(mahasiswa=mhs, quiz=quiz).exists())

        # Gabung kembali memulihkan tautan akun ke data kelas & nilai lama
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        mhs.refresh_from_db()
        self.assertEqual(mhs.user, self.student)

    def test_dual_role_kating_mode_switch_and_anti_self_grading_join(self):
        self.client.force_login(self.assistant)

        # Asisten tidak boleh bergabung sebagai mahasiswa di kelas yang diampunya sendiri
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        self.assertFalse(Mahasiswa.objects.filter(user=self.assistant, kelas=self.kelas_ddp).exists())
        self.assertFalse(self.assistant.profile.is_dual_role)

        # Asisten BOLEH bergabung di mata kuliah lain sebagai mahasiswa (mode ganda)
        resp_join = self.client.post(reverse("accounts:join_class"), {"code": "BASDATA-2026"}, follow=True)
        self.assertRedirects(resp_join, reverse("dashboard"))
        self.assertTrue(Mahasiswa.objects.filter(user=self.assistant, kelas=self.kelas_basdat).exists())
        self.assistant.profile.refresh_from_db()
        self.assertTrue(self.assistant.profile.is_dual_role)

        resp_asst = self.client.get(reverse("accounts:switch_mode", args=["assistant"]))
        self.assertRedirects(resp_asst, reverse("admin_dashboard"))
        self.assertEqual(self.client.session.get("active_mode"), "assistant")

        resp_std = self.client.get(reverse("accounts:switch_mode", args=["student"]))
        self.assertRedirects(resp_std, reverse("dashboard"))
        self.assertEqual(self.client.session.get("active_mode"), "student")

    def test_rbac_decorators_enforce_role_boundaries(self):
        # Anonim diarahkan ke halaman login
        anon_resp = self.client.get(reverse("admin_dashboard"))
        self.assertRedirects(
            anon_resp,
            f"{reverse('accounts:login')}?next={reverse('admin_dashboard')}",
        )

        # Mahasiswa tidak dapat mengakses halaman asisten maupun manajemen pengguna admin
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("grades:daftar_nilai")).status_code, 403)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

        # Asisten dosen dapat mengakses panel admin & nilai, tetapi ditolak di manajemen user admin
        self.client.force_login(self.assistant)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("grades:daftar_nilai")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("riwayat_nilai")).status_code, 403)

    def test_logout_requires_post(self):
        self.client.force_login(self.student)
        resp_get = self.client.get(reverse("accounts:logout"))
        self.assertEqual(resp_get.status_code, 405)

        resp_post = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertRedirects(resp_post, reverse("accounts:login"))
        self.assertFalse(resp_post.wsgi_request.user.is_authenticated)

    def test_open_redirect_blocked_on_login(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {
                "identifier": "dimas.wicaksono",
                "password": "Password123!",
                "next": "https://evil.example.com/phish",
            },
        )
        self.assertRedirects(resp, reverse("accounts:home_redirect"), fetch_redirect_response=False)

    def test_profile_update_prevents_mass_assignment_privilege_escalation(self):
        self.client.force_login(self.student)
        resp = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Dimas",
                "last_name": "Wicaksono",
                "email": "dimas.wicaksono@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "bio": "Profil aman",
                "role": UserProfile.Role.ASISTEN_DOSEN,
                "is_staff": "true",
                "is_superuser": "true",
                "npm": "9999999999",
            },
        )
        self.assertRedirects(resp, reverse("accounts:profile"))
        self.student.refresh_from_db()
        self.student_profile.refresh_from_db()
        self.assertEqual(self.student_profile.role, UserProfile.Role.MAHASISWA)
        self.assertFalse(self.student.is_staff)
        self.assertFalse(self.student.is_superuser)
        self.assertEqual(self.student_profile.npm, "2606100001")
        self.assertEqual(self.student_profile.bio, "Profil aman")

    def test_change_password_from_profile_keeps_session_active(self):
        self.client.force_login(self.student)

        bad_resp = self.client.post(
            reverse("accounts:profile"),
            {
                "action": "change_password",
                "old_password": "WrongPassword!",
                "new_password1": "BrandNewPass2026!",
                "new_password2": "BrandNewPass2026!",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("Password123!"))

        ok_resp = self.client.post(
            reverse("accounts:profile"),
            {
                "action": "change_password",
                "old_password": "Password123!",
                "new_password1": "BrandNewPass2026!",
                "new_password2": "BrandNewPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(ok_resp, reverse("accounts:profile"))
        self.assertTrue(ok_resp.wsgi_request.user.is_authenticated)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("BrandNewPass2026!"))

    def test_admin_user_management_crud_and_filter(self):
        self.client.force_login(self.admin_user)
        list_resp = self.client.get(reverse("accounts:user_list"), {"role": "asisten_dosen"})
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "asdos_ddp1a")

        create_resp = self.client.post(
            reverse("accounts:user_create"),
            {
                "username": "asdos_baru",
                "first_name": "Nadia",
                "last_name": "Sari",
                "email": "nadia@ui.ac.id",
                "npm": "2306778899",
                "role": UserProfile.Role.ASISTEN_DOSEN,
                "program_studi": "Ilmu Komputer",
                "angkatan": 2023,
                "kelas_diampu": [self.kelas_basdat.pk],
                "is_active": "on",
                "password": "AdminCreated2026!",
            },
            follow=True,
        )
        self.assertRedirects(create_resp, reverse("accounts:user_list"))
        created = User.objects.get(username="asdos_baru")
        self.assertEqual(created.profile.role, UserProfile.Role.ASISTEN_DOSEN)
        self.assertTrue(self.kelas_basdat.asdos.filter(pk=created.pk).exists())

        edit_resp = self.client.post(
            reverse("accounts:user_edit", args=[created.pk]),
            {
                "username": "asdos_baru",
                "first_name": "Nadia",
                "last_name": "Putri",
                "email": "nadia@ui.ac.id",
                "npm": "2306778899",
                "role": UserProfile.Role.ASISTEN_DOSEN,
                "program_studi": "Sistem Informasi",
                "angkatan": 2023,
                "kelas_diampu": [self.kelas_ddp.pk, self.kelas_basdat.pk],
                "is_active": "on",
            },
            follow=True,
        )
        self.assertRedirects(edit_resp, reverse("accounts:user_list"))
        created.refresh_from_db()
        self.assertEqual(created.last_name, "Putri")
        self.assertEqual(created.profile.program_studi, "Sistem Informasi")
        self.assertEqual(created.kelas_diampu.count(), 2)

    def test_admin_self_protection_on_edit_and_toggle_active(self):
        self.client.force_login(self.admin_user)

        toggle_resp = self.client.post(reverse("accounts:user_toggle_active", args=[self.admin_user.pk]))
        self.assertRedirects(toggle_resp, reverse("accounts:user_list"))
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_active)

        edit_self = self.client.post(
            reverse("accounts:user_edit", args=[self.admin_user.pk]),
            {
                "username": self.admin_user.username,
                "first_name": self.admin_user.first_name,
                "last_name": self.admin_user.last_name,
                "email": self.admin_user.email,
                "role": UserProfile.Role.MAHASISWA,
                "program_studi": "Ilmu Komputer",
            },
        )
        self.assertEqual(edit_self.status_code, 200)
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.is_active)
        self.assertTrue(self.admin_user.is_staff)

    def test_angkatan_inferred_automatically_from_npm(self):
        self.assertEqual(self.student_profile.angkatan, 2026)
        self.assertEqual(self.assistant_profile.angkatan, 2023)
        self.assertEqual(UserProfile.infer_angkatan_from_npm("2406556677"), 2024)
        self.assertIsNone(UserProfile.infer_angkatan_from_npm("invalid"))

    def test_forgot_password_reset_flow_and_security_headers(self):
        self.client.force_login(self.student)
        prof_resp = self.client.get(reverse("accounts:profile"))
        self.assertEqual(prof_resp.status_code, 200)
        self.assertEqual(prof_resp["X-Frame-Options"], "DENY")
        self.assertEqual(prof_resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("Permissions-Policy", prof_resp)
        self.assertIn("Content-Security-Policy", prof_resp)
        self.assertNotIn("'unsafe-inline'", prof_resp["Content-Security-Policy"].split("style-src")[0])
        self.assertIn("no-store", prof_resp["Cache-Control"])
        self.client.post(reverse("accounts:logout"))

        resp_post = self.client.post(
            reverse("accounts:password_reset"),
            {"email": self.student.email},
        )
        self.assertRedirects(resp_post, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"(/accounts/password-reset/[^\s]+/)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        reset_path = match.group(1)

        confirm_get = self.client.get(reset_path, follow=True)
        self.assertEqual(confirm_get.status_code, 200)
        self.assertTrue(confirm_get.context["validlink"])

        confirm_post = self.client.post(
            confirm_get.redirect_chain[-1][0],
            {
                "new_password1": "ResetSuccess2026!",
                "new_password2": "ResetSuccess2026!",
            },
        )
        self.assertRedirects(confirm_post, reverse("accounts:password_reset_complete"))

        self.student.refresh_from_db()
        self.assertFalse(self.student.check_password("Password123!"))
        self.assertTrue(self.student.check_password("ResetSuccess2026!"))

        reused = self.client.get(reset_path, follow=True)
        self.assertFalse(reused.context["validlink"])
