/**
 * PixelForge AI — Frontend Application
 * Handles image upload, tool selection, API calls, comparison slider,
 * history gallery, auth, dark mode, and all UI interactions.
 */

"use strict";

// ─── State ────────────────────────────────────────────────────────────────────
const STATE = {
  originalImage:  null,   // base64 data URL of uploaded image
  resultImage:    null,   // base64 data URL of processed image
  sessionId:      null,
  selectedTool:   null,
  bwStyle:        "standard",
  textMethod:     "telea",
  currentUser:    null,
  history:        [],      // local session history
  isProcessing:   false,
};

// ─── Tool definitions ─────────────────────────────────────────────────────────
const TOOLS = [
  {
    id:       "remove-background",
    label:    "Remove BG",
    endpoint: "/api/remove-background",
    icon:     `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="4"/><path d="M9 12l2 2 4-4"/><circle cx="8" cy="8" r="1.5" fill="currentColor" stroke="none"/></svg>`,
    color:    "emerald",
    desc:     "AI-powered U2Net",
  },
  {
    id:       "remove-text",
    label:    "Remove Text",
    endpoint: "/api/remove-text",
    icon:     `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h18M3 12h12M3 17h8"/><line x1="18" y1="12" x2="22" y2="16"/><line x1="22" y1="12" x2="18" y2="16"/></svg>`,
    color:    "blue",
    desc:     "MSER + Inpainting",
  },
  {
    id:       "bw",
    label:    "B&W Convert",
    endpoint: "/api/bw",
    icon:     `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 010 18" fill="currentColor" stroke="none"/></svg>`,
    color:    "slate",
    desc:     "5 style variants",
  },
  {
    id:       "colorize",
    label:    "Colorize",
    endpoint: "/api/colorize",
    icon:     `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10c1.1 0 2-.9 2-2 0-.54-.2-1.03-.52-1.41-.31-.38-.49-.87-.49-1.41 0-1.1.9-2 2-2h2.35c3.12 0 5.65-2.54 5.65-5.65C22.99 6.1 17.95 2 12 2z"/><circle cx="7"  cy="12" r="1.5" fill="#ef4444" stroke="none"/><circle cx="10" cy="7"  r="1.5" fill="#3b82f6" stroke="none"/><circle cx="15" cy="9"  r="1.5" fill="#22c55e" stroke="none"/></svg>`,
    color:    "violet",
    desc:     "Zhang et al. DNN",
  },
];

// ─── Boot ─────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  renderToolCards();
  initComparisonSlider();
  initThemeToggle();
  loadUser();
  renderHistoryGrid();
});

// ─── Tool cards ───────────────────────────────────────────────────────────────
function renderToolCards() {
  const grid = document.getElementById("toolGrid");
  grid.innerHTML = TOOLS.map(tool => `
    <button
      id="tool-${tool.id}"
      onclick="selectTool('${tool.id}')"
      class="tool-card text-left p-3.5 rounded-xl border-2 dark:border-slate-700 border-slate-200 dark:bg-slate-800 bg-slate-50 hover:border-emerald-400/40 transition-all">
      <div class="w-8 h-8 mb-2 dark:text-slate-300 text-slate-600">${tool.icon}</div>
      <p class="text-sm font-semibold dark:text-slate-200 text-slate-800">${tool.label}</p>
      <p class="text-xs dark:text-slate-500 text-slate-400 mt-0.5">${tool.desc}</p>
    </button>
  `).join("");
}

function selectTool(id) {
  STATE.selectedTool = id;

  // Update card active states
  TOOLS.forEach(t => {
    document.getElementById(`tool-${t.id}`)?.classList.toggle("active", t.id === id);
  });

  // Show sub-options
  const subOptions   = document.getElementById("subOptions");
  const bwOptions    = document.getElementById("bwOptions");
  const textOptions  = document.getElementById("textOptions");

  bwOptions.classList.add("hidden");
  textOptions.classList.add("hidden");

  if (id === "bw") {
    subOptions.classList.remove("hidden");
    bwOptions.classList.remove("hidden");
    highlightBWStyle(STATE.bwStyle);
  } else if (id === "remove-text") {
    subOptions.classList.remove("hidden");
    textOptions.classList.remove("hidden");
    highlightTextMethod(STATE.textMethod);
  } else {
    subOptions.classList.add("hidden");
  }

  updateProcessBtn();
}

