from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Avg
from .models import Kelas, Quiz, NilaiQuiz
from .forms import QuizForm, NilaiQuizForm


def get_allowed_kelas(user):
    """Mengembalikan daftar kelas yang boleh dikelola oleh user."""
    if user.is_superuser:
        return Kelas.objects.all()
    return Kelas.objects.filter(asdos=user)


# --- PENGELOLAAN DATA KUIS ---

@login_required(login_url='/admin/login/')
def daftar_kuis(request):
    allowed_kelas = get_allowed_kelas(request.user)
    quizzes = Quiz.objects.filter(kelas__in=allowed_kelas).select_related('kelas', 'kelas__mata_kuliah')

    kelas_id = request.GET.get('kelas')
    if kelas_id:
        quizzes = quizzes.filter(kelas_id=kelas_id)

    context = {
        'quizzes': quizzes,
        'daftar_kelas': allowed_kelas,
        'selected_kelas': kelas_id,
    }
    return render(request, 'grades/daftar_kuis.html', context)


@login_required(login_url='/admin/login/')
def tambah_kuis(request):
    if request.method == 'POST':
        form = QuizForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Data kuis baru berhasil ditambahkan.")
            return redirect('grades:daftar_kuis')
    else:
        form = QuizForm(user=request.user)

    return render(request, 'grades/form_kuis.html', {
        'form': form,
        'judul_halaman': 'Tambah Kuis Baru',
    })


@login_required(login_url='/admin/login/')
def edit_kuis(request, pk):
    allowed_kelas = get_allowed_kelas(request.user)
    quiz = get_object_or_404(Quiz, pk=pk, kelas__in=allowed_kelas)

    if request.method == 'POST':
        form = QuizForm(request.POST, instance=quiz, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Data kuis berhasil diperbarui.")
            return redirect('grades:daftar_kuis')
    else:
        form = QuizForm(instance=quiz, user=request.user)

    return render(request, 'grades/form_kuis.html', {
        'form': form,
        'judul_halaman': f'Edit {quiz.judul}',
    })


# --- INPUT, EDIT (APPEAL), & PENCARIAN NILAI ---

@login_required(login_url='/admin/login/')
def daftar_nilai(request):
    allowed_kelas = get_allowed_kelas(request.user)
    nilai_list = NilaiQuiz.objects.filter(
        quiz__kelas__in=allowed_kelas
    ).select_related('mahasiswa', 'quiz', 'quiz__kelas')

    # Pencarian berdasarkan Nama atau NPM mahasiswa
    query = request.GET.get('q', '').strip()
    if query:
        nilai_list = nilai_list.filter(
            Q(mahasiswa__nama__icontains=query) | Q(mahasiswa__npm__icontains=query)
        )

    # Filter berdasarkan kelas dan kuis
    kelas_id = request.GET.get('kelas')
    quiz_id = request.GET.get('quiz')
    if kelas_id:
        nilai_list = nilai_list.filter(quiz__kelas_id=kelas_id)
    if quiz_id:
        nilai_list = nilai_list.filter(quiz_id=quiz_id)

    rata_rata = nilai_list.aggregate(Avg('nilai'))['nilai__avg']

    context = {
        'nilai_list': nilai_list,
        'daftar_kelas': allowed_kelas,
        'daftar_quiz': Quiz.objects.filter(kelas__in=allowed_kelas),
        'query': query,
        'selected_kelas': kelas_id,
        'selected_quiz': quiz_id,
        'total_data': nilai_list.count(),
        'rata_rata': round(rata_rata, 2) if rata_rata is not None else 0,
    }
    return render(request, 'grades/daftar_nilai.html', context)


@login_required(login_url='/admin/login/')
def input_nilai(request):
    if request.method == 'POST':
        form = NilaiQuizForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Nilai mahasiswa berhasil disimpan.")
            return redirect('grades:daftar_nilai')
    else:
        form = NilaiQuizForm(user=request.user)

    return render(request, 'grades/form_nilai.html', {
        'form': form,
        'judul_halaman': 'Input Nilai Kuis',
    })


@login_required(login_url='/admin/login/')
def edit_nilai(request, pk):
    allowed_kelas = get_allowed_kelas(request.user)
    nilai_obj = get_object_or_404(NilaiQuiz, pk=pk, quiz__kelas__in=allowed_kelas)

    if request.method == 'POST':
        form = NilaiQuizForm(request.POST, instance=nilai_obj, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Nilai {nilai_obj.mahasiswa.nama} berhasil diperbarui.")
            return redirect('grades:daftar_nilai')
    else:
        form = NilaiQuizForm(instance=nilai_obj, user=request.user)

    return render(request, 'grades/form_nilai.html', {
        'form': form,
        'judul_halaman': f'Edit / Appeal Nilai - {nilai_obj.mahasiswa.nama}',
    })