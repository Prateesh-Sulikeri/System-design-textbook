// Flashcards app -- plain vanilla JS, no build step, no server, no framework.
// State lives in localStorage: 'flashcards.progress' (per-card review stats) and
// 'flashcards.custom' (user-authored cards). DECKS comes from the generated cards_data.js.

const ALL_DECKS = typeof DECKS !== "undefined" ? DECKS : [];
const INTERVALS_DAYS = [1, 3, 7, 21, 60];

const PROGRESS_KEY = "flashcards.progress";
const CUSTOM_KEY = "flashcards.custom";

function loadJSON(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (e) {
    return fallback;
  }
}

function saveJSON(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

let progress = loadJSON(PROGRESS_KEY, {});
let customCards = loadJSON(CUSTOM_KEY, []);

function saveProgress() { saveJSON(PROGRESS_KEY, progress); }
function saveCustom() { saveJSON(CUSTOM_KEY, customCards); }

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function addDaysISO(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

// ---- Unified card list: generated deck cards + custom cards, each tagged with a deck label ----

function allCardEntries() {
  const entries = [];
  for (const deck of ALL_DECKS) {
    const label = `Chapter ${deck.chapter} — ${deck.title}`;
    for (const card of deck.cards) {
      entries.push({ ...card, deckKey: `ch${deck.chapter}`, deckLabel: label });
    }
  }
  for (const card of customCards) {
    entries.push({ ...card, deckKey: "custom", deckLabel: "Custom" });
  }
  return entries;
}

function isDue(cardId) {
  const p = progress[cardId];
  if (!p || !p.dueDate) return true;
  return p.dueDate <= todayISO();
}

function gradeCard(cardId, gotIt) {
  const p = progress[cardId] || { seen: 0, correct: 0, streak: 0, lastReviewed: null, dueDate: null };
  p.seen += 1;
  if (gotIt) {
    p.correct += 1;
    p.streak = Math.min(p.streak + 1, INTERVALS_DAYS.length - 1);
  } else {
    p.streak = 0;
  }
  p.dueDate = addDaysISO(INTERVALS_DAYS[p.streak]);
  p.lastReviewed = todayISO();
  progress[cardId] = p;
  saveProgress();
}

// ---- Tabs ----

const tabButtons = document.querySelectorAll("nav.tabs button");
const views = { study: document.getElementById("view-study"), dashboard: document.getElementById("view-dashboard"), add: document.getElementById("view-add") };

tabButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    tabButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    Object.values(views).forEach((v) => v.classList.remove("active"));
    views[btn.dataset.view].classList.add("active");
    if (btn.dataset.view === "dashboard") renderDashboard();
    if (btn.dataset.view === "add") renderCustomList();
  });
});

// ---- Study view ----

const deckFilter = document.getElementById("deck-filter");
const browseAllCheckbox = document.getElementById("browse-all");
const studyArea = document.getElementById("study-area");
const studyMeta = document.getElementById("study-meta");

let queue = [];
let queueIndex = 0;
let flipped = false;

function populateDeckFilter() {
  const previous = deckFilter.value;
  deckFilter.innerHTML = "";
  const optAll = document.createElement("option");
  optAll.value = "all";
  optAll.textContent = "All chapters";
  deckFilter.appendChild(optAll);
  for (const deck of ALL_DECKS) {
    const opt = document.createElement("option");
    opt.value = `ch${deck.chapter}`;
    opt.textContent = `Chapter ${deck.chapter} — ${deck.title}`;
    deckFilter.appendChild(opt);
  }
  if (customCards.length > 0) {
    const opt = document.createElement("option");
    opt.value = "custom";
    opt.textContent = "Custom";
    deckFilter.appendChild(opt);
  }
  if (previous && [...deckFilter.options].some((o) => o.value === previous)) {
    deckFilter.value = previous;
  }
}

function buildQueue() {
  const deckKey = deckFilter.value;
  const browseAll = browseAllCheckbox.checked;
  let entries = allCardEntries();
  if (deckKey !== "all") entries = entries.filter((c) => c.deckKey === deckKey);
  if (!browseAll) entries = entries.filter((c) => isDue(c.id));
  queue = entries;
  queueIndex = 0;
  flipped = false;
  renderStudy();
}

function renderStudy() {
  studyArea.innerHTML = "";
  if (queue.length === 0) {
    studyMeta.textContent = "";
    const div = document.createElement("div");
    div.className = "empty-state";
    div.textContent = "Nothing due right now. Try \"Browse all\" or add a custom card.";
    studyArea.appendChild(div);
    return;
  }
  if (queueIndex >= queue.length) queueIndex = 0;
  const card = queue[queueIndex];
  studyMeta.textContent = `Card ${queueIndex + 1} of ${queue.length} — ${card.deckLabel}`;

  const tagsDiv = document.createElement("div");
  tagsDiv.className = "card-tags";
  tagsDiv.textContent = (card.tags || []).join(", ");
  studyArea.appendChild(tagsDiv);

  const box = document.createElement("div");
  box.className = "card-box";
  box.textContent = flipped ? card.back : card.front;
  box.addEventListener("click", () => {
    flipped = !flipped;
    renderStudy();
  });
  studyArea.appendChild(box);

  const nav = document.createElement("div");
  nav.className = "row spread";

  const prevBtn = document.createElement("button");
  prevBtn.className = "btn";
  prevBtn.textContent = "Prev";
  prevBtn.addEventListener("click", () => {
    queueIndex = (queueIndex - 1 + queue.length) % queue.length;
    flipped = false;
    renderStudy();
  });

  const flipBtn = document.createElement("button");
  flipBtn.className = "btn primary";
  flipBtn.textContent = flipped ? "Show Question" : "Flip";
  flipBtn.addEventListener("click", () => {
    flipped = !flipped;
    renderStudy();
  });

  const nextBtn = document.createElement("button");
  nextBtn.className = "btn";
  nextBtn.textContent = "Next";
  nextBtn.addEventListener("click", () => {
    queueIndex = (queueIndex + 1) % queue.length;
    flipped = false;
    renderStudy();
  });

  nav.appendChild(prevBtn);
  nav.appendChild(flipBtn);
  nav.appendChild(nextBtn);
  studyArea.appendChild(nav);

  if (flipped) {
    const gradeRow = document.createElement("div");
    gradeRow.className = "row";
    gradeRow.style.marginTop = "0.75rem";

    const gotItBtn = document.createElement("button");
    gotItBtn.className = "btn good";
    gotItBtn.textContent = "Got it";
    gotItBtn.addEventListener("click", () => {
      gradeCard(card.id, true);
      advanceAfterGrade();
    });

    const learningBtn = document.createElement("button");
    learningBtn.className = "btn bad";
    learningBtn.textContent = "Still learning";
    learningBtn.addEventListener("click", () => {
      gradeCard(card.id, false);
      advanceAfterGrade();
    });

    gradeRow.appendChild(gotItBtn);
    gradeRow.appendChild(learningBtn);
    studyArea.appendChild(gradeRow);
  }
}

