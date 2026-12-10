# SiRekap

Sistem Rekapitulasi dan Pemantauan Nilai Kuis Mahasiswa (OKTO_Kelompok5 — DDP1 A).

## Project Overview

SiRekap (Sistem Rekapitulasi dan Pemantauan Nilai Kuis Mahasiswa) merupakan aplikasi berbasis web yang dirancang untuk mempermudah pengelolaan dan pemantauan nilai kuis mahasiswa.

Aplikasi ini menyediakan fitur pengelolaan kelas, kuis, dan nilai, impor serta ekspor data Excel, statistik nilai, dan pengumuman akademik dengan hak akses yang disesuaikan berdasarkan peran pengguna.

## Anggota Tim & Pembagian Modul

1. **Gama Lingga Mahardhika** (`@gamalinggaa` · NPM `2606887784`) — **Authentication & User Management** (`accounts`)
2. **Rafi Kusuma Purwanto** (`@fikusuma` · NPM `2606748843`) — **Quiz & Grade Management** (`grades`)
3. **Rheisya Andhini Saswanto** (`@rheisyaand` · NPM `2606806875`) — **Dashboard & Data Management** (`dashboard`)

## Fitur Utama

### Authentication & User Management (`accounts`)
- **Login Terpadu**: Masuk menggunakan NPM, username, atau email (`accounts:login`).
- **Registrasi 2 Peran**:
  - **Mahasiswa**: Pendaftaran mandiri dengan opsi kode kelas serta penautan otomatis data nilai pra-registrasi berdasarkan NPM.
  - **Asisten Dosen**: Wajib memverifikasi kode undangan asisten resmi per kelas (`ClassInviteCode.assistant_invite_code`).
- **RBAC & Mode Ganda**: Dekorator `@mahasiswa_required`, `@asisten_required`, dan `@admin_required`, termasuk pengalih mode aktif (**Mahasiswa** / **Asisten**) bagi asisten yang juga mengambil mata kuliah lain (anti-self-grading).
- **Kelas & Profil**: Halaman gabung/keluar kelas (`accounts:join_class`, `accounts:leave_class`), edit profil dengan proteksi mass-assignment, dan ubah kata sandi (`accounts:profile`).
- **Manajemen Pengguna (Admin)**: Daftar pengguna, filter peran/status, tambah pengguna, edit pengguna, dan aktif/nonaktifkan akun dengan proteksi akun sendiri (`accounts:user_list`).
- **Reset Kata Sandi & Keamanan**: Alur lupa kata sandi berbasis token kriptografis Django (`accounts:password_reset`), logout aman berbasis `POST`, serta `SecurityHeadersMiddleware` (`Content-Security-Policy`, `Permissions-Policy`, `Cache-Control`).

### Quiz & Grade Management (`grades`)
- Pengelolaan mata kuliah, kelas, daftar kuis/asesmen, input & appeal nilai, serta impor/ekspor Excel (`.xlsx`).

### Dashboard & Data Management (`dashboard`)
- Dashboard Mahasiswa (beranda, riwayat nilai, statistik, pengumuman) dan Panel Administrator/Asisten.

## Tech Stack

SiRekap dikembangkan menggunakan teknologi berikut:

- **Python** — Bahasa pemrograman utama.
- **Django** — Framework backend untuk pengembangan aplikasi web.
- **SQLite** — Database untuk penyimpanan data aplikasi.
- **HTML** — Struktur halaman web.
- **CSS** — Styling dan tata letak antarmuka.
- **JavaScript** — Interaksi pada halaman web.
- **Bootstrap 5** — Komponen antarmuka pada template tertentu.
- **Bootstrap Icons** — Ikon antarmuka.
- **Git & GitHub** — Version control dan kolaborasi pengembangan.

## Database Design

SiRekap menggunakan Django ORM untuk mengelola
interaksi antara aplikasi dan database.

Pengelolaan data mencakup beberapa entitas utama:

- **User**: Menyimpan informasi akun dan peran pengguna.
- **Mata Kuliah**: Menyimpan informasi mata kuliah.
- **Kelas**: Mengelola kelas pada setiap mata kuliah.
- **Kuis**: Menyimpan informasi kuis dan asesmen.
- **Nilai**: Menyimpan hasil penilaian mahasiswa.
- **Pengumuman**: Mengelola informasi yang dipublikasikan
  kepada mahasiswa.

Pengolahan data statistik memanfaatkan Django ORM,
termasuk fungsi aggregation seperti Avg(), Max(),
dan Min().

## Cara Menjalankan di Lokal

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_auth_demo
python manage.py runserver
```

## Pengujian Otomatis

```bash
python manage.py test -v 2
```
