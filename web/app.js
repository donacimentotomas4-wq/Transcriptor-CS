const state = {
  selectedFile: null,
  currentJobId: null,
  currentResult: null,
  pollTimer: null,
  hardware: null,
  latestRelease: null,
  updatePollTimer: null,
};

const els = {
  form: document.getElementById("transcribe-form"),
  dropzone: document.getElementById("dropzone"),
  fileInput: document.getElementById("audio-file"),
  dropzoneLabel: document.getElementById("dropzone-label"),
  dialectGrid: document.getElementById("dialect-grid"),
  modelSelect: document.getElementById("model-select"),
  customRepoField: document.getElementById("custom-repo-field"),
  customRepo: document.getElementById("custom-repo"),
  enhanceWhatsapp: document.getElementById("enhance-whatsapp"),
  enableDiarization: document.getElementById("enable-diarization"),
  perTurnMode: document.getElementById("per-turn-mode"),
  perTurnRow: document.getElementById("per-turn-row"),
  diarizationOpts: document.getElementById("diarization-opts"),
  numSpeakers: document.getElementById("num-speakers"),
  mergeSpeakers: document.getElementById("merge-speakers"),
  customTerms: document.getElementById("custom-terms"),
  customContext: document.getElementById("custom-context"),
  llmProvider: document.getElementById("llm-provider"),
  llmKeyField: document.getElementById("llm-key-field"),
  llmApiKey: document.getElementById("llm-api-key"),
  llmModelField: document.getElementById("llm-model-field"),
  llmModel: document.getElementById("llm-model"),
  llmUrlField: document.getElementById("llm-url-field"),
  llmBaseUrl: document.getElementById("llm-base-url"),
  submitBtn: document.getElementById("submit-btn"),

  emptyState: document.getElementById("empty-state"),
  progressPanel: document.getElementById("progress-panel"),
  progressPct: document.getElementById("progress-pct"),
  progressBar: document.getElementById("progress-bar"),
  progressMessage: document.getElementById("progress-message"),
  errorBox: document.getElementById("error-box"),
  resultContainer: document.getElementById("result-container"),

  resFilename: document.getElementById("res-filename"),
  resMeta: document.getElementById("res-meta"),
  warningsBox: document.getElementById("warnings-box"),
  audioPlayer: document.getElementById("audio-player"),
  speakerBar: document.getElementById("speaker-bar"),
  speakerInputs: document.getElementById("speaker-inputs"),
  applySpeakersBtn: document.getElementById("apply-speakers-btn"),
  transcriptList: document.getElementById("transcript-list"),
  rawList: document.getElementById("raw-list"),
  summaryCard: document.getElementById("summary-card"),
  summaryText: document.getElementById("summary-text"),
  neutralCard: document.getElementById("neutral-card"),
  neutralText: document.getElementById("neutral-text"),
  slangList: document.getElementById("slang-list"),
  reprocessLlmBtn: document.getElementById("reprocess-llm-btn"),
  correctionsBlock: document.getElementById("corrections-block"),
  correctionsList: document.getElementById("corrections-list"),
  copyBtn: document.getElementById("copy-btn"),

  hwPill: document.getElementById("hw-pill"),
  versionPill: document.getElementById("version-pill"),
  applyHwBtn: document.getElementById("apply-hw-btn"),
  hwModelWarning: document.getElementById("hw-model-warning"),

  openUpdateBtn: document.getElementById("open-update-btn"),
  closeUpdateBtn: document.getElementById("close-update-btn"),
  updateModal: document.getElementById("update-modal"),
  updCurrentVer: document.getElementById("upd-current-ver"),
  updRepoInput: document.getElementById("upd-repo-input"),
  updCheckBtn: document.getElementById("upd-check-btn"),
  updStatusBox: document.getElementById("upd-status-box"),
  updReleaseCard: document.getElementById("upd-release-card"),
  updReleaseTitle: document.getElementById("upd-release-title"),
  updReleaseSize: document.getElementById("upd-release-size"),
  updReleaseNotes: document.getElementById("upd-release-notes"),
  updDownloadProgress: document.getElementById("upd-download-progress"),
  updProgressBar: document.getElementById("upd-progress-bar"),
  updProgressMsg: document.getElementById("upd-progress-msg"),
  updInstallBtn: document.getElementById("upd-install-btn"),
  updReleaseLink: document.getElementById("upd-release-link"),
  updLocalRow: document.getElementById("upd-local-row"),
  updLocalBtn: document.getElementById("upd-local-btn"),
};