function advanceAfterGrade() {
  flipped = false;
  if (!browseAllCheckbox.checked) {
    // due-filtered queue: the graded card may no longer be due, rebuild the queue
    buildQueue();
  } else {
    queueIndex = (queueIndex + 1) % Math.max(queue.length, 1);
    renderStudy();
  }
}

deckFilter.addEventListener("change", buildQueue);
browseAllCheckbox.addEventListener("change", buildQueue);

// ---- Dashboard view ----

function renderDashboard() {
  const area = document.getElementById("dashboard-area");
  area.innerHTML = "";

  const rows = [];
  for (const deck of ALL_DECKS) {
    rows.push(deckStats(`Chapter ${deck.chapter} — ${deck.title}`, deck.cards));
  }
  if (customCards.length > 0) rows.push(deckStats("Custom", customCards));

  const table = document.createElement("table");
  table.className = "dash";
  table.innerHTML = `
    <thead><tr><th>Deck</th><th>Cards</th><th>Due</th><th>Known</th><th>Mastery</th></tr></thead>
  `;
  const tbody = document.createElement("tbody");
  let totalCards = 0, totalDue = 0, totalKnown = 0;
  for (const r of rows) {
    totalCards += r.total; totalDue += r.due; totalKnown += r.known;
    tbody.appendChild(dashRow(r));
  }
  const totalRow = dashRow({ label: "Total", total: totalCards, due: totalDue, known: totalKnown });
  totalRow.classList.add("totals");
  tbody.appendChild(totalRow);
  table.appendChild(tbody);
  area.appendChild(table);
}

function deckStats(label, cards) {
  let due = 0, known = 0;
  for (const c of cards) {
    if (isDue(c.id)) due += 1;
    const p = progress[c.id];
    if (p && p.streak >= 3) known += 1;
  }
  return { label, total: cards.length, due, known };
}

function dashRow(r) {
  const tr = document.createElement("tr");
  const mastery = r.total > 0 ? Math.round((r.known / r.total) * 100) : 0;
  tr.innerHTML = `
    <td>${r.label}</td>
    <td>${r.total}</td>
    <td>${r.due}</td>
    <td>${r.known}</td>
    <td>
      <div class="bar-track"><div class="bar-fill" style="width:${mastery}%"></div></div>
      <div>${mastery}%</div>
    </td>
  `;
  return tr;
}

// ---- Add Card view ----

document.getElementById("add-save").addEventListener("click", () => {
  const front = document.getElementById("add-front").value.trim();
  const back = document.getElementById("add-back").value.trim();
  const tag = document.getElementById("add-tag").value.trim() || "custom";
  if (!front || !back) return;
  const id = `custom-${Date.now()}`;
  customCards.push({ id, front, back, tags: [tag] });
  saveCustom();
  document.getElementById("add-front").value = "";
  document.getElementById("add-back").value = "";
  document.getElementById("add-tag").value = "";
  populateDeckFilter();
  renderCustomList();
});

function renderCustomList() {
  const list = document.getElementById("custom-list");
  list.innerHTML = "";
  for (const card of customCards) {
    const li = document.createElement("li");
    const txt = document.createElement("div");
    txt.className = "txt";
    txt.innerHTML = `<div><strong>${escapeHTML(card.front)}</strong></div><div class="back">${escapeHTML(card.back)}</div>`;
    const delBtn = document.createElement("button");
    delBtn.className = "btn";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => {
      customCards = customCards.filter((c) => c.id !== card.id);
      delete progress[card.id];
      saveCustom();
      saveProgress();
      populateDeckFilter();
      renderCustomList();
    });
    li.appendChild(txt);
    li.appendChild(delBtn);
    list.appendChild(li);
  }
}

function escapeHTML(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---- Export / Import ----

document.getElementById("export-btn").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify({ progress, custom: customCards }, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `flashcards_backup_${todayISO()}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

const importInput = document.getElementById("import-file");
document.getElementById("import-btn").addEventListener("click", () => importInput.click());
importInput.addEventListener("change", () => {
  const file = importInput.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const data = JSON.parse(reader.result);
      progress = data.progress || {};
      customCards = data.custom || [];
      saveProgress();
      saveCustom();
      populateDeckFilter();
      buildQueue();
      renderDashboard();
      renderCustomList();
    } catch (e) {
      alert("Import failed: not a valid backup file.");
    }
  };
  reader.readAsText(file);
  importInput.value = "";
});

// ---- Init ----

populateDeckFilter();
buildQueue();