function setBWStyle(style) {
  STATE.bwStyle = style;
  highlightBWStyle(style);
}

function highlightBWStyle(active) {
  document.querySelectorAll(".bw-style-btn").forEach(btn => {
    const isActive = btn.dataset.style === active;
    btn.classList.toggle("border-emerald-400", isActive);
    btn.classList.toggle("text-emerald-400",   isActive);
  });
}

function setTextMethod(method) {
  STATE.textMethod = method;
  highlightTextMethod(method);
}

function highlightTextMethod(active) {
  document.querySelectorAll(".text-method-btn").forEach(btn => {
    const isActive = btn.dataset.method === active;
    btn.classList.toggle("border-emerald-400", isActive);
    btn.classList.toggle("text-emerald-400",   isActive);
  });
}

// ─── Image Upload ──────────────────────────────────────────────────────────────
function handleDragOver(e) {
  e.preventDefault();
  document.getElementById("dropZone").classList.add("drag-over");
}
function handleDragLeave(e) {
  document.getElementById("dropZone").classList.remove("drag-over");
}
function handleDrop(e) {
  e.preventDefault();
  document.getElementById("dropZone").classList.remove("drag-over");
  const file = e.dataTransfer.files[0];
  if (file) processFile(file);
}
function handleFileSelect(e) {
  const file = e.target.files[0];
  if (file) processFile(file);
}

function processFile(file) {
  if (!file.type.startsWith("image/")) {
    showToast("Please upload an image file", "error");
    return;
  }
  if (file.size > 16 * 1024 * 1024) {
    showToast("File too large. Maximum 16 MB.", "error");
    return;
  }

  const reader = new FileReader();
  reader.onload = (e) => {
    STATE.originalImage = e.target.result;
    STATE.sessionId     = crypto.randomUUID();
    STATE.resultImage   = null;

    // Show thumbnail
    document.getElementById("uploadPrompt").classList.add("hidden");
    document.getElementById("uploadPreview").classList.remove("hidden");
    document.getElementById("thumbImg").src    = STATE.originalImage;
    document.getElementById("thumbName").textContent = file.name;
    document.getElementById("thumbInfo").textContent =
      `${(file.size / 1024).toFixed(1)} KB · ${file.type.split("/")[1].toUpperCase()}`;

    // Reset result
    hideResult();
    updateProcessBtn();
    showToast("Image loaded ✓", "success");
  };
  reader.readAsDataURL(file);
}

function clearImage() {
  STATE.originalImage = null;
  STATE.resultImage   = null;
  document.getElementById("fileInput").value = "";
  document.getElementById("uploadPrompt").classList.remove("hidden");
  document.getElementById("uploadPreview").classList.add("hidden");
  hideResult();
  updateProcessBtn();
}

// ─── Process ──────────────────────────────────────────────────────────────────
async function processImage() {
  if (!STATE.originalImage || !STATE.selectedTool || STATE.isProcessing) return;

  const tool     = TOOLS.find(t => t.id === STATE.selectedTool);
  const base     = document.getElementById("backendUrl").value.replace(/\/$/, "");
  const endpoint = base + tool.endpoint;

  STATE.isProcessing = true;
  updateProcessBtn();
  showProcessing(tool.label);

  // Build payload
  const payload = {
    image:      STATE.originalImage,
    session_id: STATE.sessionId,
  };
  if (STATE.selectedTool === "bw")          payload.style  = STATE.bwStyle;
  if (STATE.selectedTool === "remove-text") payload.method = STATE.textMethod;

  const startTime = performance.now();

  // Animate progress bar
  animateProgress();

  try {
    const response = await fetch(endpoint, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(payload),
    });

    const elapsed = ((performance.now() - startTime) / 1000).toFixed(2);

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.error || `HTTP ${response.status}`);
    }

    const data = await response.json();
    if (!data.success) throw new Error(data.error || "Unknown error");

    STATE.resultImage = data.result;

    // Show result
    showResult(tool.label, elapsed, data.result);

    // Add to history
    addToHistory({
      tool:      tool.label,
      original:  STATE.originalImage,
      result:    data.result,
      time:      elapsed,
      timestamp: new Date().toLocaleTimeString(),
    });

    showToast(`${tool.label} complete in ${elapsed}s`, "success");

  } catch (err) {
    console.error(err);
    hideProcessing();
    showEmptyState();
    showToast(
      err.message.includes("fetch")
        ? "Cannot connect to backend. Is the server running?"
        : err.message,
      "error",
      6000,
    );
  } finally {
    STATE.isProcessing = false;
    updateProcessBtn();
    stopProgressAnimation();
  }
}

