const chatMessages = document.getElementById("chat-messages");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const inspectorBody = document.getElementById("inspector-body");
const appShell = document.getElementById("app-shell");
const toggleInspectorBtn = document.getElementById("toggle-inspector");
const inspectorState = document.getElementById("inspector-state");
const threadListEl = document.getElementById("thread-list");
const threadSearchEl = document.getElementById("thread-search");
const semesterSelectEl = document.getElementById("semester-select");
const activeThreadTitleEl = document.getElementById("active-thread-title");
const learningPillEl = document.getElementById("learning-pill");
const docMiniListEl = document.getElementById("doc-mini-list");
const composerAttachmentsEl = document.getElementById("composer-attachments");
const docFileInput = document.getElementById("doc-file-input");
const voiceBtn = document.getElementById("voice-btn");

const THREADS_KEY = "campusassist_threads_v2";
const ACTIVE_THREAD_KEY = "campusassist_active_thread_v2";
const WELCOME_TEXT =
  "Hello! I'm **CampusAssist AI**, your self-learning college discussion assistant for **all semesters (Sem I – Sem VIII)**.\n" +
  "• Ask multi-turn questions (*\"How to reach Library?\"* → *\"And from there to Canteen?\"*)\n" +
  "• Upload a **PDF or syllabus** using **📎 PDF** so I can read and answer from it locally\n" +
  "• Use **👍 / 👎** or click suggested topics—every **5 verified interactions**, my TensorFlow brain auto-retrains safely!";

let campusLocations = [];
let globalMapSnapshot = null;
let intentTopics = [];
let cachedModelSummaryText = "Loading model stats...";
let threads = [];
let activeThreadId = "";
let isSending = false;

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatRichText(text) {
  const safe = escapeHtml(text || "");
  return safe
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function generateId() {
  return "chat_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 6);
}

// --- Thread Persistence (localStorage + server session_id) ---
function loadThreadsFromStorage() {
  try {
    const raw = localStorage.getItem(THREADS_KEY);
    threads = raw ? JSON.parse(raw) : [];
  } catch {
    threads = [];
  }
  if (!Array.isArray(threads) || !threads.length) {
    threads = [
      {
        id: generateId(),
        title: "New Campus Discussion",
        semester: "",
        updatedAt: Date.now(),
        messages: [{ sender: "bot", text: WELCOME_TEXT, meta: {} }],
      },
    ];
  }
  const savedActive = localStorage.getItem(ACTIVE_THREAD_KEY);
  activeThreadId = threads.some((t) => t.id === savedActive) ? savedActive : threads[0].id;
  saveThreadsToStorage();
}

function saveThreadsToStorage() {
  try {
    localStorage.setItem(THREADS_KEY, JSON.stringify(threads.slice(0, 25)));
    localStorage.setItem(ACTIVE_THREAD_KEY, activeThreadId);
  } catch {}
}

function getActiveThread() {
  return threads.find((t) => t.id === activeThreadId) || threads[0];
}

function renderThreadList() {
  const filter = (threadSearchEl.value || "").trim().toLowerCase();
  const visible = threads.filter((t) => t.title.toLowerCase().includes(filter));
  if (!visible.length) {
    threadListEl.innerHTML = `<span style="font-size:11.5px;color:#64748b;">No matching discussions.</span>`;
    return;
  }
  threadListEl.innerHTML = visible
    .map(
      (t) => `
      <div class="thread-item ${t.id === activeThreadId ? "active" : ""}" data-tid="${escapeHtml(t.id)}">
        <span class="thread-title">${escapeHtml(t.title)}</span>
        <button class="thread-del" data-del-tid="${escapeHtml(t.id)}" title="Delete thread" type="button">&times;</button>
      </div>`
    )
    .join("");

  threadListEl.querySelectorAll(".thread-item").forEach((el) => {
    el.addEventListener("click", (e) => {
      if (e.target.closest("[data-del-tid]")) return;
      switchThread(el.dataset.tid);
    });
  });

  threadListEl.querySelectorAll("[data-del-tid]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const tid = btn.dataset.delTid;
      threads = threads.filter((t) => t.id !== tid);
      fetch("/api/chat/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: tid }),
      }).catch(() => {});
      if (!threads.length) {
        threads.push({
          id: generateId(),
          title: "New Campus Discussion",
          semester: semesterSelectEl.value || "",
          updatedAt: Date.now(),
          messages: [{ sender: "bot", text: WELCOME_TEXT, meta: {} }],
        });
      }
      if (activeThreadId === tid) activeThreadId = threads[0].id;
      saveThreadsToStorage();
      switchThread(activeThreadId);
    });
  });
}

