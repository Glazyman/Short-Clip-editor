let lastJobId = null;
/** @type {File[]} */
let stagedVideoFiles = [];
let isProcessing = false;

const drop = document.getElementById("drop");
const fileInput = document.getElementById("file");
const browse = document.getElementById("browse");
const stagedWrap = document.getElementById("stagedWrap");
const stagedList = document.getElementById("stagedList");
const runBtn = document.getElementById("runBtn");
const clearStagedBtn = document.getElementById("clearStagedBtn");
const progress = document.getElementById("progress");
const result = document.getElementById("result");
const captionEl = document.getElementById("caption");
const instructionsEl = document.getElementById("instructions");
const socialStatus = document.getElementById("social-status");
const aspectEl = document.getElementById("aspect");
const customSizeEl = document.getElementById("customSize");
const twEl = document.getElementById("tw");
const thEl = document.getElementById("th");
const musicModeEl = document.getElementById("musicMode");
const musicLibraryEl = document.getElementById("musicLibrary");
const musicFileEl = document.getElementById("musicFile");
const reprocessBtn = document.getElementById("reprocessBtn");
const externalHint = document.getElementById("externalEditHint");

function isVideoFile(f) {
  return (
    (f.type && f.type.startsWith("video/")) ||
    /\.(mp4|mov|webm|mkv)$/i.test(f.name || "")
  );
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

/** Display names for OAuth platforms (matches /api/social/status keys). */
const PLATFORM_LABELS = {
  youtube: "YouTube",
  tiktok: "TikTok",
  instagram: "Instagram",
  linkedin: "LinkedIn",
  twitter: "X (Twitter)",
};

function showParamsFromUrl() {
  const u = new URL(window.location.href);
  const err = u.searchParams.get("oauth_error");
  const ok = u.searchParams.get("connected");
  if (err) alert("OAuth: " + decodeURIComponent(err));
  if (ok) alert("Connected: " + ok);
  if (err || ok) window.history.replaceState({}, "", u.pathname);
}

function syncAspectUi() {
  const custom = aspectEl.value === "custom";
  customSizeEl.classList.toggle("hidden", !custom);
}

function syncMusicUi() {
  const m = musicModeEl.value;
  musicLibraryEl.classList.toggle("hidden", m !== "library");
  musicFileEl.classList.toggle("hidden", m !== "upload");
  if (m !== "upload") {
    musicFileEl.value = "";
  }
}

aspectEl.addEventListener("change", syncAspectUi);
musicModeEl.addEventListener("change", syncMusicUi);

async function loadMusicList() {
  try {
    const r = await fetch("/api/music/list");
    const data = await r.json();
    musicLibraryEl.innerHTML = '<option value="">— Select a track —</option>';
    for (const name of data.files || []) {
      const o = document.createElement("option");
      o.value = name;
      o.textContent = name;
      musicLibraryEl.appendChild(o);
    }
  } catch (_) {
    musicLibraryEl.innerHTML = '<option value="">(could not load list)</option>';
  }
}

function renderOAuthRedirects(data) {
  const listEl = document.getElementById("oauthRedirectList");
  const baseEl = document.getElementById("socialPublicBaseUrl");
  if (baseEl && data.public_base_url) {
    baseEl.textContent = data.public_base_url;
  }
  if (!listEl || !data.oauth_redirects) return;
  listEl.innerHTML = "";
  for (const [platform, url] of Object.entries(data.oauth_redirects)) {
    const li = document.createElement("li");
    li.className = "oauth-uri-row";
    const head = document.createElement("div");
    head.className = "oauth-uri-head";
    const lab = document.createElement("span");
    lab.className = "oauth-platform";
    lab.textContent = PLATFORM_LABELS[platform] || platform;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn-copy-uri";
    btn.textContent = "Copy";
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(url);
        btn.textContent = "Copied";
        setTimeout(() => {
          btn.textContent = "Copy";
        }, 1600);
      } catch {
        prompt("Copy this URL:", url);
      }
    });
    head.appendChild(lab);
    head.appendChild(btn);
    const code = document.createElement("code");
    code.className = "oauth-url";
    code.textContent = url;
    li.appendChild(head);
    li.appendChild(code);
    listEl.appendChild(li);
  }
}

