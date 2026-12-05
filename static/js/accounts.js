/**
 * Interaksi UI modul autentikasi SiRekap (bebas inline handler).
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Pengalih peran pada halaman registrasi (Mahasiswa vs Asisten Dosen)
    const roleHidden = document.getElementById("id_account_type");
    const roleTabs = document.querySelectorAll("[data-role-tab]");
    const studentFields = document.getElementById("registerStudentCodeGroup");
    const assistantFields = document.getElementById("registerAssistantCodeGroup");
    const registerSubmitBtn = document.getElementById("registerSubmitBtn");

    function activateRoleTab(roleValue) {
      if (!roleHidden) return;
      roleHidden.value = roleValue;
      roleTabs.forEach(function (tab) {
        const isActive = tab.getAttribute("data-role-tab") === roleValue;
        tab.classList.toggle("active", isActive);
        tab.setAttribute("aria-selected", isActive ? "true" : "false");
      });
      if (studentFields) {
        studentFields.classList.toggle("d-none", roleValue !== "mahasiswa");
      }
      if (assistantFields) {
        assistantFields.classList.toggle("d-none", roleValue !== "asisten_dosen");
      }
      if (registerSubmitBtn) {
        registerSubmitBtn.textContent =
          roleValue === "asisten_dosen"
            ? "Verifikasi & Daftar Asisten Dosen"
            : "Daftar sebagai Mahasiswa";
      }
    }

    if (roleHidden && roleTabs.length > 0) {
      roleTabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
          activateRoleTab(tab.getAttribute("data-role-tab"));
        });
      });
      activateRoleTab(roleHidden.value || "mahasiswa");
    }

    // 2. Salin kode kelas / undangan
    document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const code = btn.getAttribute("data-copy-code");
        if (!code || !navigator.clipboard) return;
        navigator.clipboard.writeText(code).then(function () {
          const original = btn.innerHTML;
          btn.textContent = "Tersalin";
          window.setTimeout(function () {
            btn.innerHTML = original;
          }, 1400);
        });
      });
    });

    // 3. Pengisian cepat akun demo pada mode pengembangan
    document.querySelectorAll("[data-fill-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const targetSelector = btn.getAttribute("data-fill-target");
        const fillValue = btn.getAttribute("data-fill-value") || "";
        const target = document.querySelector(targetSelector);
        if (target) {
          target.value = fillValue;
          target.focus();
        }
        const passTargetSel = btn.getAttribute("data-fill-pass-target");
        const passValue = btn.getAttribute("data-fill-pass-value");
        if (passTargetSel && passValue !== null) {
          const passTarget = document.querySelector(passTargetSel);
          if (passTarget) {
            passTarget.value = passValue;
          }
        }
      });
    });

    // 4. Modal konfirmasi Bootstrap untuk aksi keluar kelas & nonaktifkan akun
    const confirmModalEl = document.getElementById("srConfirmModal");
    const confirmTitleEl = document.getElementById("srConfirmTitle");
    const confirmMsgEl = document.getElementById("srConfirmMessage");
    const confirmProceedBtn = document.getElementById("srConfirmProceed");
    let pendingConfirmForm = null;

    if (confirmModalEl && confirmProceedBtn && typeof bootstrap !== "undefined") {
      const confirmModal = bootstrap.Modal.getOrCreateInstance(confirmModalEl);

      confirmProceedBtn.addEventListener("click", function () {
        if (!pendingConfirmForm) return;
        const formToSubmit = pendingConfirmForm;
        pendingConfirmForm = null;
        formToSubmit.dataset.confirmed = "true";
        confirmModal.hide();
        formToSubmit.submit();
      });

      confirmModalEl.addEventListener("hidden.bs.modal", function () {
        pendingConfirmForm = null;
      });

      document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
          if (form.dataset.confirmed === "true") {
            return;
          }
          const msg = form.getAttribute("data-confirm");
          if (!msg) return;
          event.preventDefault();
          pendingConfirmForm = form;
          if (confirmTitleEl) {
            confirmTitleEl.textContent = form.getAttribute("data-confirm-title") || "Konfirmasi Tindakan";
          }
          if (confirmMsgEl) {
            confirmMsgEl.textContent = msg;
          }
          confirmProceedBtn.textContent = form.getAttribute("data-confirm-btn") || "Ya, Lanjutkan";
          confirmModal.show();
        });
      });
    } else {
      document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
          const msg = form.getAttribute("data-confirm");
          if (msg && !window.confirm(msg)) {
            event.preventDefault();
          }
        });
      });
    }
  });
})();
