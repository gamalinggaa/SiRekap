from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('riwayat-nilai/', views.riwayat_nilai, name='riwayat_nilai'),
    path('statistik/', views.statistik, name='statistik'),
    path('pengumuman/', views.pengumuman, name='pengumuman'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('data-mahasiswa/', views.data_mahasiswa, name='data_mahasiswa'),
    path('data-mahasiswa/tambah/', views.tambah_mahasiswa_kelas, name='tambah_mahasiswa_kelas'),
    path('data-kuis/', views.data_kuis, name='data_kuis'),
    path('kelola-nilai/', views.kelola_nilai, name='kelola_nilai'),
    path('admin-pengumuman/', views.admin_pengumuman, name='admin_pengumuman'),
    path('admin-pengumuman/<int:pk>/toggle/', views.toggle_pengumuman, name='toggle_pengumuman'),
    path('admin-pengumuman/<int:pk>/hapus/', views.hapus_pengumuman, name='hapus_pengumuman'),
]