function createNewThread() {
  const newThread = {
    id: generateId(),
    title: "New Campus Discussion",
    semester: semesterSelectEl.value || "",
    updatedAt: Date.now(),
    messages: [{ sender: "bot", text: WELCOME_TEXT, meta: {} }],
  };
  threads.unshift(newThread);
  activeThreadId = newThread.id;
  saveThreadsToStorage();
  switchThread(newThread.id);
}

function switchThread(tid) {
  activeThreadId = tid;
  saveThreadsToStorage();
  const thread = getActiveThread();
  activeThreadTitleEl.textContent = thread.title || "Student Notebook Chat";
  if (thread.semester !== undefined) {
    semesterSelectEl.value = thread.semester || "";
  }
  renderThreadList();
  renderAllMessages();
  refreshDocumentsList();

  // Restore last bot trace for this thread or show clean starter inspector
  const lastBotWithTrace = [...(thread.messages || [])]
    .reverse()
    .find((m) => m.sender === "bot" && m.meta && m.meta.module_used);
  if (lastBotWithTrace) {
    updateInspector(lastBotWithTrace.meta);
  } else {
    resetInspectorView(thread);
  }
}

function resetInspectorView(thread) {
  inspectorBody.innerHTML = `
    <div class="trace-card">
      <h4>Live Reasoning Notebook</h4>
      <p>Ask any question or upload a PDF. Watch multi-turn memory, A* search, rules, local RAG, and self-training in real time.</p>
    </div>
    <div class="trace-card" id="model-summary-card">
      <h4>TensorFlow Intent Classifier</h4>
      <p id="model-summary-text">${escapeHtml(cachedModelSummaryText)}</p>
    </div>
    <div class="trace-card">
      <h4>Conversation Memory State</h4>
      <p><strong>Semester:</strong> ${escapeHtml(thread?.semester || semesterSelectEl.value || "All")}<br>
         <strong>Last Location:</strong> None<br>
         <strong>Last Topic:</strong> None</p>
    </div>
  `;
}