// ─── UI helpers ───────────────────────────────────────────────────────────────
function updateProcessBtn() {
  const btn = document.getElementById("processBtn");
  btn.disabled = !STATE.originalImage || !STATE.selectedTool || STATE.isProcessing;
}

function showProcessing(label) {
  document.getElementById("emptyState").classList.add("hidden");
  document.getElementById("resultPanel").classList.add("hidden");
  document.getElementById("statsRow").classList.add("hidden");
  document.getElementById("processingPanel").classList.remove("hidden");
  document.getElementById("processingLabel").textContent = `Running ${label}…`;
}

function hideProcessing() {
  document.getElementById("processingPanel").classList.add("hidden");
}

function showEmptyState() {
  document.getElementById("emptyState").classList.remove("hidden");
}

function hideResult() {
  document.getElementById("resultPanel").classList.add("hidden");
  document.getElementById("statsRow").classList.add("hidden");
  document.getElementById("emptyState").classList.remove("hidden");
  document.getElementById("processingPanel").classList.add("hidden");
}

function showResult(toolLabel, elapsed, resultB64) {
  hideProcessing();

  const before = STATE.originalImage;
  const after  = resultB64;

  // Set images
  document.getElementById("compBefore").src      = before;
  document.getElementById("compAfter").src       = after;
  document.getElementById("viewBeforeImg").src   = before;
  document.getElementById("viewAfterImg").src    = after;

  // Reset comparison handle
  setComparisonPosition(50);

  // Meta info
  document.getElementById("resultToolLabel").textContent = `✓ ${toolLabel}`;
  document.getElementById("resultMeta").textContent      = `Processed in ${elapsed}s · PNG output`;

  // Show panels
  document.getElementById("emptyState").classList.add("hidden");
  document.getElementById("resultPanel").classList.remove("hidden");
  document.getElementById("statsRow").classList.remove("hidden");
  setTab("compare");

  // Stats
  document.getElementById("statTime").textContent = `${elapsed}s`;

  // Estimate output size
  const bytes = Math.round(after.length * 0.75);
  document.getElementById("statSize").textContent = bytes > 1048576
    ? `${(bytes / 1048576).toFixed(1)}MB`
    : `${(bytes / 1024).toFixed(0)}KB`;

  // Dimensions from before image
  const img = new Image();
  img.onload = () => {
    document.getElementById("statDims").textContent = `${img.naturalWidth}×${img.naturalHeight}`;
  };
  img.src = before;
}

// ─── Tab switching ────────────────────────────────────────────────────────────
function setTab(tab) {
  ["compare", "before", "after"].forEach(t => {
    const btn  = document.getElementById(`tab${capitalize(t)}`);
    const view = document.getElementById(`view${capitalize(t)}`);
    const isActive = t === tab;
    btn.classList.toggle("border-emerald-400", isActive);
    btn.classList.toggle("text-emerald-400", isActive);
    btn.classList.toggle("dark:border-transparent", !isActive);
    btn.classList.toggle("border-transparent", !isActive);
    btn.classList.toggle("dark:text-slate-400", !isActive);
    btn.classList.toggle("text-slate-500", !isActive);
    view.classList.toggle("hidden", !isActive);
  });
}