function fmtTime(sec) {
  const s = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(rem)}` : `${pad(m)}:${pad(rem)}`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function setFile(file) {
  if (!file) return;
  state.selectedFile = file;
  const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
  els.dropzoneLabel.innerHTML = `<strong>${escapeHtml(file.name)}</strong> (${sizeMb} MB)`;
}

// Dropzone
els.dropzone.addEventListener("click", () => els.fileInput.click());
els.fileInput.addEventListener("change", (e) => setFile(e.target.files[0]));
els.dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropzone.classList.add("dragover");
});
els.dropzone.addEventListener("dragleave", () => els.dropzone.classList.remove("dragover"));
els.dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length) setFile(e.dataTransfer.files[0]);
});

// Dialect toggles
els.dialectGrid.querySelectorAll(".dialect-chip").forEach((chip) => {
  const cb = chip.querySelector("input");
  chip.addEventListener("click", (e) => {
    e.preventDefault();
    cb.checked = !cb.checked;
    chip.classList.toggle("active", cb.checked);
  });
});

// Model custom toggle & RAM check
function refreshModelRamWarning() {
  const hw = state.hardware;
  if (!hw) return;
  const key = els.modelSelect.value;
  const minMap = hw.model_min_ram_gb || {};
  const needed = minMap[key] || 3.0;

  let msg = "";
  if (hw.total_ram_gb < needed + 2.0) {
    msg = `⚠️ Tu PC tiene ${hw.total_ram_gb} GB de RAM total y '${key}' suele necesitar ~${needed} GB libres. Recomendado: ${hw.recommended_model}.`;
  } else if (hw.avail_ram_gb < needed) {
    msg = `⚠️ Tienes ${hw.avail_ram_gb} GB de RAM libre ahora mismo y '${key}' requiere ~${needed} GB. Cierra otras apps o usa '${hw.recommended_model}'.`;
  }

  if (msg) {
    els.hwModelWarning.textContent = msg;
    els.hwModelWarning.classList.remove("hidden");
  } else {
    els.hwModelWarning.classList.add("hidden");
  }

  els.applyHwBtn.classList.toggle(
    "hidden",
    key === hw.recommended_model && els.perTurnMode.checked === Boolean(hw.recommended_per_turn)
  );
}

els.modelSelect.addEventListener("change", () => {
  els.customRepoField.classList.toggle("hidden", els.modelSelect.value !== "custom");
  refreshModelRamWarning();
});

els.perTurnMode.addEventListener("change", refreshModelRamWarning);

els.applyHwBtn.addEventListener("click", () => {
  if (!state.hardware) return;
  els.modelSelect.value = state.hardware.recommended_model;
  els.perTurnMode.checked = Boolean(state.hardware.recommended_per_turn);
  els.customRepoField.classList.add("hidden");
  refreshModelRamWarning();
});

async function initAppConfig() {
  try {
    const resp = await fetch("/api/config");
    if (!resp.ok) return;
    const cfg = await resp.json();

    if (cfg.version) {
      els.versionPill.textContent = `v${cfg.version}`;
      els.updCurrentVer.textContent = `v${cfg.version}`;
    }
    if (cfg.github_repo) {
      els.updRepoInput.value = cfg.github_repo;
    }
    if (cfg.hardware) {
      state.hardware = cfg.hardware;
      els.hwPill.textContent = cfg.hardware.summary_text;
      els.hwPill.title = `${cfg.hardware.cpu_name} · Dispositivo: ${cfg.hardware.recommended_device.toUpperCase()} · Beam: ${cfg.hardware.recommended_beam_size}`;

      // Aplicar perfil automático recomendado al abrir la app
      if (Array.from(els.modelSelect.options).some((o) => o.value === cfg.hardware.recommended_model)) {
        els.modelSelect.value = cfg.hardware.recommended_model;
      }
      els.perTurnMode.checked = Boolean(cfg.hardware.recommended_per_turn);
      refreshModelRamWarning();
    }
  } catch {
    els.hwPill.textContent = "Modo local";
  }
}

initAppConfig();

// Diarization toggle
els.enableDiarization.addEventListener("change", () => {
  els.diarizationOpts.classList.toggle("hidden", !els.enableDiarization.checked);
  els.perTurnRow.classList.toggle("hidden", !els.enableDiarization.checked);
});

// LLM provider dynamic fields
function syncLlmFields() {
  const p = els.llmProvider.value;
  els.llmKeyField.classList.toggle("hidden", p !== "gemini" && p !== "openai");
  els.llmModelField.classList.toggle("hidden", p === "none");
  els.llmUrlField.classList.toggle("hidden", p !== "ollama" && p !== "openai");

  if (p === "gemini") {
    els.llmModel.placeholder = "gemini-helium (o gemini-3.5-flash-lite)";
    if (!els.llmModel.value) els.llmModel.value = "gemini-helium";
  } else if (p === "ollama") {
    els.llmModel.placeholder = "llama3.1 / qwen2.5:7b / gemma3";
    els.llmBaseUrl.placeholder = "http://localhost:11434";
    if (!els.llmBaseUrl.value) els.llmBaseUrl.value = "http://localhost:11434";
    if (!els.llmModel.value || els.llmModel.value === "gemini-helium") els.llmModel.value = "llama3.1";
  } else if (p === "openai") {
    els.llmModel.placeholder = "gpt-4o-mini";
    els.llmBaseUrl.placeholder = "https://api.openai.com/v1";
    if (!els.llmBaseUrl.value) els.llmBaseUrl.value = "https://api.openai.com/v1";
    if (!els.llmModel.value || els.llmModel.value === "gemini-helium") els.llmModel.value = "gpt-4o-mini";
  }
}
els.llmProvider.addEventListener("change", syncLlmFields);
syncLlmFields();

// Tabs
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

function getSelectedDialects() {
  return Array.from(els.dialectGrid.querySelectorAll("input:checked")).map((i) => i.value);
}

function showError(msg) {
  els.errorBox.textContent = msg;
  els.errorBox.classList.remove("hidden");
}

function clearError() {
  els.errorBox.classList.add("hidden");
  els.errorBox.textContent = "";
}

// Submit transcription
els.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  if (!state.selectedFile) {
    showError("Selecciona primero un archivo de audio (.ogg, .m4a, .mp3, .wav, etc.).");
    return;
  }

  const dialects = getSelectedDialects();
  if (!dialects.length) {
    showError("Selecciona al menos un país/dialecto.");
    return;
  }

  const formData = new FormData();
  formData.append("file", state.selectedFile);
  formData.append("dialects", dialects.join(","));
  formData.append("model_key", els.modelSelect.value);
  formData.append("custom_repo", els.customRepo.value.trim());
  formData.append("enhance_whatsapp", String(els.enhanceWhatsapp.checked));
  formData.append("enable_diarization", String(els.enableDiarization.checked));
  formData.append("per_turn_mode", String(els.perTurnMode.checked));
  formData.append("num_speakers", els.numSpeakers.value);
  formData.append("merge_speakers", String(els.mergeSpeakers.checked));
  formData.append("custom_terms", els.customTerms.value.trim());
  formData.append("custom_context", els.customContext.value.trim());
  formData.append("llm_provider", els.llmProvider.value);
  formData.append("llm_api_key", els.llmApiKey.value.trim());
  formData.append("llm_model", els.llmModel.value.trim());
  formData.append("llm_base_url", els.llmBaseUrl.value.trim());

  els.submitBtn.disabled = true;
  els.emptyState.classList.add("hidden");
  els.resultContainer.classList.add("hidden");
  els.progressPanel.classList.remove("hidden");
  els.progressBar.style.width = "4%";
  els.progressPct.textContent = "4%";
  els.progressMessage.textContent = "Subiendo audio al servidor local...";

  try {
    const resp = await fetch("/api/transcribe", { method: "POST", body: formData });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo iniciar la transcripción.");

    state.currentJobId = data.job_id;
    startPolling(data.job_id);
  } catch (err) {
    els.submitBtn.disabled = false;
    els.progressPanel.classList.add("hidden");
    showError(err.message);
  }
});

function startPolling(jobId) {
  if (state.pollTimer) clearInterval(state.pollTimer);
  state.pollTimer = setInterval(async () => {
    try {
      const resp = await fetch(`/api/jobs/${jobId}`);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Error consultando el estado.");

      const pct = Math.min(100, Math.max(0, data.progress || 0));
      els.progressBar.style.width = `${pct}%`;
      els.progressPct.textContent = `${pct}%`;
      els.progressMessage.textContent = data.message || "Procesando...";

      if (data.status === "completed") {
        clearInterval(state.pollTimer);
        els.submitBtn.disabled = false;
        els.progressPanel.classList.add("hidden");
        renderResult(data.result);
      } else if (data.status === "error") {
        clearInterval(state.pollTimer);
        els.submitBtn.disabled = false;
        els.progressPanel.classList.add("hidden");
        showError(data.error || "Ocurrió un error al procesar el audio.");
      }
    } catch (err) {
      clearInterval(state.pollTimer);
      els.submitBtn.disabled = false;
      els.progressPanel.classList.add("hidden");
      showError(err.message);
    }
  }, 900);
}

function renderSegments(container, segments, speakerIndexMap) {
  container.innerHTML = "";
  if (!segments || !segments.length) {
    container.innerHTML = `<div class="progress-hint">No se detectó voz en el audio.</div>`;
    return;
  }

  for (const seg of segments) {
    const spk = seg.speaker || "Hablante 1";
    const spkClass = `spk-${(speakerIndexMap.get(spk) ?? 0) % 5}`;
    const row = document.createElement("div");
    row.className = "seg-row";
    row.innerHTML = `
      <button type="button" class="seg-time" title="Escuchar desde aquí">${fmtTime(seg.start)}</button>
      <div>
        <span class="seg-speaker ${spkClass}">${escapeHtml(spk)}</span>
        <div class="seg-text">${escapeHtml(seg.text)}</div>
      </div>
    `;
    row.querySelector(".seg-time").addEventListener("click", () => {
      els.audioPlayer.currentTime = Math.max(0, Number(seg.start) || 0);
      els.audioPlayer.play().catch(() => {});
    });
    container.appendChild(row);
  }
}

function renderResult(res) {
  state.currentResult = res;
  els.resultContainer.classList.remove("hidden");
  els.resFilename.textContent = res.filename || "Transcripción";

  const dur = res.audio_meta?.duration_sec ?? res.asr_meta?.duration ?? 0;
  els.resMeta.textContent =
    `Duración: ${fmtTime(dur)} · Tiempo de proceso: ${res.elapsed_sec}s · ` +
    `Modelo: ${res.asr_meta?.model_repo || ""} · Dialectos: ${(res.dialects || []).join(", ")} · ` +
    `Post-proceso: ${res.provider_used}`;

  if (res.warnings && res.warnings.length) {
    els.warningsBox.innerHTML = res.warnings.map((w) => `<div>⚠️ ${escapeHtml(w)}</div>`).join("");
    els.warningsBox.classList.remove("hidden");
  } else {
    els.warningsBox.classList.add("hidden");
  }

  // Audio player
  const audioUrl = `/api/jobs/${res.job_id}/audio`;
  if (!els.audioPlayer.src.endsWith(audioUrl)) {
    els.audioPlayer.src = audioUrl;
  }

  // Speaker color index + rename inputs
  const speakerIndexMap = new Map();
  (res.speakers || []).forEach((s, i) => speakerIndexMap.set(s, i));

  if (res.speakers && res.speakers.length > 0) {
    els.speakerBar.classList.remove("hidden");
    els.speakerInputs.innerHTML = "";
    res.speakers.forEach((spk) => {
      const inp = document.createElement("input");
      inp.type = "text";
      inp.className = "speaker-input";
      inp.value = spk;
      inp.dataset.original = spk;
      inp.title = `Renombrar ${spk}`;
      els.speakerInputs.appendChild(inp);
    });
  } else {
    els.speakerBar.classList.add("hidden");
  }

  renderSegments(els.transcriptList, res.corrected_segments, speakerIndexMap);
  renderSegments(els.rawList, res.raw_segments, speakerIndexMap);

  // Comprehension tab
  if (res.summary) {
    els.summaryText.textContent = res.summary;
    els.summaryCard.classList.remove("hidden");
  } else {
    els.summaryCard.classList.add("hidden");
  }

  if (res.neutral_version) {
    els.neutralText.textContent = res.neutral_version;
    els.neutralCard.classList.remove("hidden");
  } else {
    els.neutralCard.classList.add("hidden");
  }

  els.reprocessLlmBtn.classList.toggle("hidden", els.llmProvider.value === "none");

  els.slangList.innerHTML = "";
  if (res.slang_notes && res.slang_notes.length) {
    for (const item of res.slang_notes) {
      const card = document.createElement("div");
      card.className = "slang-card";
      card.innerHTML = `
        <div>
          <span class="slang-term">${escapeHtml(item.term)}</span>
          <span class="slang-region">${escapeHtml(item.region || "")}</span>
        </div>
        <div class="slang-meaning">${escapeHtml(item.meaning || "")}</div>
      `;
      els.slangList.appendChild(card);
    }
  } else {
    els.slangList.innerHTML = `<div class="progress-hint">No se detectaron modismos del glosario en este audio. Puedes activar el paso opcional de LLM (Gemini u Ollama) para análisis contextual profundo.</div>`;
  }

  // Corrections
  if (res.corrections && res.corrections.length) {
    els.correctionsBlock.classList.remove("hidden");
    els.correctionsList.innerHTML = res.corrections
      .map(
        (c) => `
      <div class="corr-item">
        <span class="corr-orig">${escapeHtml(c.original)}</span>
        → <span class="corr-new">${escapeHtml(c.corrected)}</span>
        <span class="corr-reason">${escapeHtml(c.reason || "")}</span>
      </div>`
      )
      .join("");
  } else {
    els.correctionsBlock.classList.add("hidden");
  }
}

// Rename speakers
els.applySpeakersBtn.addEventListener("click", async () => {
  if (!state.currentJobId) return;
  const mapping = {};
  els.speakerInputs.querySelectorAll(".speaker-input").forEach((inp) => {
    const orig = inp.dataset.original;
    const next = inp.value.trim();
    if (orig && next && orig !== next) mapping[orig] = next;
  });
  if (!Object.keys(mapping).length) return;

  try {
    const resp = await fetch(`/api/jobs/${state.currentJobId}/rename-speakers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mapping }),
    });
    const updated = await resp.json();
    if (!resp.ok) throw new Error(updated.detail || "No se pudo renombrar.");
    renderResult(updated);
  } catch (err) {
    showError(err.message);
  }
});