function renderAllMessages() {
  chatMessages.innerHTML = "";
  const thread = getActiveThread();
  (thread.messages || []).forEach((m, idx) => {
    renderMessageElement(m.sender, m.text, m.meta || {}, idx);
  });
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

// --- Inline Sketchbook SVG Campus Map for A* Navigation ---
function buildInlineMapSvg(route, snapshot) {
  const snap = snapshot || globalMapSnapshot;
  if (!snap || !snap.nodes || !route || !route.path || !route.path.length) return null;

  const xs = snap.nodes.map((n) => n.x);
  const ys = snap.nodes.map((n) => n.y);
  const minX = Math.min(...xs) - 68;
  const maxX = Math.max(...xs) + 68;
  const minY = Math.min(...ys) - 44;
  const maxY = Math.max(...ys) + 44;
  const width = Math.max(120, maxX - minX);
  const height = Math.max(90, maxY - minY);

  const pathIds = route.path.map((n) => n.id);
  const pathEdgeSet = new Set();
  for (let i = 0; i < pathIds.length - 1; i++) {
    pathEdgeSet.add(`${pathIds[i]}|${pathIds[i + 1]}`);
    pathEdgeSet.add(`${pathIds[i + 1]}|${pathIds[i]}`);
  }
  const nodeById = Object.fromEntries(snap.nodes.map((n) => [n.id, n]));

  const edgesSvg = (snap.edges || [])
    .map((e) => {
      const a = nodeById[e.from];
      const b = nodeById[e.to];
      if (!a || !b) return "";
      const onPath = pathEdgeSet.has(`${e.from}|${e.to}`);
      return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${onPath ? "#2563eb" : "#cbd5e1"}" stroke-width="${onPath ? 5 : 2}" stroke-dasharray="${onPath ? "" : "4 4"}" stroke-linecap="round"/>`;
    })
    .join("");

  const nodesSvg = snap.nodes
    .map((n) => {
      const inPath = pathIds.includes(n.id);
      const isStart = n.id === pathIds[0];
      const isGoal = n.id === pathIds[pathIds.length - 1];
      const fill = isStart ? "#22c55e" : isGoal ? "#ef4444" : inPath ? "#bae6fd" : "#fff";
      const r = isStart || isGoal ? 9 : inPath ? 7 : 5;
      const shortName = n.name.split("&")[0].replace("Department of", "").replace("University", "").trim().slice(0, 14);
      return `
        <g>
          <circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${fill}" stroke="#1e293b" stroke-width="2" />
          <text x="${n.x}" y="${n.y - 12}" text-anchor="middle" font-size="9" font-weight="${inPath ? "800" : "600"}" fill="#1e293b" style="paint-order:stroke;stroke:#fdf8ef;stroke-width:3px;stroke-linejoin:round;">${escapeHtml(shortName)}</text>
        </g>`;
    })
    .join("");

  const card = document.createElement("div");
  card.className = "inline-map-card";
  card.innerHTML = `
    <div class="inline-map-title">
      <span>A* Sketch Map: ${escapeHtml(route.path[0].name)} → ${escapeHtml(route.path[route.path.length - 1].name)}</span>
      <span class="badge badge-blue">~${route.total_distance_m}m (${route.estimated_walk_min} min)</span>
    </div>
    <svg viewBox="${minX} ${minY} ${width} ${height}" style="width:100%;max-height:190px;display:block;background:#fdf8ef;border-radius:8px;border:1.5px dashed #94a3b8;">
      ${edgesSvg}
      ${nodesSvg}
    </svg>
  `;
  return card;
}

// --- Render Message Bubble + Widgets + Actions ---
function renderMessageElement(sender, text, meta = {}, msgIndex = -1) {
  const wrapper = document.createElement("div");
  wrapper.className = `msg ${sender}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = formatRichText(text);
  wrapper.appendChild(bubble);

  if (sender === "bot") {
    // Inline A* Map
    if (meta.route && meta.route.path && meta.route.path.length) {
      const mapEl = buildInlineMapSvg(meta.route, meta.map_snapshot);
      if (mapEl) wrapper.appendChild(mapEl);
    }

    // Local Document RAG Citations
    if (meta.citations && meta.citations.length) {
      const cit = document.createElement("details");
      cit.className = "citation-card";
      cit.open = meta.intent === "local_document_rag";
      const itemsHtml = meta.citations
        .map(
          (c) => `
          <div class="citation-excerpt">
            <strong>${escapeHtml(c.filename)}</strong> (Page ${c.page_num} • ${Math.round((c.score || 0) * 100)}% match)
            <div style="margin-top:3px;">${escapeHtml(c.content)}</div>
          </div>`
        )
        .join("");
      cit.innerHTML = `<summary>Sources Matched (${meta.citations.length} local document excerpt${meta.citations.length > 1 ? "s" : ""})</summary>${itemsHtml}`;
      wrapper.appendChild(cit);
    }

    // Disambiguation Suggestions (Clicking also trains AI!)
    if (meta.suggestions && meta.suggestions.length) {
      const row = document.createElement("div");
      row.className = "suggestion-row";
      meta.suggestions.forEach((s) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip";
        btn.textContent = `${s.label} (${s.score}%)`;
        btn.addEventListener("click", async () => {
          if (meta.original_query) {
            await submitFeedback(meta.original_query, s.tag, "disambiguation", s.tag);
          }
          sendQuery(s.sample_query);
        });
        row.appendChild(btn);
      });
      wrapper.appendChild(row);
    }

    // Quick Action Button
    if (meta.quick_action) {
      const row = document.createElement("div");
      row.className = "suggestion-row";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-sm btn-accent";
      if (meta.quick_action === "eligibility_checker") {
        btn.textContent = "Open Exam Eligibility Checker";
        btn.addEventListener("click", () => openModal("eligibility-modal"));
      } else if (meta.quick_action === "campus_pathfinder") {
        btn.textContent = "Open Campus Pathfinder (A*)";
        btn.addEventListener("click", () => openModal("navigator-modal"));
      }
      row.appendChild(btn);
      wrapper.appendChild(row);
    }

    // Follow-up Discussion Chips
    if (meta.follow_ups && meta.follow_ups.length) {
      const row = document.createElement("div");
      row.className = "suggestion-row";
      meta.follow_ups.forEach((fq) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip";
        btn.style.fontSize = "11px";
        btn.textContent = `↪ ${fq}`;
        btn.addEventListener("click", () => sendQuery(fq));
        row.appendChild(btn);
      });
      wrapper.appendChild(row);
    }

    // Meta Badges
    if (meta.module_used) {
      const info = document.createElement("div");
      info.className = "msg-meta";
      const pct = Math.round((meta.confidence || 0) * 100);
      const tierClass =
        meta.decision_tier === "confident"
          ? "badge-green"
          : meta.decision_tier === "ambiguous"
          ? "badge-warn"
          : "badge-red";
      info.innerHTML = `
        <span class="badge badge-teal">${escapeHtml(meta.module_used)}</span>
        <span class="badge ${tierClass}">${pct}% confidence</span>
      `;
      wrapper.appendChild(info);
    }

    // Action Bar: Copy, Read Aloud, Thumbs Up, Thumbs Down
    if (meta.module_used) {
      const actions = document.createElement("div");
      actions.className = "msg-actions";

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "action-mini-btn";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard?.writeText(text).then(() => {
          copyBtn.textContent = "Copied!";
          setTimeout(() => (copyBtn.textContent = "Copy"), 1300);
        });
      });

      const speakBtn = document.createElement("button");
      speakBtn.type = "button";
      speakBtn.className = "action-mini-btn";
      speakBtn.textContent = "🔊 Listen";
      speakBtn.addEventListener("click", () => speakText(text, speakBtn));

      const upBtn = document.createElement("button");
      upBtn.type = "button";
      upBtn.className = `action-mini-btn ${meta.voted === "up" ? "voted-up" : ""}`;
      upBtn.textContent = "👍 Helpful";

      const downBtn = document.createElement("button");
      downBtn.type = "button";
      downBtn.className = `action-mini-btn ${meta.voted === "down" ? "voted-down" : ""}`;
      downBtn.textContent = "👎 Improve";

      const corrContainer = document.createElement("div");

      upBtn.addEventListener("click", async () => {
        if (meta.voted === "up") return;
        meta.voted = "up";
        upBtn.classList.add("voted-up");
        downBtn.classList.remove("voted-down");
        corrContainer.innerHTML = "";
        persistMessageVote(msgIndex, "up");
        const queryText = meta.user_query || findPrecedingUserQuery(msgIndex);
        if (queryText && meta.intent) {
          await submitFeedback(queryText, meta.intent, "up");
        }
      });

      downBtn.addEventListener("click", () => {
        meta.voted = "down";
        downBtn.classList.add("voted-down");
        upBtn.classList.remove("voted-up");
        persistMessageVote(msgIndex, "down");
        const queryText = meta.user_query || findPrecedingUserQuery(msgIndex);
        if (!intentTopics.length) {
          if (queryText) submitFeedback(queryText, meta.intent || "", "down");
          return;
        }
        const opts = intentTopics
          .map((t) => `<option value="${escapeHtml(t.tag)}">${escapeHtml(t.label)} (${escapeHtml(t.category)})</option>`)
          .join("");
        corrContainer.innerHTML = `
          <div class="correction-box">
            <span>Teach AI what you meant:</span>
            <select class="form-control corr-sel" style="width:auto;padding:4px 8px;font-size:11.5px;">${opts}</select>
            <button class="btn btn-sm btn-accent corr-save-btn" type="button">Teach AI</button>
          </div>
        `;
        corrContainer.querySelector(".corr-save-btn").addEventListener("click", async () => {
          const chosen = corrContainer.querySelector(".corr-sel").value;
          await submitFeedback(queryText || text, meta.intent || "", "correction", chosen);
          corrContainer.innerHTML = `<span style="font-size:11.5px;color:#15803d;font-weight:700;">Thanks! Added to self-training queue.</span>`;
        });
      });

      actions.append(copyBtn, speakBtn, upBtn, downBtn);
      wrapper.appendChild(actions);
      wrapper.appendChild(corrContainer);
    }
  }

  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return { wrapper, bubble };
}

function findPrecedingUserQuery(botIdx) {
  const thread = getActiveThread();
  if (!thread || botIdx <= 0) return "";
  for (let i = botIdx - 1; i >= 0; i--) {
    if (thread.messages[i]?.sender === "user") return thread.messages[i].text;
  }
  return "";
}

function persistMessageVote(msgIndex, vote) {
  const thread = getActiveThread();
  if (thread && msgIndex >= 0 && thread.messages[msgIndex]) {
    thread.messages[msgIndex].meta = thread.messages[msgIndex].meta || {};
    thread.messages[msgIndex].meta.voted = vote;
    saveThreadsToStorage();
  }
}

function appendMessageToThread(sender, text, meta = {}) {
  const thread = getActiveThread();
  thread.messages.push({ sender, text, meta });
  thread.updatedAt = Date.now();
  if (sender === "user" && thread.title === "New Campus Discussion") {
    thread.title = text.slice(0, 34) + (text.length > 34 ? "..." : "");
    activeThreadTitleEl.textContent = thread.title;
  }
  saveThreadsToStorage();
  renderThreadList();
  return renderMessageElement(sender, text, meta, thread.messages.length - 1);
}

// --- Feedback & Self-Learning Status ---
function updateLearningBadge(status) {
  if (!status) return;
  const ver = status.active_version || "v1.0";
  const pend = status.pending_count ?? 0;
  const thr = status.threshold ?? 5;
  if (status.is_retraining) {
    learningPillEl.textContent = `${ver} • Auto-Training...`;
    learningPillEl.className = "badge badge-blue";
  } else {
    learningPillEl.textContent = `${ver} • Learn ${pend}/${thr}`;
    learningPillEl.className = "badge badge-warn";
  }
}

async function submitFeedback(query, intent, feedbackType, correctedIntent = null) {
  try {
    const res = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: activeThreadId,
        query,
        intent,
        feedback_type: feedbackType,
        corrected_intent: correctedIntent,
      }),
    });
    const data = await res.json();
    updateLearningBadge(data.learning_status);
    if (data.retrain_triggered) {
      setTimeout(pollLearningStatus, 3500);
    }
  } catch {}
}

async function pollLearningStatus() {
  try {
    const res = await fetch("/api/learning/status");
    const data = await res.json();
    updateLearningBadge({
      active_version: data.active_version,
      pending_count: data.pending_count,
      threshold: data.threshold,
      is_retraining: data.is_retraining,
    });
    if (data.model_metrics?.train_accuracy) {
      document.getElementById("model-badge").textContent = `MLP Accuracy: ${data.model_metrics.train_accuracy}%`;
    }
    if (data.is_retraining) {
      setTimeout(pollLearningStatus, 3000);
    }
  } catch {}
}

// --- Typing Indicator & Inspector ---
function addTypingIndicator(statusText = "Thinking & sketching answer") {
  const wrapper = document.createElement("div");
  wrapper.className = "msg bot";
  wrapper.id = "typing-indicator";
  wrapper.innerHTML = `
    <div class="typing-bubble">
      <span class="pencil-wiggle">&#9998;</span>
      <span id="typing-status-label">${escapeHtml(statusText)}</span>
      <span class="dot-bounce"><span></span><span></span><span></span></span>
    </div>
  `;
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return wrapper;
}

function updateInspector(data) {
  const trace = data.trace || {};
  const pct = Math.round((data.confidence || 0) * 100);
  const ls = data.learning_status || {};
  const ctx = data.context_state || {};

  if (ls.active_version) updateLearningBadge(ls);

  const nnBarsHtml = (data.top_nn || [])
    .map(
      (item) => `
      <div class="nn-bar-row">
        <div class="nn-bar-label"><span>${escapeHtml(item.label)}</span><span>${item.prob}%</span></div>
        <div class="nn-bar-track"><div class="nn-bar-fill" style="width:${item.prob}%"></div></div>
      </div>`
    )
    .join("");

  const lines = Object.entries(trace)
    .map(([k, v], idx) => {
      const delay = (idx + 1) * 0.05;
      if (Array.isArray(v)) {
        const items = v.map((x) => `<li>${escapeHtml(x)}</li>`).join("");
        return `<div class="trace-card" style="animation-delay:${delay}s"><h4>${escapeHtml(k.replace(/_/g, " ").toUpperCase())}</h4><ul>${items}</ul></div>`;
      }
      return `<div class="trace-card" style="animation-delay:${delay}s"><h4>${escapeHtml(k.replace(/_/g, " ").toUpperCase())}</h4><p>${escapeHtml(v)}</p></div>`;
    })
    .join("");

  const learnPct = Math.min(100, Math.round(((ls.pending_count || 0) / (ls.threshold || 5)) * 100));

  inspectorBody.innerHTML = `
    <div class="trace-card">
      <h4>Active Pipeline Decision</h4>
      <p><strong>Intent:</strong> ${escapeHtml(data.intent || "-")}<br>
         <strong>Confidence:</strong> ${pct}% (${escapeHtml(data.decision_tier || "-")})<br>
         <strong>Engine:</strong> ${escapeHtml(data.module_used || "-")}</p>
      <div class="conf-meter"><div class="conf-fill" id="conf-fill-bar" style="width:0%"></div></div>
      ${nnBarsHtml ? `<div style="margin-top:10px;"><strong style="font-size:11px;">Top Neural Probabilities</strong>${nnBarsHtml}</div>` : ""}
    </div>
    <div class="trace-card">
      <h4>Conversation Memory State</h4>
      <p><strong>Semester:</strong> ${escapeHtml(ctx.semester || semesterSelectEl.value || "All")}<br>
         <strong>Last Location:</strong> ${escapeHtml(ctx.last_location || "None")}<br>
         <strong>Last Topic:</strong> ${escapeHtml(ctx.last_intent || "None")}</p>
    </div>
    <div class="trace-card">
      <h4>Autonomous Self-Learning (${escapeHtml(ls.active_version || "v1.0")})</h4>
      <p>${ls.is_retraining ? "Background TensorFlow training active..." : `${ls.pending_count || 0} / ${ls.threshold || 5} verified signals toward next auto-retrain`}</p>
      <div class="conf-meter"><div class="conf-fill" style="width:${learnPct}%;background:linear-gradient(90deg,#f59e0b,#16a34a)"></div></div>
    </div>
    ${lines}
  `;

  requestAnimationFrame(() => {
    const bar = document.getElementById("conf-fill-bar");
    if (bar) bar.style.width = `${pct}%`;
  });
}

// --- Streaming Query Sender ---
async function sendQuery(text) {
  const trimmed = text.trim();
  if (!trimmed || isSending) return;
  isSending = true;

  appendMessageToThread("user", trimmed);
  chatInput.value = "";
  chatInput.style.height = "auto";
  const typingEl = addTypingIndicator("Checking conversation context & rules...");

  try {
    const res = await fetch("/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: trimmed,
        session_id: activeThreadId,
        semester: semesterSelectEl.value || null,
      }),
    });

    if (!res.ok || !res.body) {
      throw new Error("Stream failed");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let streamedBubble = null;
    let streamedWrapper = null;
    let accumulated = "";
    let finalPayload = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const evt of events) {
        const lines = evt.split("\n");
        let eventName = "message";
        let dataLine = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLine += line.slice(5).trim();
        }
        if (!dataLine) continue;
        const payload = JSON.parse(dataLine);

        if (eventName === "status") {
          const statusLbl = document.getElementById("typing-status-label");
          if (statusLbl && payload.step) statusLbl.textContent = payload.step;
        } else if (eventName === "delta") {
          if (!streamedBubble) {
            typingEl.remove();
            streamedWrapper = document.createElement("div");
            streamedWrapper.className = "msg bot";
            streamedBubble = document.createElement("div");
            streamedBubble.className = "bubble";
            streamedWrapper.appendChild(streamedBubble);
            chatMessages.appendChild(streamedWrapper);
          }
          accumulated += payload.text || "";
          streamedBubble.innerHTML = formatRichText(accumulated);
          chatMessages.scrollTop = chatMessages.scrollHeight;
        } else if (eventName === "done") {
          finalPayload = payload;
        }
      }
    }

    if (typingEl.isConnected) typingEl.remove();
    if (streamedWrapper) streamedWrapper.remove();

    if (finalPayload) {
      finalPayload.user_query = trimmed;
      appendMessageToThread("bot", finalPayload.reply, finalPayload);
      updateInspector(finalPayload);
    }
  } catch (err) {
    if (typingEl.isConnected) typingEl.remove();
    appendMessageToThread("bot", "Sorry, I had trouble reaching the server. Please verify it is running.");
  } finally {
    isSending = false;
  }
}

// --- Document Upload (Local RAG) ---
async function uploadDocumentFile(file) {
  if (!file) return;
  const formData = new FormData();
  formData.append("session_id", activeThreadId);
  formData.append("file", file);

  const chip = document.createElement("span");
  chip.className = "badge badge-warn";
  chip.textContent = `Indexing ${file.name}...`;
  composerAttachmentsEl.appendChild(chip);

  try {
    const res = await fetch("/api/docs/upload", { method: "POST", body: formData });
    const data = await res.json();
    chip.remove();
    if (!res.ok) {
      alert(data.detail || "Could not upload document.");
      return;
    }
    await refreshDocumentsList();
    appendMessageToThread(
      "bot",
      `Indexed **${data.document.filename}** (${data.document.page_count} page(s), ${data.document.chunk_count} searchable sections) locally! Ask me anything from this document.`
    );
  } catch {
    chip.remove();
    alert("Document upload failed.");
  }
}

async function refreshDocumentsList() {
  try {
    const res = await fetch(`/api/docs?session_id=${encodeURIComponent(activeThreadId)}`);
    const data = await res.json();
    const docs = data.documents || [];
    composerAttachmentsEl.innerHTML = docs
      .filter((d) => d.scope === "session")
      .map((d) => `<span class="badge badge-green">&#128196; ${escapeHtml(d.filename)} (${d.page_count}p)</span>`)
      .join("");

    if (!docs.length) {
      docMiniListEl.innerHTML = `<span style="font-size:11.5px;color:#64748b;">No documents attached yet.</span>`;
      return;
    }
    docMiniListEl.innerHTML = docs
      .map(
        (d) => `
        <div class="doc-mini-item ${d.scope === "official" ? "official" : ""}">
          <span class="thread-title" title="${escapeHtml(d.filename)}">
            ${d.scope === "official" ? "[Official] " : ""}${escapeHtml(d.filename)} (${d.page_count}p)
          </span>
          ${d.scope === "session" ? `<button class="thread-del" data-del-doc="${d.id}" type="button" title="Remove">&times;</button>` : ""}
        </div>`
      )
      .join("");

    docMiniListEl.querySelectorAll("[data-del-doc]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await fetch(`/api/docs/${btn.dataset.delDoc}?session_id=${encodeURIComponent(activeThreadId)}`, {
          method: "DELETE",
        });
        refreshDocumentsList();
      });
    });
  } catch {}
}

