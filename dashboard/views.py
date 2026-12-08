from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Avg, Max, Min, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import asisten_required, mahasiswa_required
from accounts.models import get_user_profile
from grades.models import Kelas, Mahasiswa, MataKuliah, NilaiQuiz, Quiz
from .models import Pengumuman


def _get_allowed_kelas(user):
    """Admin mengakses semua kelas; Asisten Dosen hanya kelas ampuannya."""
    if user.is_superuser or get_user_profile(user).is_admin_panel:
        return Kelas.objects.all()
    return Kelas.objects.filter(asdos=user)


def _get_mahasiswa_records(user):
    """Mengembalikan QuerySet seluruh record Mahasiswa aktif milik user."""
    if not getattr(user, 'is_authenticated', False):
        return Mahasiswa.objects.none()
    return Mahasiswa.objects.filter(user=user, kelas__isnull=False).select_related(
        'kelas', 'kelas__mata_kuliah'
    )


# --- VIEWS MAHASISWA ---

@login_required
def dashboard(request):
    profile = get_user_profile(request.user)
    if profile.is_admin_panel:
        return redirect('admin_dashboard')
    if profile.is_asisten_dosen and (
        not profile.has_student_access or request.session.get('active_mode') != 'student'
    ):
        return redirect('admin_dashboard')
    request.session.setdefault('active_mode', 'student')

    mhs_qs = _get_mahasiswa_records(request.user)
    active_kelas_ids = list(mhs_qs.values_list('kelas_id', flat=True))
    nilai_qs = (
        NilaiQuiz.objects.filter(mahasiswa__in=mhs_qs, quiz__kelas_id__in=active_kelas_ids)
        .select_related('quiz', 'quiz__kelas', 'quiz__kelas__mata_kuliah')
        if active_kelas_ids
        else NilaiQuiz.objects.none()
)

    agregat = nilai_qs.aggregate(
        rata_rata=Avg('nilai'),
        tertinggi=Max('nilai'),
    )
    total_kuis = nilai_qs.count()
    rata_rata = round(agregat['rata_rata'], 1) if agregat['rata_rata'] is not None else 0
    nilai_tertinggi = agregat['tertinggi'] if agregat['tertinggi'] is not None else 0

    recent_grades = nilai_qs.order_by('-updated_at', '-id')[:4]
    chart_grades = list(nilai_qs.order_by('quiz__tanggal', 'id'))[-5:]
    pengumuman_terbaru = Pengumuman.objects.filter(is_published=True)[:2]

    upcoming_quizzes = (
        Quiz.objects.filter(kelas_id__in=active_kelas_ids, tanggal__gte=timezone.localdate())
        .select_related('kelas', 'kelas__mata_kuliah')
        .order_by('tanggal')[:3]
        if active_kelas_ids else Quiz.objects.none()
    )

    return render(request, 'dashboard/dashboard.html', {
        'mahasiswa_obj': mhs_qs.first(),
        'total_kuis': total_kuis,
        'rata_rata': rata_rata,
        'nilai_tertinggi': nilai_tertinggi,
        'recent_grades': recent_grades,
        'chart_grades': chart_grades,
        'pengumuman_terbaru': pengumuman_terbaru,
        'upcoming_quizzes': upcoming_quizzes,
    })


@mahasiswa_required
def riwayat_nilai(request):
    mhs_qs = _get_mahasiswa_records(request.user)
    active_kelas_ids = list(mhs_qs.values_list('kelas_id', flat=True))
    nilai_list = (
        NilaiQuiz.objects.filter(mahasiswa__in=mhs_qs, quiz__kelas_id__in=active_kelas_ids)
        .select_related('quiz', 'quiz__kelas', 'quiz__kelas__mata_kuliah')
        .order_by('-quiz__tanggal', '-updated_at', '-id')
        if active_kelas_ids else NilaiQuiz.objects.none()
    )
    return render(request, 'dashboard/riwayat_nilai.html', {
        'nilai_list': nilai_list,
        'total_data': nilai_list.count(),
    })

