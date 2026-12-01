from django.urls import path
from . import views

app_name = 'grades'

urlpatterns = [
    path('', views.daftar_nilai, name='daftar_nilai'),
    path('nilai/input/', views.input_nilai, name='input_nilai'),
    path('nilai/<int:pk>/edit/', views.edit_nilai, name='edit_nilai'),
    path('kuis/', views.daftar_kuis, name='daftar_kuis'),
    path('kuis/tambah/', views.tambah_kuis, name='tambah_kuis'),
    path('kuis/<int:pk>/edit/', views.edit_kuis, name='edit_kuis'),
    path('nilai/impor/', views.impor_nilai_excel, name='impor_nilai_excel'),
    path('nilai/template-excel/', views.unduh_template_excel, name='unduh_template_excel'),
]