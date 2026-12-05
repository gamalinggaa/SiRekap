from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from io import BytesIO
import openpyxl
from .models import MataKuliah, Kelas, Mahasiswa, Quiz, NilaiQuiz


class QuizAndGradeManagementTests(TestCase):
    def setUp(self):
        # 1. Buat akun asisten dosen untuk kelas A dan kelas B
        self.asdos_a = User.objects.create_user(username='asdos_a', password='password123')
        self.asdos_b = User.objects.create_user(username='asdos_b', password='password123')

        # 2. Buat mata kuliah dan dua kelas berbeda
        self.matkul = MataKuliah.objects.create(kode='CSGE601020', nama='Dasar-Dasar Pemrograman 1')
        self.kelas_a = Kelas.objects.create(mata_kuliah=self.matkul, nama_kelas='DDP1-A')
        self.kelas_a.asdos.add(self.asdos_a)

        self.kelas_b = Kelas.objects.create(mata_kuliah=self.matkul, nama_kelas='DDP1-B')
        self.kelas_b.asdos.add(self.asdos_b)

        # 3. Buat data mahasiswa di masing-masing kelas
        self.mhs_a1 = Mahasiswa.objects.create(npm='2606748843', nama='Rafi Kusuma', kelas=self.kelas_a)
        self.mhs_a2 = Mahasiswa.objects.create(npm='2606887784', nama='Gama Lingga', kelas=self.kelas_a)
        self.mhs_b1 = Mahasiswa.objects.create(npm='2606806875', nama='Rheisya Andhini', kelas=self.kelas_b)

        # 4. Buat kuis awal di kelas A dan kelas B
        self.quiz_a1 = Quiz.objects.create(kelas=self.kelas_a, judul='Quiz 1')
        self.quiz_b1 = Quiz.objects.create(kelas=self.kelas_b, judul='Quiz 1 Kelas B')

    def test_tambah_dan_edit_kuis(self):
        """Asdos dapat menambah dan mengubah data kuis di kelas tanggung jawabnya."""
        self.client.login(username='asdos_a', password='password123')

        # Tambah kuis baru
        response = self.client.post(reverse('grades:tambah_kuis'), {
            'kelas': self.kelas_a.id,
            'tipe': 'QUIZ',
            'judul': 'Quiz 2 - Percabangan',
            'tanggal': '2026-11-29',
        })
        self.assertRedirects(response, reverse('grades:daftar_kuis'))
        self.assertTrue(Quiz.objects.filter(kelas=self.kelas_a, judul='Quiz 2 - Percabangan').exists())

        # Edit kuis
        quiz_baru = Quiz.objects.get(judul='Quiz 2 - Percabangan')
        response_edit = self.client.post(reverse('grades:edit_kuis', args=[quiz_baru.pk]), {
            'kelas': self.kelas_a.id,
            'tipe' : 'UTS',
            'judul': 'Quiz 2 - Revisi',
            'tanggal': '2026-11-30',
        })
        self.assertRedirects(response_edit, reverse('grades:daftar_kuis'))
        quiz_baru.refresh_from_db()
        self.assertEqual(quiz_baru.judul, 'Quiz 2 - Revisi')

    def test_input_nilai_valid(self):
        """Input nilai valid (0-100) berhasil disimpan ke database."""
        self.client.login(username='asdos_a', password='password123')

        response = self.client.post(reverse('grades:input_nilai'), {
            'mahasiswa': self.mhs_a1.npm,
            'quiz': self.quiz_a1.id,
            'nilai': '92.50',
            'catatan_appeal': '',
        })
        self.assertRedirects(response, reverse('grades:daftar_nilai'))
        nilai_obj = NilaiQuiz.objects.get(mahasiswa=self.mhs_a1, quiz=self.quiz_a1)
        self.assertEqual(nilai_obj.nilai, Decimal('92.50'))

    def test_validasi_nilai_di_luar_rentang(self):
        """Sistem menolak nilai di bawah 0 atau di atas 100."""
        self.client.login(username='asdos_a', password='password123')

        # Uji nilai > 100
        res_lebih = self.client.post(reverse('grades:input_nilai'), {
            'mahasiswa': self.mhs_a1.npm,
            'quiz': self.quiz_a1.id,
            'nilai': '105',
            'catatan_appeal': '',
        })
        self.assertEqual(res_lebih.status_code, 200)
        self.assertFalse(NilaiQuiz.objects.filter(mahasiswa=self.mhs_a1, quiz=self.quiz_a1).exists())

        # Uji nilai < 0
        res_kurang = self.client.post(reverse('grades:input_nilai'), {
            'mahasiswa': self.mhs_a1.npm,
            'quiz': self.quiz_a1.id,
            'nilai': '-5',
            'catatan_appeal': '',
        })
        self.assertEqual(res_kurang.status_code, 200)
        self.assertFalse(NilaiQuiz.objects.filter(mahasiswa=self.mhs_a1, quiz=self.quiz_a1).exists())

    def test_validasi_mahasiswa_dan_kuis_beda_kelas(self):
        """Sistem menolak input nilai jika kelas mahasiswa dan kelas kuis tidak cocok."""
        self.client.login(username='asdos_a', password='password123')

        response = self.client.post(reverse('grades:input_nilai'), {
            'mahasiswa': self.mhs_b1.npm,  # Mahasiswa kelas B
            'quiz': self.quiz_a1.id,       # Kuis kelas A
            'nilai': '85',
            'catatan_appeal': '',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(NilaiQuiz.objects.count(), 0)

    def test_pembaruan_nilai_appeal(self):
        """Asdos dapat memperbarui nilai mahasiswa serta mencatat alasan appeal."""
        self.client.login(username='asdos_a', password='password123')
        nilai_awal = NilaiQuiz.objects.create(
            mahasiswa=self.mhs_a1,
            quiz=self.quiz_a1,
            nilai=Decimal('78.00')
        )

        response = self.client.post(reverse('grades:edit_nilai', args=[nilai_awal.pk]), {
            'mahasiswa': self.mhs_a1.npm,
            'quiz': self.quiz_a1.id,
            'nilai': '86.00',
            'catatan_appeal': 'Banding soal nomor 3 disetujui asdos',
        })
        self.assertRedirects(response, reverse('grades:daftar_nilai'))
        nilai_awal.refresh_from_db()
        self.assertEqual(nilai_awal.nilai, Decimal('86.00'))
        self.assertEqual(nilai_awal.catatan_appeal, 'Banding soal nomor 3 disetujui asdos')

    def test_pencarian_nilai_berdasarkan_nama_dan_npm(self):
        """Fitur pencarian memfilter daftar nilai berdasarkan Nama atau NPM."""
        self.client.login(username='asdos_a', password='password123')
        NilaiQuiz.objects.create(mahasiswa=self.mhs_a1, quiz=self.quiz_a1, nilai=Decimal('90.00'))
        NilaiQuiz.objects.create(mahasiswa=self.mhs_a2, quiz=self.quiz_a1, nilai=Decimal('85.00'))

        # Cari berdasarkan potongan nama
        res_nama = self.client.get(reverse('grades:daftar_nilai'), {'q': 'Rafi'})
        self.assertEqual(res_nama.context['nilai_list'].count(), 1)
        self.assertEqual(res_nama.context['nilai_list'].first().mahasiswa, self.mhs_a1)

        # Cari berdasarkan NPM
        res_npm = self.client.get(reverse('grades:daftar_nilai'), {'q': '2606887784'})
        self.assertEqual(res_npm.context['nilai_list'].count(), 1)
        self.assertEqual(res_npm.context['nilai_list'].first().mahasiswa, self.mhs_a2)

    def test_pembatasan_hak_akses_kelas_asdos(self):
        """Asdos kelas B tidak dapat melihat atau mengedit nilai milik kelas A."""
        nilai_kelas_a = NilaiQuiz.objects.create(
            mahasiswa=self.mhs_a1,
            quiz=self.quiz_a1,
            nilai=Decimal('88.00')
        )
        self.client.login(username='asdos_b', password='password123')

        # Daftar nilai yang dilihat asdos B harus kosong
        res_list = self.client.get(reverse('grades:daftar_nilai'))
        self.assertEqual(res_list.context['nilai_list'].count(), 0)

        # Percobaan mengakses halaman edit nilai kelas A harus ditolak (404)
        res_edit = self.client.get(reverse('grades:edit_nilai', args=[nilai_kelas_a.pk]))
        self.assertEqual(res_edit.status_code, 404)

    def test_unduh_template_excel(self):
        asdos = self.kelas_a.asdos.first() or self.kelas_a.asdos.create(username="asdos_excel_test")
        self.client.force_login(asdos)

        Mahasiswa.objects.get_or_create(
            npm="2606999001",
            defaults={"nama": "Budi Template", "kelas": self.kelas_a}
        )
        url = f"{reverse('grades:unduh_template_excel')}?kelas={self.kelas_a.pk}"
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        wb = openpyxl.load_workbook(BytesIO(response.content))
        ws = wb.active
        self.assertEqual(ws["A1"].value, "NPM")
        self.assertEqual(ws["C1"].value, "Nilai")
        npm_list = [row[0] for row in ws.iter_rows(min_row=2, values_only=True)]
        self.assertIn("2606999001", npm_list)

    def test_impor_nilai_excel_valid_dan_validasi_error(self):
        asdos = self.kelas_a.asdos.first() or self.kelas_a.asdos.create(username="asdos_excel_test")
        self.client.force_login(asdos)

        mhs_valid, _ = Mahasiswa.objects.get_or_create(
            npm="2606999002",
            defaults={"nama": "Siti Valid", "kelas": self.kelas_a}
        )
        quiz_uts = Quiz.objects.create(
            kelas=self.kelas_a,
            tipe="UTS",
            judul="UTS DDP1"
        )

        # Buat file Excel simulasi di memori
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["NPM", "Nama Mahasiswa", "Nilai", "Catatan Appeal"])
        ws.append([mhs_valid.npm, mhs_valid.nama, 92.5, "Sesuai rubrik"])  # Valid
        ws.append(["9999999999", "Mahasiswa Asing", 80, ""])               # NPM tidak terdaftar
        ws.append([mhs_valid.npm, mhs_valid.nama, 150, ""])                # Nilai > 100

        excel_buffer = BytesIO()
        wb.save(excel_buffer)
        excel_buffer.seek(0)
        excel_buffer.name = "nilai_uts.xlsx"

        response = self.client.post(
            reverse('grades:impor_nilai_excel'),
            {'quiz': quiz_uts.pk, 'file_excel': excel_buffer}
        )

        self.assertEqual(response.status_code, 200)
        # Baris valid tersimpan ke database
        nilai_obj = NilaiQuiz.objects.get(mahasiswa=mhs_valid, quiz=quiz_uts)
        self.assertEqual(float(nilai_obj.nilai), 92.5)
        self.assertEqual(nilai_obj.catatan_appeal, "Sesuai rubrik")
        # Pesan error untuk 2 baris tidak valid tampil di halaman
        self.assertContains(response, "tidak terdaftar di kelas")
        self.assertContains(response, "di luar rentang 0–100")