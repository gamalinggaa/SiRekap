from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.decorators import asisten_required, mahasiswa_required
from accounts.models import get_user_profile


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
    return render(request, 'dashboard/dashboard.html')


@mahasiswa_required
def riwayat_nilai(request):
    return render(request, 'dashboard/riwayat_nilai.html')


@mahasiswa_required
def statistik(request):
    return render(request, 'dashboard/statistik.html')


@mahasiswa_required
def pengumuman(request):
    return render(request, 'dashboard/pengumuman.html')


@asisten_required
def admin_dashboard(request):
    return render(request, 'dashboard/admin_dashboard.html')


@asisten_required
def data_mahasiswa(request):
    return render(request, 'dashboard/data_mahasiswa.html')


@asisten_required
def data_kuis(request):
    return render(request, 'dashboard/data_kuis.html')


@asisten_required
def kelola_nilai(request):
    return render(request, 'dashboard/kelola_nilai.html')


@asisten_required
def admin_pengumuman(request):
    return render(request, 'dashboard/admin_pengumuman.html')
