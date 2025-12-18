const form = document.getElementById("uploadForm");
const statusEl = document.getElementById("status");
const previewEl = document.getElementById("preview");
const warningsEl = document.getElementById("warnings");
const exportApkgBtn = document.getElementById("exportApkg");
const exportAnkiBtn = document.getElementById("exportAnki");
const deckNameInput = document.getElementById("deckName");
const tagsInput = document.getElementById("tagsInput");

const state = {
  sessionId: null,
  deckName: "",
  totalCards: 0,
};

function setStatus(msg, tone = "info") {
  statusEl.textContent = msg || "";
  statusEl.className = `text-sm ${tone === "error" ? "text-rose-300" : "text-slate-200"}`;
}

function parseTags(raw) {
  if (!raw) return [];
  return raw
    .split(/[,;\\s]+/)
    .map((t) => t.trim())
    .filter(Boolean);
}

function renderWarnings(list = []) {
  warningsEl.innerHTML = "";
  if (!list.length) return;
  list.forEach((w) => {
    const div = document.createElement("div");
    div.textContent = `⚠️ ${w}`;
    warningsEl.appendChild(div);
  });
}

function renderPreview(cards = []) {
  previewEl.innerHTML = "";
  if (!cards.length) {
    previewEl.innerHTML = '<p class="text-slate-400 text-sm">尚无预览，请先上传素材并生成。</p>';
    return;
  }
  cards.forEach((card) => {
    const el = document.createElement("div");
    el.className = "rounded-xl border border-slate-700 bg-slate-800/40 p-4 space-y-2";
    el.innerHTML = `
      <div class="flex items-center justify-between text-xs text-slate-400">
        <span>#${card.index} | ${card.start}s - ${card.end}s</span>
        <span>${(card.tags || []).join(", ")}</span>
      </div>
      <audio controls class="w-full">
        <source src="${card.audio_url}" type="audio/mpeg">
        Your browser does not support audio.
      </audio>
      <div class="space-y-1">
        <div class="text-sm text-emerald-300">${card.english}</div>
        <div class="text-sm text-slate-200">${card.chinese || "<无翻译>"}</div>
      </div>
    `;
    previewEl.appendChild(el);
  });
}

function toggleActions(enabled) {
  exportApkgBtn.disabled = !enabled;
  exportAnkiBtn.disabled = !enabled;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setStatus("处理中，请稍候...");
  renderWarnings([]);
  toggleActions(false);

  const fd = new FormData(form);
  try {
    const res = await fetch("/api/prepare", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "处理失败");

    state.sessionId = data.session_id;
    state.deckName = data.deck_name;
    state.totalCards = data.total_cards;

    if (!deckNameInput.value) deckNameInput.value = data.deck_name;
    setStatus(`准备完成，共 ${data.total_cards} 张卡。`);
    renderWarnings(data.warnings || []);
    renderPreview(data.preview || []);
    toggleActions(true);
  } catch (err) {
    console.error(err);
    setStatus(err.message || "处理失败", "error");
    renderPreview([]);
  }
});

exportApkgBtn.addEventListener("click", async () => {
  if (!state.sessionId) {
    setStatus("请先生成预览。", "error");
    return;
  }
  setStatus("正在导出 apkg...");
  const payload = {
    session_id: state.sessionId,
    deck_name: deckNameInput.value || state.deckName,
    tags: parseTags(tagsInput.value),
  };
  try {
    const res = await fetch("/api/export/apkg", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "导出失败");
    setStatus(`导出完成：${data.deck_name}，正在下载...`);
    window.location.href = data.download_url;
  } catch (err) {
    console.error(err);
    setStatus(err.message || "导出失败", "error");
  }
});

exportAnkiBtn.addEventListener("click", async () => {
  if (!state.sessionId) {
    setStatus("请先生成预览。", "error");
    return;
  }
  setStatus("推送到 AnkiConnect...");
  const payload = {
    session_id: state.sessionId,
    deck_name: deckNameInput.value || state.deckName,
    tags: parseTags(tagsInput.value),
  };
  try {
    const res = await fetch("/api/export/ankiconnect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "推送失败");
    setStatus(`推送成功：${data.deck_name}，共 ${data.total_cards} 张卡。`);
  } catch (err) {
    console.error(err);
    setStatus(err.message || "推送失败", "error");
  }
});

renderPreview([]);
toggleActions(false);
