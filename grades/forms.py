from django import forms
from .models import Kelas, Mahasiswa, Quiz, NilaiQuiz


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ['kelas', 'judul', 'tanggal']
        widgets = {
            'kelas': forms.Select(attrs={'class': 'form-input'}),
            'judul': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Contoh: Quiz 1 - Dasar Python'
            }),
            'tanggal': forms.DateInput(attrs={
                'class': 'form-input',
                'type': 'date'
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Asisten dosen hanya bisa memilih kelas yang menjadi tanggung jawabnya
        if user is not None and not user.is_superuser:
            self.fields['kelas'].queryset = Kelas.objects.filter(asdos=user)


class NilaiQuizForm(forms.ModelForm):
    class Meta:
        model = NilaiQuiz
        fields = ['mahasiswa', 'quiz', 'nilai', 'catatan_appeal']
        widgets = {
            'mahasiswa': forms.Select(attrs={'class': 'form-input'}),
            'quiz': forms.Select(attrs={'class': 'form-input'}),
            'nilai': forms.NumberInput(attrs={
                'class': 'form-input',
                'step': '0.01',
                'min': '0',
                'max': '100',
                'placeholder': '0 - 100'
            }),
            'catatan_appeal': forms.Textarea(attrs={
                'class': 'form-input',
                'rows': 3,
                'placeholder': 'Opsional: isi keterangan jika nilai diperbarui karena appeal mahasiswa'
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Batasi pilihan mahasiswa & kuis hanya pada kelas yang diampu asdos
        if user is not None and not user.is_superuser:
            allowed_kelas = Kelas.objects.filter(asdos=user)
            self.fields['mahasiswa'].queryset = Mahasiswa.objects.filter(kelas__in=allowed_kelas)
            self.fields['quiz'].queryset = Quiz.objects.filter(kelas__in=allowed_kelas)

    def clean_nilai(self):
        nilai = self.cleaned_data.get('nilai')
        if nilai is not None and (nilai < 0 or nilai > 100):
            raise forms.ValidationError("Nilai harus berada dalam rentang 0 sampai 100.")
        return nilai

    def clean(self):
        cleaned_data = super().clean()
        mahasiswa = cleaned_data.get('mahasiswa')
        quiz = cleaned_data.get('quiz')

        # Pastikan mahasiswa dan kuis berasal dari kelas yang sama
        if mahasiswa and quiz and mahasiswa.kelas != quiz.kelas:
            raise forms.ValidationError(
                f"Mahasiswa {mahasiswa.nama} ({mahasiswa.kelas}) tidak terdaftar di kelas {quiz.kelas}."
            )
        return cleaned_data