const chatMessages = document.getElementById("chat-messages");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const inspectorBody = document.getElementById("inspector-body");
const appShell = document.getElementById("app-shell");
const toggleInspectorBtn = document.getElementById("toggle-inspector");
const inspectorState = document.getElementById("inspector-state");

let campusLocations = [];

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatRichText(text) {
  return escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function addTypingIndicator() {
  const wrapper = document.createElement("div");
  wrapper.className = "msg bot";
  wrapper.id = "typing-indicator";
  wrapper.innerHTML = `
    <div class="typing-bubble">
      <span class="pencil-wiggle">&#9998;</span>
      <span>Thinking & sketching answer</span>
      <span class="dot-bounce"><span></span><span></span><span></span></span>
    </div>
  `;
  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return wrapper;
}

function addMessage(sender, text, meta = {}) {
  const wrapper = document.createElement("div");
  wrapper.className = `msg ${sender}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = formatRichText(text);
  wrapper.appendChild(bubble);

  if (sender === "bot" && meta.suggestions && meta.suggestions.length) {
    const row = document.createElement("div");
    row.className = "suggestion-row";
    meta.suggestions.forEach((s) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip";
      btn.textContent = `${s.label} (${s.score}%)`;
      btn.addEventListener("click", () => sendQuery(s.sample_query));
      row.appendChild(btn);
    });
    wrapper.appendChild(row);
  }

  if (sender === "bot" && meta.quick_action) {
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

  if (sender === "bot" && meta.module_used) {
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

  chatMessages.appendChild(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function updateInspector(data) {
  const trace = data.trace || {};
  const pct = Math.round((data.confidence || 0) * 100);
  const lines = Object.entries(trace)
    .map(([k, v], idx) => {
      const delay = (idx + 1) * 0.06;
      if (Array.isArray(v)) {
        const items = v.map((x) => `<li>${escapeHtml(x)}</li>`).join("");
        return `<div class="trace-card" style="animation-delay:${delay}s"><h4>${escapeHtml(k.replace(/_/g, " ").toUpperCase())}</h4><ul>${items}</ul></div>`;
      }
      return `<div class="trace-card" style="animation-delay:${delay}s"><h4>${escapeHtml(k.replace(/_/g, " ").toUpperCase())}</h4><p>${escapeHtml(v)}</p></div>`;
    })
    .join("");

  inspectorBody.innerHTML = `
    <div class="trace-card">
      <h4>Active Pipeline Decision</h4>
      <p><strong>Intent:</strong> ${escapeHtml(data.intent || "-")}<br>
         <strong>Confidence:</strong> ${pct}% (${escapeHtml(data.decision_tier || "-")})<br>
         <strong>Engine:</strong> ${escapeHtml(data.module_used || "-")}</p>
      <div class="conf-meter"><div class="conf-fill" id="conf-fill-bar" style="width:0%"></div></div>
    </div>
    ${lines}
  `;

  requestAnimationFrame(() => {
    const bar = document.getElementById("conf-fill-bar");
    if (bar) bar.style.width = `${pct}%`;
  });
}

async function sendQuery(text) {
  const trimmed = text.trim();
  if (!trimmed) return;
  addMessage("user", trimmed);
  chatInput.value = "";
  const typingEl = addTypingIndicator();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: trimmed }),
    });
    const data = await res.json();
    typingEl.remove();
    addMessage("bot", data.reply, data);
    updateInspector(data);
  } catch (err) {
    typingEl.remove();
    addMessage("bot", "Sorry, I could not reach the local server. Please check if FastAPI is running.");
  }
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendQuery(chatInput.value);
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
    document.getElementById("model-badge").textContent = `MLP Accuracy: ${m.train_accuracy || "--"}%`;
    document.getElementById("model-summary-text").textContent =
      `Trained on ${m.num_samples || 0} phrases across ${m.num_intents || 0} intents (Accuracy: ${m.train_accuracy || 0}%).`;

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

loadInitialInfo();
addMessage(
  "bot",
  "Hello! I'm **CampusAssist AI**, your smart college assistant for **all semesters (Sem I – Sem VIII)**.\nAsk me about **any semester syllabus**, **SGPA/CGPA**, **backlogs**, **exam eligibility**, **fees**, **scholarships**, **Wi-Fi/ERP**, **internships**, or **campus directions**!"
);

// Support deep-linked starter queries from the Landing Page (?q=...)
const initialQuery = new URLSearchParams(window.location.search).get("q");
if (initialQuery && initialQuery.trim()) {
  setTimeout(() => sendQuery(initialQuery.trim()), 250);
}