// Reprocess LLM on existing transcript without re-transcribing
els.reprocessLlmBtn.addEventListener("click", async () => {
  if (!state.currentJobId) return;
  if (els.llmProvider.value === "none") {
    showError("Elige primero Gemini, Ollama u OpenAI en el paso 5 del panel izquierdo.");
    return;
  }
  clearError();
  els.reprocessLlmBtn.disabled = true;
  els.reprocessLlmBtn.textContent = "Analizando...";
  try {
    const resp = await fetch(`/api/jobs/${state.currentJobId}/reprocess-llm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dialects: getSelectedDialects(),
        llm_provider: els.llmProvider.value,
        llm_api_key: els.llmApiKey.value.trim(),
        llm_model: els.llmModel.value.trim(),
        llm_base_url: els.llmBaseUrl.value.trim(),
        custom_context: els.customContext.value.trim(),
      }),
    });
    const updated = await resp.json();
    if (!resp.ok) throw new Error(updated.detail || "Error al reprocesar.");
    renderResult(updated);
  } catch (err) {
    showError(err.message);
  } finally {
    els.reprocessLlmBtn.disabled = false;
    els.reprocessLlmBtn.textContent = "Analizar ahora con LLM configurado";
  }
});

els.llmProvider.addEventListener("change", () => {
  if (state.currentResult) {
    els.reprocessLlmBtn.classList.toggle("hidden", els.llmProvider.value === "none");
  }
});

// Copy & export
els.copyBtn.addEventListener("click", async () => {
  if (!state.currentResult) return;
  const text = (state.currentResult.corrected_segments || [])
    .map((s) => `[${fmtTime(s.start)}] ${s.speaker}: ${s.text}`)
    .join("\n");
  await navigator.clipboard.writeText(text);
  const prev = els.copyBtn.textContent;
  els.copyBtn.textContent = "Copiado ✓";
  setTimeout(() => (els.copyBtn.textContent = prev), 1500);
});

document.querySelectorAll("[data-export]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    if (!state.currentJobId) return;
    const fmt = btn.dataset.export;
    const url = `/api/jobs/${state.currentJobId}/export/${fmt}?variant=corrected`;

    // En la app de escritorio (pywebview), abrir diálogo nativo "Guardar como..."
    if (window.pywebview && window.pywebview.api && window.pywebview.api.save_export) {
      try {
        const resp = await fetch(url);
        if (!resp.ok) throw new Error("No se pudo generar el archivo.");
        const content = await resp.text();
        const stem = (state.currentResult?.filename || "transcripcion").replace(/\.[^.]+$/, "");
        await window.pywebview.api.save_export(`${stem}.${fmt}`, fmt, content);
      } catch (err) {
        showError(err.message);
      }
      return;
    }

    window.location.href = url;
  });
});

// ==================== Actualizador manual (GitHub Releases) ====================
function showUpdateStatus(msg, type = "") {
  els.updStatusBox.textContent = msg;
  els.updStatusBox.className = `upd-status-box ${type}`.trim();
  els.updStatusBox.classList.remove("hidden");
}

function openUpdateModal() {
  els.updateModal.classList.remove("hidden");
  const hasDesktopBridge = Boolean(window.pywebview && window.pywebview.api && window.pywebview.api.install_local_update);
  els.updLocalRow.classList.toggle("hidden", !hasDesktopBridge);
}

function closeUpdateModal() {
  els.updateModal.classList.add("hidden");
}

els.openUpdateBtn.addEventListener("click", openUpdateModal);
els.closeUpdateBtn.addEventListener("click", closeUpdateModal);
els.updateModal.addEventListener("click", (e) => {
  if (e.target === els.updateModal) closeUpdateModal();
});

els.updCheckBtn.addEventListener("click", async () => {
  const repo = els.updRepoInput.value.trim();
  if (!repo) {
    showUpdateStatus("Ingresa tu repositorio de GitHub en formato 'usuario/repositorio'.", "err");
    return;
  }

  els.updCheckBtn.disabled = true;
  els.updReleaseCard.classList.add("hidden");
  showUpdateStatus("Consultando el último Release en GitHub...", "");

  try {
    const resp = await fetch("/api/updates/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo, save_repo: true }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo consultar GitHub.");

    state.latestRelease = data;
    els.updRepoInput.value = data.repo || repo;

    if (!data.update_available) {
      showUpdateStatus(
        `✓ Tienes la última versión instalada (actual: v${data.current_version} · último release en GitHub: v${data.latest_version}).`,
        "ok"
      );
      return;
    }

    showUpdateStatus(
      `Nueva versión disponible: v${data.latest_version} (instalada: v${data.current_version}).`,
      "ok"
    );
    els.updReleaseTitle.textContent = `${data.release_name || "v" + data.latest_version}`;
    const sizeMb = data.asset_size_bytes ? `${(data.asset_size_bytes / (1024 * 1024)).toFixed(1)} MB` : "";
    const shaTag = data.expected_sha256 ? " · SHA-256 ✓" : "";
    els.updReleaseSize.textContent = `${sizeMb}${shaTag}`.trim() || "GitHub Release";
    els.updReleaseNotes.textContent = data.release_notes || "Sin notas de cambios publicadas.";
    els.updReleaseLink.href = data.release_url;
    els.updDownloadProgress.classList.add("hidden");

    if (data.asset_url) {
      els.updInstallBtn.classList.remove("hidden");
      els.updInstallBtn.disabled = false;
    } else {
      els.updInstallBtn.classList.add("hidden");
      showUpdateStatus(
        `Se encontró v${data.latest_version}, pero ese Release no contiene un instalador .exe adjunto. Puedes abrirlo en GitHub.`,
        "err"
      );
    }

    els.updReleaseCard.classList.remove("hidden");
  } catch (err) {
    showUpdateStatus(err.message, "err");
  } finally {
    els.updCheckBtn.disabled = false;
  }
});

els.updInstallBtn.addEventListener("click", async () => {
  const rel = state.latestRelease;
  if (!rel || !rel.asset_url) return;

  els.updInstallBtn.disabled = true;
  els.updCheckBtn.disabled = true;
  els.updDownloadProgress.classList.remove("hidden");
  els.updProgressBar.style.width = "2%";
  els.updProgressMsg.textContent = "Iniciando descarga desde GitHub...";

  try {
    const resp = await fetch("/api/updates/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        asset_url: rel.asset_url,
        asset_name: rel.asset_name,
        expected_sha256: rel.expected_sha256 || "",
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "No se pudo iniciar la descarga.");

    if (state.updatePollTimer) clearInterval(state.updatePollTimer);
    state.updatePollTimer = setInterval(async () => {
      try {
        const sResp = await fetch("/api/updates/status");
        const st = await sResp.json();
        const pct = Math.min(100, Math.max(0, st.progress || 0));
        els.updProgressBar.style.width = `${pct}%`;
        els.updProgressMsg.textContent = st.message || "Descargando...";

        if (st.status === "installing") {
          clearInterval(state.updatePollTimer);
          showUpdateStatus("Instalando actualización... la ventana se cerrará y volverá a abrir automáticamente.", "ok");
        } else if (st.status === "error") {
          clearInterval(state.updatePollTimer);
          els.updInstallBtn.disabled = false;
          els.updCheckBtn.disabled = false;
          showUpdateStatus(st.error || "Error durante la descarga.", "err");
        }
      } catch {
        // Es normal perder conexión justo cuando la app se cierra para instalar
        clearInterval(state.updatePollTimer);
      }
    }, 600);
  } catch (err) {
    els.updInstallBtn.disabled = false;
    els.updCheckBtn.disabled = false;
    showUpdateStatus(err.message, "err");
  }
});

els.updLocalBtn.addEventListener("click", async () => {
  if (!window.pywebview?.api?.install_local_update) return;
  try {
    const res = await window.pywebview.api.install_local_update();
    if (res && res.ok) {
      showUpdateStatus("Iniciando instalador seleccionado... esta ventana se cerrará automáticamente.", "ok");
    } else if (res && res.error) {
      showUpdateStatus(res.error, "err");
    }
  } catch (err) {
    showUpdateStatus(err.message || "No se pudo abrir el instalador local.", "err");
  }
});