@mahasiswa_required
def statistik(request):
    mhs_qs = _get_mahasiswa_records(request.user)
    active_kelas_ids = list(mhs_qs.values_list('kelas_id', flat=True))
    nilai_qs = (
        NilaiQuiz.objects.filter(mahasiswa__in=mhs_qs, quiz__kelas_id__in=active_kelas_ids)
        .select_related('quiz', 'quiz__kelas', 'quiz__kelas__mata_kuliah')
        if active_kelas_ids
        else NilaiQuiz.objects.none()
)

    agregat = nilai_qs.aggregate(
        rata_rata=Avg('nilai'),
        tertinggi=Max('nilai'),
        terendah=Min('nilai'),
    )
    total_kuis = nilai_qs.count()
    rata_rata = round(agregat['rata_rata'], 1) if agregat['rata_rata'] is not None else 0
    nilai_tertinggi = agregat['tertinggi'] if agregat['tertinggi'] is not None else 0
    nilai_terendah = agregat['terendah'] if agregat['terendah'] is not None else 0

    tertinggi_obj = nilai_qs.order_by('-nilai', '-updated_at').first()
    terendah_obj = nilai_qs.order_by('nilai', '-updated_at').first()
    chart_grades = nilai_qs.order_by('quiz__tanggal', 'id')

    per_matkul_raw = (
        nilai_qs.values('quiz__kelas__mata_kuliah__nama')
        .annotate(avg_nilai=Avg('nilai'))
        .order_by('quiz__kelas__mata_kuliah__nama')
    )
    per_matkul = [
        {
            'nama': item['quiz__kelas__mata_kuliah__nama'],
            'avg_nilai': round(item['avg_nilai'], 1),
        }
        for item in per_matkul_raw
    ]

    return render(request, 'dashboard/statistik.html', {
        'total_kuis': total_kuis,
        'rata_rata': rata_rata,
        'nilai_tertinggi': nilai_tertinggi,
        'nilai_terendah': nilai_terendah,
        'tertinggi_obj': tertinggi_obj,
        'terendah_obj': terendah_obj,
        'chart_grades': chart_grades,
        'per_matkul': per_matkul,
    })

@mahasiswa_required
def pengumuman(request):
    daftar_pengumuman = Pengumuman.objects.filter(is_published=True)
    return render(request, 'dashboard/pengumuman.html', {
        'daftar_pengumuman': daftar_pengumuman,
    })


# --- VIEWS ADMIN & ASISTEN DOSEN ---

@asisten_required
def admin_dashboard(request):
    allowed_kelas = _get_allowed_kelas(request.user)

    total_mahasiswa = Mahasiswa.objects.filter(kelas__in=allowed_kelas).count()
    total_matkul = MataKuliah.objects.filter(daftar_kelas__in=allowed_kelas).distinct().count()
    total_kuis = Quiz.objects.filter(kelas__in=allowed_kelas).count()
    total_nilai = NilaiQuiz.objects.filter(quiz__kelas__in=allowed_kelas).count()

    recent_grades = (
        NilaiQuiz.objects.filter(quiz__kelas__in=allowed_kelas)
        .select_related('mahasiswa', 'quiz', 'quiz__kelas', 'quiz__kelas__mata_kuliah')
        .order_by('-updated_at', '-id')[:5]
    )

    return render(request, 'dashboard/admin_dashboard.html', {
        'total_mahasiswa': total_mahasiswa,
        'total_matkul': total_matkul,
        'total_kuis': total_kuis,
        'total_nilai': total_nilai,
        'recent_grades': recent_grades,
    })


@asisten_required
def data_mahasiswa(request):
    allowed_kelas = _get_allowed_kelas(request.user)
    mahasiswa_qs = (
        Mahasiswa.objects.filter(kelas__in=allowed_kelas)
        .select_related('kelas', 'kelas__mata_kuliah', 'user')
        .order_by('kelas__nama_kelas', 'npm')
    )

    query = request.GET.get('q', '').strip()
    kelas_id = request.GET.get('kelas', '').strip()

    if query:
        mahasiswa_qs = mahasiswa_qs.filter(Q(nama__icontains=query) | Q(npm__icontains=query))
    if kelas_id:
        mahasiswa_qs = mahasiswa_qs.filter(kelas_id=kelas_id)

    daftar_mahasiswa = []
    akun_aktif = 0
    akun_nonaktif = 0
    prodi_set = set()

    for mhs in mahasiswa_qs:
        prodi = 'Ilmu Komputer'
        is_active = True
        has_account = mhs.user is not None
        if mhs.user:
            prof = get_user_profile(mhs.user)
            prodi = getattr(prof, 'program_studi', None) or 'Ilmu Komputer'
            is_active = mhs.user.is_active
            if is_active:
                akun_aktif += 1
            else:
                akun_nonaktif += 1
        prodi_set.add(prodi)
        daftar_mahasiswa.append({
            'obj': mhs,
            'prodi': prodi,
            'is_active': is_active,
            'has_account': has_account,
        })

    return render(request, 'dashboard/data_mahasiswa.html', {
        'daftar_mahasiswa': daftar_mahasiswa,
        'daftar_kelas': allowed_kelas,
        'selected_kelas': kelas_id,
        'query': query,
        'total_mahasiswa': len(daftar_mahasiswa),
        'akun_aktif': akun_aktif,
        'akun_nonaktif': akun_nonaktif,
        'total_prodi': len(prodi_set),
    })