// --- Voice Input (Web Speech API) & Read Aloud ---
function speakText(text, btn) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const clean = text.replace(/\*\*/g, "").replace(/`/g, "");
  const utter = new SpeechSynthesisUtterance(clean);
  utter.rate = 1.02;
  btn.textContent = "🔊 Playing...";
  utter.onend = () => (btn.textContent = "🔊 Listen");
  window.speechSynthesis.speak(utter);
}

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
  const recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  let recording = false;

  voiceBtn.addEventListener("click", () => {
    if (recording) {
      recognition.stop();
      return;
    }
    recording = true;
    voiceBtn.classList.add("recording");
    recognition.start();
  });
  recognition.onresult = (event) => {
    const transcript = event.results?.[0]?.[0]?.transcript || "";
    if (transcript) {
      chatInput.value = (chatInput.value ? chatInput.value + " " : "") + transcript;
      chatInput.focus();
    }
  };
  recognition.onend = () => {
    recording = false;
    voiceBtn.classList.remove("recording");
  };
  recognition.onerror = () => {
    recording = false;
    voiceBtn.classList.remove("recording");
  };
} else {
  voiceBtn.style.display = "none";
}

// --- Event Listeners ---
chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendQuery(chatInput.value);
});

chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendQuery(chatInput.value);
  }
});

chatInput.addEventListener("input", () => {
  chatInput.style.height = "auto";
  const nextHeight = Math.min(chatInput.scrollHeight, 120);
  chatInput.style.height = nextHeight + "px";
  chatInput.style.overflowY = chatInput.scrollHeight > 120 ? "auto" : "hidden";
});

document.getElementById("new-chat-btn").addEventListener("click", createNewThread);
threadSearchEl.addEventListener("input", renderThreadList);

semesterSelectEl.addEventListener("change", () => {
  const thread = getActiveThread();
  thread.semester = semesterSelectEl.value;
  saveThreadsToStorage();
});

document.getElementById("attach-doc-btn").addEventListener("click", () => docFileInput.click());
document.getElementById("sidebar-upload-btn").addEventListener("click", () => docFileInput.click());
docFileInput.addEventListener("change", () => {
  if (docFileInput.files && docFileInput.files[0]) {
    uploadDocumentFile(docFileInput.files[0]);
    docFileInput.value = "";
  }
});

document.getElementById("export-chat-btn").addEventListener("click", () => {
  const thread = getActiveThread();
  const lines = (thread.messages || []).map(
    (m) => `[${m.sender === "user" ? "Student" : "CampusAssist AI"}]\n${m.text}\n`
  );
  const blob = new Blob([`CampusAssist AI — ${thread.title}\n\n` + lines.join("\n---\n\n")], {
    type: "text/plain;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${(thread.title || "campusassist_chat").replace(/[^a-z0-9]/gi, "_")}.txt`;
  a.click();
  URL.revokeObjectURL(url);
});

