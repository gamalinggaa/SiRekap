from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Avg
from .models import Kelas, Mahasiswa, Quiz, NilaiQuiz
from decimal import Decimal, InvalidOperation
import openpyxl
from django.http import HttpResponse
from .forms import QuizForm, NilaiQuizForm, ImportExcelForm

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

from decimal import Decimal, InvalidOperation
import openpyxl
from django.http import HttpResponse
from .forms import QuizForm, NilaiQuizForm, ImportExcelForm


@login_required
def unduh_template_excel(request):
    allowed_kelas = get_allowed_kelas(request.user)
    kelas_id = request.GET.get('kelas')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Template Nilai"

    # Baris 1: Header baku
    ws.append(["NPM", "Nama Mahasiswa", "Nilai", "Catatan Appeal"])

    # Isi otomatis daftar mahasiswa jika kelas dipilih
    if kelas_id:
        kelas_obj = allowed_kelas.filter(pk=kelas_id).first()
        if kelas_obj:
            for mhs in Mahasiswa.objects.filter(kelas=kelas_obj).order_by('npm'):
                ws.append([mhs.npm, mhs.nama, "", ""])

    # Rapikan lebar kolom
    ws.column_dimensions['A'].width = 16
    ws.column_dimensions['B'].width = 30
    ws.column_dimensions['C'].width = 12
    ws.column_dimensions['D'].width = 30

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="template_impor_nilai.xlsx"'
    wb.save(response)
    return response


@login_required
def impor_nilai_excel(request):
    allowed_kelas = get_allowed_kelas(request.user)
    form = ImportExcelForm(request.POST or None, request.FILES or None, allowed_kelas=allowed_kelas)
    error_rows = []

    if request.method == "POST" and form.is_valid():
        quiz = form.cleaned_data['quiz']
        file_excel = form.cleaned_data['file_excel']

        try:
            wb = openpyxl.load_workbook(file_excel, data_only=True)
            ws = wb.active
        except Exception:
            messages.error(request, "File Excel tidak dapat dibaca atau rusak.")
            return redirect('grades:impor_nilai_excel')

        berhasil = 0
        # Peta mahasiswa di kelas terpilih untuk pencarian cepat
        mahasiswa_map = {
            m.npm: m for m in Mahasiswa.objects.filter(kelas=quiz.kelas)
        }

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or all(cell is None or str(cell).strip() == "" for cell in row):
                continue  # Lewati baris yang benar-benar kosong

            raw_npm = row[0] if len(row) > 0 else None
            raw_nilai = row[2] if len(row) > 2 else None
            raw_catatan = row[3] if len(row) > 3 else ""

            # Normalisasi NPM (antisipasi Excel menyimpan angka sebagai int/float)
            if raw_npm is None or str(raw_npm).strip() == "":
                error_rows.append(f"Baris {row_idx}: Kolom NPM kosong.")
                continue
            npm = str(int(raw_npm)) if isinstance(raw_npm, (int, float)) else str(raw_npm).strip()

            mahasiswa = mahasiswa_map.get(npm)
            if not mahasiswa:
                error_rows.append(
                    f"Baris {row_idx} (NPM {npm}): Mahasiswa tidak terdaftar di kelas {quiz.kelas.nama_kelas}."
                )
                continue

            # Validasi nilai angka 0 - 100
            if raw_nilai is None or str(raw_nilai).strip() == "":
                error_rows.append(f"Baris {row_idx} (NPM {npm}): Nilai kosong.")
                continue
            try:
                nilai = Decimal(str(raw_nilai).strip())
            except InvalidOperation:
                error_rows.append(f"Baris {row_idx} (NPM {npm}): Nilai '{raw_nilai}' bukan angka valid.")
                continue

            if nilai < Decimal("0") or nilai > Decimal("100"):
                error_rows.append(f"Baris {row_idx} (NPM {npm}): Nilai {nilai} di luar rentang 0–100.")
                continue

            catatan = str(raw_catatan).strip() if raw_catatan is not None else ""

            NilaiQuiz.objects.update_or_create(
                mahasiswa=mahasiswa,
                quiz=quiz,
                defaults={
                    'nilai': nilai,
                    'catatan_appeal': catatan,
                }
            )
            berhasil += 1

        if berhasil > 0:
            messages.success(
                request,
                f"Berhasil mengimpor {berhasil} data nilai untuk [{quiz.get_tipe_display()}] {quiz.judul}."
            )
        if not error_rows and berhasil > 0:
            return redirect('grades:daftar_nilai')

    return render(request, 'grades/impor_excel.html', {
        'form': form,
        'allowed_kelas': allowed_kelas,
        'error_rows': error_rows,
    })