@asisten_required
@require_POST
def tambah_mahasiswa_kelas(request):
    allowed_kelas = _get_allowed_kelas(request.user)
    npm = request.POST.get('npm', '').strip()
    nama = request.POST.get('nama', '').strip()
    kelas_id = request.POST.get('kelas')

    kelas_obj = allowed_kelas.filter(pk=kelas_id).first()
    if not npm or not nama or not kelas_obj:
        messages.error(request, "NPM, Nama Mahasiswa, dan Kelas wajib diisi.")
        return redirect('data_mahasiswa')

    # Cari akun User yang cocok (berdasarkan username atau profil NPM) agar otomatis tertaut
    linked_user = User.objects.filter(username=npm).first()
    if not linked_user:
        for u in User.objects.all():
            if getattr(get_user_profile(u), 'npm', None) == npm:
                linked_user = u
                break

    Mahasiswa.objects.update_or_create(
    npm=npm,
    kelas=kelas_obj,
    defaults={
        'nama': nama,
        'user': linked_user,
    }
)
    messages.success(request, f"Mahasiswa {nama} ({npm}) berhasil didaftarkan ke kelas {kelas_obj.nama_kelas}.")
    return redirect('data_mahasiswa')


@asisten_required
def data_kuis(request):
    return redirect('grades:daftar_kuis')


@asisten_required
def kelola_nilai(request):
    return redirect('grades:daftar_nilai')


@asisten_required
def admin_pengumuman(request):
    if request.method == 'POST':
        judul = request.POST.get('judul', '').strip()
        isi = request.POST.get('isi', '').strip()
        kategori = request.POST.get('kategori', 'GENERAL')
        is_published = request.POST.get('is_published') == '1'

        if not judul or not isi:
            messages.error(request, "Judul dan isi pengumuman tidak boleh kosong.")
        else:
            Pengumuman.objects.create(
                judul=judul,
                isi=isi,
                kategori=kategori,
                is_published=is_published,
                dibuat_oleh=request.user,
            )
            messages.success(request, "Pengumuman baru berhasil disimpan.")
        return redirect('admin_pengumuman')

    daftar_pengumuman = Pengumuman.objects.all()
    total_pengumuman = daftar_pengumuman.count()
    pengumuman_aktif = daftar_pengumuman.filter(is_published=True).count()
    pengumuman_draft = daftar_pengumuman.filter(is_published=False).count()

    return render(request, 'dashboard/admin_pengumuman.html', {
        'daftar_pengumuman': daftar_pengumuman,
        'total_pengumuman': total_pengumuman,
        'pengumuman_aktif': pengumuman_aktif,
        'pengumuman_draft': pengumuman_draft,
    })


@asisten_required
@require_POST
def toggle_pengumuman(request, pk):
    item = get_object_or_404(Pengumuman, pk=pk)
    item.is_published = not item.is_published
    item.save(update_fields=['is_published', 'updated_at'])
    status_text = "dipublikasikan" if item.is_published else "disimpan sebagai draft"
    messages.success(request, f"Pengumuman '{item.judul}' berhasil {status_text}.")
    return redirect('admin_pengumuman')


@asisten_required
@require_POST
def hapus_pengumuman(request, pk):
    item = get_object_or_404(Pengumuman, pk=pk)
    judul = item.judul
    item.delete()
    messages.success(request, f"Pengumuman '{judul}' berhasil dihapus.")
    return redirect('admin_pengumuman')