function capitalize(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

// ─── Comparison slider ────────────────────────────────────────────────────────
function initComparisonSlider() {
  const handle    = document.getElementById("compHandle");
  const container = document.getElementById("comparisonContainer");
  if (!handle || !container) return;

  let dragging = false;

  const move = (clientX) => {
    const rect = container.getBoundingClientRect();
    const pct  = Math.min(100, Math.max(0, ((clientX - rect.left) / rect.width) * 100));
    setComparisonPosition(pct);
  };

  handle.addEventListener("mousedown",  () => { dragging = true; });
  document.addEventListener("mouseup",  () => { dragging = false; });
  document.addEventListener("mousemove", e => { if (dragging) move(e.clientX); });

  // Touch
  handle.addEventListener("touchstart", e => { dragging = true; e.preventDefault(); }, { passive: false });
  document.addEventListener("touchend", () => { dragging = false; });
  document.addEventListener("touchmove", e => {
    if (dragging) move(e.touches[0].clientX);
  }, { passive: true });
}

function setComparisonPosition(pct) {
  const handle    = document.getElementById("compHandle");
  const afterDiv  = document.getElementById("compAfterDiv");
  handle.style.left       = `${pct}%`;
  afterDiv.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
}

// ─── Progress bar animation ───────────────────────────────────────────────────
let _progressInterval = null;
function animateProgress() {
  const bar = document.getElementById("progressBar");
  let pct = 0;
  bar.style.width = "0%";
  _progressInterval = setInterval(() => {
    pct = Math.min(pct + (Math.random() * 8), 85);
    bar.style.width = pct + "%";
  }, 300);
}
function stopProgressAnimation() {
  clearInterval(_progressInterval);
  const bar = document.getElementById("progressBar");
  bar.style.width = "100%";
  setTimeout(() => { bar.style.width = "0%"; }, 600);
}

// ─── Download & Copy ──────────────────────────────────────────────────────────
function downloadResult() {
  if (!STATE.resultImage) return;
  const link = document.createElement("a");
  link.href     = STATE.resultImage;
  link.download = `pixelforge_${STATE.selectedTool}_${Date.now()}.png`;
  link.click();
}

async function copyResultToClipboard() {
  if (!STATE.resultImage) return;
  try {
    const res  = await fetch(STATE.resultImage);
    const blob = await res.blob();
    await navigator.clipboard.write([new ClipboardItem({ [blob.type]: blob })]);
    showToast("Copied to clipboard!", "success");
  } catch {
    showToast("Copy not supported in this browser. Use Download instead.", "info");
  }
}

// ─── History ──────────────────────────────────────────────────────────────────
function addToHistory(item) {
  STATE.history.unshift(item);
  if (STATE.history.length > 24) STATE.history.pop();
  renderHistoryGrid();
}

function renderHistoryGrid() {
  const grid  = document.getElementById("historyGrid");
  const empty = document.getElementById("historyEmpty");

  if (STATE.history.length === 0) {
    empty.classList.remove("hidden");
    // Remove all items except the empty message
    [...grid.children].forEach(c => { if (c !== empty) c.remove(); });
    return;
  }

  empty.classList.add("hidden");
  grid.innerHTML = STATE.history.map((item, i) => `
    <div class="history-item group relative dark:bg-slate-800 bg-white rounded-xl overflow-hidden border dark:border-slate-700 border-slate-200 shadow-sm cursor-pointer hover:border-emerald-400/50 transition-all"
         onclick="restoreFromHistory(${i})" style="animation-delay:${i * 0.04}s">
      <div class="aspect-square overflow-hidden" style="background: repeating-conic-gradient(#1e293b 0% 25%, #0f172a 0% 50%) 0 0 / 12px 12px;">
        <img src="${item.result}" class="w-full h-full object-cover" loading="lazy" alt="${item.tool}" />
      </div>
      <div class="absolute inset-x-0 bottom-0 p-2 bg-gradient-to-t from-black/70 to-transparent opacity-0 group-hover:opacity-100 transition-opacity">
        <p class="text-xs text-white font-medium truncate">${item.tool}</p>
        <p class="text-xs text-white/60">${item.timestamp}</p>
      </div>
    </div>
  `).join("") + `<div id="historyEmpty" class="${STATE.history.length === 0 ? '' : 'hidden'} col-span-full text-center py-12 dark:text-slate-600 text-slate-400 text-sm">
        No history yet. Process an image to see it here.
      </div>`;
}

function restoreFromHistory(index) {
  const item = STATE.history[index];
  if (!item) return;
  STATE.resultImage   = item.result;
  STATE.originalImage = item.original;
  showResult(item.tool, item.time, item.result);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function clearHistory() {
  STATE.history = [];
  renderHistoryGrid();
  showToast("History cleared", "info");
}

// ─── Auth ─────────────────────────────────────────────────────────────────────
function loadUser() {
  try {
    const saved = localStorage.getItem("pf_user");
    if (saved) setUser(JSON.parse(saved));
  } catch { /* ignore */ }
}

function setUser(user) {
  STATE.currentUser = user;
  localStorage.setItem("pf_user", JSON.stringify(user));
  document.getElementById("authButtons").classList.add("hidden");
  document.getElementById("userInfo").classList.remove("hidden");
  document.getElementById("userInfo").classList.add("flex");
  document.getElementById("userDisplay").textContent = `@${user.username}`;
}

function logout() {
  STATE.currentUser = null;
  localStorage.removeItem("pf_user");
  document.getElementById("authButtons").classList.remove("hidden");
  document.getElementById("userInfo").classList.add("hidden");
  document.getElementById("userInfo").classList.remove("flex");
  showToast("Signed out", "info");
}

async function login(e) {
  e.preventDefault();
  const base = document.getElementById("backendUrl").value.replace(/\/$/, "");
  const email    = document.getElementById("loginEmail").value;
  const password = document.getElementById("loginPassword").value;
  try {
    const res  = await fetch(`${base}/api/auth/login`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ email, password }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    setUser(data.user);
    closeModal("loginModal");
    showToast(`Welcome back, ${data.user.username}!`, "success");
  } catch (err) {
    showToast(err.message || "Login failed", "error");
  }
}

async function register(e) {
  e.preventDefault();
  const base     = document.getElementById("backendUrl").value.replace(/\/$/, "");
  const username = document.getElementById("regUsername").value;
  const email    = document.getElementById("regEmail").value;
  const password = document.getElementById("regPassword").value;
  try {
    const res  = await fetch(`${base}/api/auth/register`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ username, email, password }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    closeModal("registerModal");
    showToast("Account created! Please sign in.", "success");
    openModal("loginModal");
  } catch (err) {
    showToast(err.message || "Registration failed", "error");
  }
}

// ─── Health check ─────────────────────────────────────────────────────────────
async function checkHealth() {
  const base = document.getElementById("backendUrl").value.replace(/\/$/, "");
  const dot  = document.getElementById("healthDot");
  dot.className = "w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse";
  try {
    const res = await fetch(`${base}/api/health`, { signal: AbortSignal.timeout(4000) });
    if (res.ok) {
      dot.className = "w-1.5 h-1.5 rounded-full bg-emerald-400";
      showToast("Backend is online ✓", "success");
    } else {
      throw new Error();
    }
  } catch {
    dot.className = "w-1.5 h-1.5 rounded-full bg-red-400";
    showToast("Cannot reach backend. Check the URL and ensure the server is running.", "error", 6000);
  }
}

// ─── Modal helpers ────────────────────────────────────────────────────────────
function openModal(id) {
  document.getElementById(id)?.classList.remove("hidden");
}
function closeModal(id) {
  document.getElementById(id)?.classList.add("hidden");
}
function switchModal(from, to) {
  closeModal(from);
  openModal(to);
}
// Close on backdrop click
document.addEventListener("click", e => {
  ["loginModal", "registerModal"].forEach(id => {
    const modal = document.getElementById(id);
    if (modal && !modal.classList.contains("hidden") && e.target === modal) {
      closeModal(id);
    }
  });
});

// ─── Toast notifications ─────────────────────────────────────────────────────
const TOAST_ICONS = {
  success: `<svg class="w-4 h-4 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>`,
  error:   `<svg class="w-4 h-4 text-red-400"     fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>`,
  info:    `<svg class="w-4 h-4 text-blue-400"    fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>`,
};

function showToast(message, type = "info", duration = 4000) {
  const container = document.getElementById("toastContainer");
  const id        = `toast-${Date.now()}`;
  const toast     = document.createElement("div");
  toast.id = id;
  toast.className = `toast pointer-events-auto flex items-center gap-3 px-4 py-3 rounded-xl
    dark:bg-slate-800 bg-white border dark:border-slate-700 border-slate-200
    shadow-xl text-sm dark:text-slate-200 text-slate-800 max-w-xs`;
  toast.innerHTML = `${TOAST_ICONS[type] || TOAST_ICONS.info}<span class="flex-1">${message}</span>`;
  container.appendChild(toast);
  // Animate in
  requestAnimationFrame(() => {
    requestAnimationFrame(() => toast.classList.add("show"));
  });
  // Dismiss
  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => toast.remove(), 400);
  }, duration);
}

// ─── Dark / Light mode toggle ─────────────────────────────────────────────────
function initThemeToggle() {
  const btn    = document.getElementById("themeToggle");
  const html   = document.documentElement;
  const stored = localStorage.getItem("pf_theme");
  if (stored === "light") html.classList.remove("dark");
  else html.classList.add("dark");

  btn.addEventListener("click", () => {
    const isDark = html.classList.toggle("dark");
    localStorage.setItem("pf_theme", isDark ? "dark" : "light");
  });
}