document.querySelectorAll("#quick-chips .chip").forEach((btn) => {
  btn.addEventListener("click", () => sendQuery(btn.dataset.q));
});

toggleInspectorBtn.addEventListener("click", () => {
  appShell.classList.toggle("no-inspector");
  const isOn = !appShell.classList.contains("no-inspector");
  toggleInspectorBtn.classList.toggle("active", isOn);
  inspectorState.textContent = isOn ? "ON" : "OFF";
});

function openModal(id) {
  document.getElementById(id).classList.add("open");
}

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById(btn.dataset.close).classList.remove("open");
  });
});

document.getElementById("open-eligibility-btn").addEventListener("click", () => openModal("eligibility-modal"));
document.getElementById("open-navigator-btn").addEventListener("click", () => openModal("navigator-modal"));

document.getElementById("eligibility-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    attendance: parseFloat(document.getElementById("elig-attendance").value),
    medical_certificate: document.getElementById("elig-medical").checked,
    fee_cleared: document.getElementById("elig-fees").checked,
  };
  const res = await fetch("/api/tools/eligibility", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  const traceHtml = data.trace.map((t) => `<li>${escapeHtml(t)}</li>`).join("");
  document.getElementById("eligibility-result").innerHTML = `
    <div class="result-box">
      <strong>${escapeHtml(data.title)}</strong> <span class="badge badge-blue">${escapeHtml(data.rule_id)}</span>
      <p style="margin:6px 0;">${escapeHtml(data.explanation)}</p>
      <p><strong>Next Step:</strong> ${escapeHtml(data.next_step)}</p>
      <div style="margin-top:8px;"><strong>Forward-Chaining Trace:</strong><ul style="padding-left:18px;margin-top:4px;">${traceHtml}</ul></div>
    </div>
  `;
});