async function loadSocial() {
  const r = await fetch("/api/social/status");
  const data = await r.json();
  renderOAuthRedirects(data);
  socialStatus.innerHTML = "";
  for (const a of data.accounts) {
    const row = document.createElement("div");
    row.className = "social-row";
    const left = document.createElement("div");
    const label = PLATFORM_LABELS[a.platform] || a.platform;
    const statusLabel = a.configured
      ? a.connected
        ? "Connected"
        : "Not connected"
      : "Needs API keys";
    left.innerHTML = `<strong>${escapeHtml(label)}</strong> <span class="social-status-pill ${a.connected ? "is-connected" : ""}">${escapeHtml(statusLabel)}</span>`;
    const right = document.createElement("div");
    right.className = "social-row-actions";
    if (a.configured) {
      if (a.connected) {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = "Disconnect";
        b.addEventListener("click", async () => {
          await fetch(`/api/social/${a.platform}/disconnect`, { method: "POST" });
          loadSocial();
        });
        right.appendChild(b);
      } else {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "primary";
        b.textContent = "Connect account";
        b.addEventListener("click", () => {
          window.location.href = `/api/social/${a.platform}/authorize`;
        });
        right.appendChild(b);
      }
    } else {
      const link = document.createElement("a");
      link.href = "#social-setup";
      link.className = "social-setup-link";
      link.textContent = "How to enable";
      link.addEventListener("click", (e) => {
        e.preventDefault();
        const det = document.getElementById("social-setup");
        if (det) {
          det.open = true;
          det.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
      right.appendChild(link);
    }
    row.appendChild(left);
    row.appendChild(right);
    socialStatus.appendChild(row);
  }
}

function selectedPostTargets() {
  return [...document.querySelectorAll('input[name="post"]:checked')].map((x) => x.value);
}

function appendSettings(fd) {
  fd.append("instructions", instructionsEl.value || "");
  fd.append("aspect", aspectEl.value);
  fd.append("target_width", twEl.value || "");
  fd.append("target_height", thEl.value || "");
  fd.append("music_mode", musicModeEl.value);
  fd.append("music_library_file", musicLibraryEl.value || "");
  const mf = musicFileEl.files[0];
  if (mf && musicModeEl.value === "upload") {
    fd.append("music_file", mf);
  }
}

function renderPreviews(j) {
  let html = "";
  if (j.source_preview_urls && j.source_preview_urls.length) {
    html += "<h3 class=\"pv-h3\">Original clips</h3><div class=\"preview-grid\">";
    j.source_preview_urls.forEach((url, i) => {
      html += `<div class=\"pv-item\"><p class=\"pv-label\">Original ${i + 1}</p><video controls preload=\"metadata\" src=\"${escapeHtml(url)}\"></video></div>`;
    });
    html += "</div>";
  }
  if (j.output_preview_url) {
    html += `<h3 class=\"pv-h3\">Exported video</h3><div class=\"preview-grid\"><div class=\"pv-item\"><video controls preload=\"metadata\" src=\"${escapeHtml(j.output_preview_url)}\"></video></div></div>`;
  }
  return html;
}

function setProcessingUi(on) {
  isProcessing = on;
  drop.classList.toggle("drop-busy", on);
  drop.setAttribute("aria-busy", on ? "true" : "false");
  browse.disabled = on;
  fileInput.disabled = on;
  syncRunRow();
}

function syncRunRow() {
  if (!stagedWrap || !runBtn) return;
  const has = stagedVideoFiles.length > 0;
  stagedWrap.classList.toggle("hidden", !has);
  runBtn.disabled = isProcessing || !has;
  if (clearStagedBtn) clearStagedBtn.disabled = isProcessing || !has;
}

function renderStagedList() {
  if (!stagedList) return;
  stagedList.innerHTML = "";
  stagedVideoFiles.forEach((f, i) => {
    const li = document.createElement("li");
    li.textContent = `${i + 1}. ${f.name}`;
    stagedList.appendChild(li);
  });
  syncRunRow();
}

function stageFiles(fileList) {
  if (isProcessing) {
    alert("Wait for the current export to finish, then add videos again.");
    return;
  }
  const files = [...fileList].filter(isVideoFile);
  if (!files.length) {
    alert("Add at least one video (.mp4, .mov, .webm, or .mkv).");
    return;
  }
  stagedVideoFiles = files;
  renderStagedList();
}

function clearStaged() {
  stagedVideoFiles = [];
  if (fileInput) fileInput.value = "";
  renderStagedList();
}

/**
 * @param {string} id
 * @param {{ clearStagedWhenDone?: boolean }} [opts]
 */
async function pollJob(id, opts = {}) {
  const clearWhenDone = opts.clearStagedWhenDone === true;
  setProcessingUi(true);
  progress.classList.remove("hidden");
  result.classList.add("hidden");
  reprocessBtn.classList.add("hidden");
  externalHint.classList.add("hidden");
  progress.textContent = "Processing… this can take a few minutes.";
  for (;;) {
    const r = await fetch(`/api/jobs/${id}`);
    const j = await r.json();
    if (j.status === "done") {
      progress.classList.add("hidden");
      result.classList.remove("hidden");
      let html = renderPreviews(j);
      html += `<p><strong>Done.</strong> Size: ${j.target_w}×${j.target_h}</p>`;
      html += `<a class=\"dl\" href=\"/api/jobs/${id}/file\">Download MP4</a>`;
      if (j.posts && j.posts.length) {
        html += "<ul>";
        for (const p of j.posts) {
          html += `<li><strong>${p.platform}</strong>: ${p.status}${p.detail ? " — " + p.detail : ""}</li>`;
        }
        html += "</ul>";
      }
      result.innerHTML = html;
      if (j.reprocess_ready) {
        reprocessBtn.classList.remove("hidden");
        externalHint.classList.remove("hidden");
      }
      setProcessingUi(false);
      if (clearWhenDone) clearStaged();
      return;
    }
    if (j.status === "error") {
      progress.classList.add("hidden");
      result.classList.remove("hidden");
      let errHtml = renderPreviews(j);
      errHtml += `<p class=\"hint\"><strong>Error:</strong> ${escapeHtml(j.error || "unknown")}</p>`;
      result.innerHTML = errHtml;
      if (j.reprocess_ready) {
        reprocessBtn.classList.remove("hidden");
        externalHint.classList.remove("hidden");
      }
      setProcessingUi(false);
      if (clearWhenDone) clearStaged();
      return;
    }
    if (j.source_preview_urls && j.source_preview_urls.length && j.status === "processing") {
      progress.innerHTML =
        "<p>Processing…</p>" +
        renderPreviews(j) +
        "<p class=\"hint\">You can preview originals while the export finishes.</p>";
    }
    await new Promise((res) => setTimeout(res, 1000));
  }
}

async function submitNewJob() {
  if (isProcessing) return;
  if (!stagedVideoFiles.length) {
    alert("Add at least one video first.");
    return;
  }
  if (aspectEl.value === "custom") {
    if (!twEl.value || !thEl.value) {
      alert("Enter width and height for custom size.");
      return;
    }
  }
  if (musicModeEl.value === "library" && !musicLibraryEl.value) {
    alert("Pick a library track or change music mode.");
    return;
  }
  if (musicModeEl.value === "upload" && !musicFileEl.files[0]) {
    alert("Choose a music file or change music mode.");
    return;
  }
  const fd = new FormData();
  for (const f of stagedVideoFiles) {
    fd.append("files", f);
  }
  fd.append("caption", captionEl.value || "");
  fd.append("post_to", JSON.stringify(selectedPostTargets()));
  appendSettings(fd);
  const r = await fetch("/api/jobs", { method: "POST", body: fd });
  if (!r.ok) {
    setProcessingUi(false);
    const t = await r.text();
    throw new Error(t || r.statusText);
  }
  const { id } = await r.json();
  lastJobId = id;
  await pollJob(id, { clearStagedWhenDone: true });
}

async function reprocessJob() {
  if (!lastJobId) return;
  if (isProcessing) return;
  if (aspectEl.value === "custom" && (!twEl.value || !thEl.value)) {
    alert("Enter width and height for custom size.");
    return;
  }
  if (musicModeEl.value === "library" && !musicLibraryEl.value) {
    alert("Pick a library track or change music mode.");
    return;
  }
  // Upload mode without a new file: server keeps the previous custom music if any.
  const fd = new FormData();
  appendSettings(fd);
  const r = await fetch(`/api/jobs/${lastJobId}/reprocess`, { method: "POST", body: fd });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || r.statusText);
  }
  await pollJob(lastJobId, { clearStagedWhenDone: false });
}

runBtn.addEventListener("click", () => {
  submitNewJob().catch((err) => {
    setProcessingUi(false);
    alert(err.message);
  });
});

clearStagedBtn.addEventListener("click", () => {
  if (isProcessing) return;
  clearStaged();
});

drop.addEventListener("click", () => {
  if (isProcessing) return;
  fileInput.click();
});
browse.addEventListener("click", (e) => {
  e.stopPropagation();
  if (isProcessing) return;
  fileInput.click();
});

["dragenter", "dragover"].forEach((ev) => {
  drop.addEventListener(ev, (e) => {
    e.preventDefault();
    drop.classList.add("drag");
  });
});
["dragleave", "drop"].forEach((ev) => {
  drop.addEventListener(ev, (e) => {
    e.preventDefault();
    drop.classList.remove("drag");
  });
});
drop.addEventListener("drop", (e) => {
  const list = e.dataTransfer.files;
  if (list && list.length) {
    stageFiles(list);
  }
});
fileInput.addEventListener("change", () => {
  if (fileInput.files && fileInput.files.length) {
    stageFiles(fileInput.files);
    fileInput.value = "";
  }
});

reprocessBtn.addEventListener("click", () => {
  reprocessJob().catch((err) => alert(err.message));
});

showParamsFromUrl();
syncAspectUi();
syncMusicUi();
loadSocial();
loadMusicList();
