from django.db import models

from django.contrib.auth.models import User
from django.db import models


class Pengumuman(models.Model):
    KATEGORI_CHOICES = [
        ('UPDATE', 'Pembaruan Nilai'),
        ('SCHEDULE', 'Informasi Kuis'),
        ('GENERAL', 'Informasi Umum'),
    ]

    judul = models.CharField(max_length=200)
    isi = models.TextField()
    kategori = models.CharField(max_length=20, choices=KATEGORI_CHOICES, default='GENERAL')
    is_published = models.BooleanField(default=True)
    dibuat_oleh = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.judul