document.getElementById("navigator-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    start: document.getElementById("nav-start").value,
    goal: document.getElementById("nav-goal").value,
  };
  const res = await fetch("/api/tools/navigate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  const stepsHtml = data.steps.map((s) => `<li>${escapeHtml(s)}</li>`).join("");
  document.getElementById("navigator-result").innerHTML = `
    <div class="result-box">
      <strong>Shortest Route: ~${data.total_distance_m} m (~${data.estimated_walk_min} min walk)</strong>
      <p style="margin:4px 0;font-size:12px;color:#475569;">
        Search Comparison: A* explored <strong>${data.nodes_explored}</strong> nodes vs BFS <strong>${data.bfs_nodes_explored}</strong> nodes.
      </p>
      <ol style="padding-left:18px;margin-top:8px;">${stepsHtml}</ol>
    </div>
  `;
});

async function loadInitialInfo() {
  try {
    const res = await fetch("/api/info");
    const info = await res.json();

    document.getElementById("college-title").textContent = `CampusAssist AI — ${info.college_name}`;
    const m = info.model_metrics || {};
    document.getElementById("model-badge").textContent = `MLP: ${m.train_accuracy || "--"}%`;
    cachedModelSummaryText =
      `Trained on ${m.num_samples || 0} phrases across ${m.num_intents || 0} intents (Val: ${m.val_accuracy || m.train_accuracy || 0}%).`;
    const summaryEl = document.getElementById("model-summary-text");
    if (summaryEl) {
      summaryEl.textContent = cachedModelSummaryText;
    }

    globalMapSnapshot = info.map_snapshot || null;
    intentTopics = info.intent_topics || [];
    updateLearningBadge(info.learning_status);

    campusLocations = info.locations || [];
    const startSel = document.getElementById("nav-start");
    const goalSel = document.getElementById("nav-goal");
    startSel.innerHTML = "";
    goalSel.innerHTML = "";
    campusLocations.forEach((loc) => {
      startSel.add(new Option(loc.name, loc.id));
      goalSel.add(new Option(loc.name, loc.id));
    });
    if (campusLocations.length > 1) {
      goalSel.value = "ai_lab";
    }

    const noticesBox = document.getElementById("sidebar-notices");
    if (!info.notices || !info.notices.length) {
      noticesBox.innerHTML = "<p style='font-size:12px;color:#64748b;'>No active notices.</p>";
    } else {
      noticesBox.innerHTML = info.notices
        .map(
          (n) => `
          <div class="notice-mini">
            <div class="cat">${escapeHtml(n.category)} • ${escapeHtml(n.created_at)}</div>
            <div class="title">${escapeHtml(n.title)}</div>
            <div class="desc">${escapeHtml(n.content)}</div>
          </div>`
        )
        .join("");
    }
  } catch (err) {
    console.error("Failed to load initial info", err);
  }
}

loadThreadsFromStorage();
switchThread(activeThreadId);
loadInitialInfo();

// Support deep-linked starter queries from the Landing Page (?q=...)
const initialQuery = new URLSearchParams(window.location.search).get("q");
if (initialQuery && initialQuery.trim()) {
  setTimeout(() => sendQuery(initialQuery.trim()), 250);
}
