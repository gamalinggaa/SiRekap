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
]