let authToken = localStorage.getItem("campus_admin_token") || "";
let cachedIntents = [];

const loginView = document.getElementById("login-view");
const dashboardView = document.getElementById("dashboard-view");
const retrainBtn = document.getElementById("retrain-btn");
const logoutBtn = document.getElementById("logout-btn");

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    authToken = "";
    localStorage.removeItem("campus_admin_token");
    showLogin();
    throw new Error("Unauthorized");
  }
  return res;
}

function showLogin() {
  loginView.style.display = "block";
  dashboardView.style.display = "none";
  retrainBtn.style.display = "none";
  logoutBtn.style.display = "none";
}

function showDashboard() {
  loginView.style.display = "none";
  dashboardView.style.display = "block";
  retrainBtn.style.display = "inline-flex";
  logoutBtn.style.display = "inline-flex";
}

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  document.getElementById("login-error").textContent = "";
  const username = document.getElementById("login-user").value;
  const password = document.getElementById("login-pass").value;

  const res = await fetch("/api/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });

  if (!res.ok) {
    document.getElementById("login-error").textContent = "Invalid credentials.";
    return;
  }

  const data = await res.json();
  authToken = data.token;
  localStorage.setItem("campus_admin_token", authToken);
  showDashboard();
  await loadOverview();
});

logoutBtn.addEventListener("click", async () => {
  try {
    await apiFetch("/api/admin/logout", { method: "POST" });
  } catch {}
  authToken = "";
  localStorage.removeItem("campus_admin_token");
  showLogin();
});

retrainBtn.addEventListener("click", async () => {
  retrainBtn.disabled = true;
  retrainBtn.textContent = "Training TensorFlow MLP...";
  try {
    const res = await apiFetch("/api/admin/retrain", { method: "POST" });
    const data = await res.json();
    alert(`Model retrained! Accuracy: ${data.model_metrics.train_accuracy}% (${data.model_metrics.num_samples} samples)`);
    await loadOverview();
  } finally {
    retrainBtn.disabled = false;
    retrainBtn.textContent = "Retrain AI Model";
  }
});

// Tabs
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-pane").forEach((p) => (p.style.display = "none"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).style.display = "block";
  });
});

async function loadOverview() {
  const [ovRes, intRes] = await Promise.all([
    apiFetch("/api/admin/overview"),
    apiFetch("/api/admin/intents"),
  ]);
  const ov = await ovRes.json();
  const intData = await intRes.json();
  cachedIntents = intData.intents || [];

  const analytics = ov.analytics || {};
  document.getElementById("kpi-total").textContent = analytics.total_queries ?? 0;
  document.getElementById("kpi-pending").textContent = analytics.pending_unanswered ?? 0;
  document.getElementById("kpi-conf").textContent = `${analytics.avg_confidence ?? 0}%`;
  document.getElementById("kpi-acc").textContent = `${ov.model_metrics?.train_accuracy ?? 0}%`;

  renderUnanswered(ov.unanswered || []);
  renderIntents(cachedIntents);
  renderNotices(ov.notices || []);
  renderAnalytics(analytics);
  renderLearning(ov.learning || {});
  renderAdminDocs(ov.documents || []);
}

function renderUnanswered(items) {
  const box = document.getElementById("unanswered-list");
  if (!items.length) {
    box.innerHTML = `<p style="color:#15803d;font-weight:600;">Inbox clear! No pending unanswered student queries.</p>`;
    return;
  }

  const intentOptions = cachedIntents
    .map((i) => `<option value="${escapeHtml(i.tag)}">${escapeHtml(i.tag)} (${escapeHtml(i.category)})</option>`)
    .join("");

  box.innerHTML = items
    .map(
      (q) => `
      <div class="card" style="background:#f8fafc;box-shadow:none;" data-qid="${q.id}">
        <div style="display:flex;justify-content:space-between;gap:10px;align-items:center;">
          <strong>"${escapeHtml(q.query)}"</strong>
          <span class="badge badge-warn">${Math.round(q.confidence * 100)}% conf • ${escapeHtml(q.created_at)}</span>
        </div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px;">
          <div>
            <label style="font-size:11px;font-weight:600;">Add to Existing Intent:</label>
            <div style="display:flex;gap:6px;margin-top:4px;">
              <select class="form-control existing-select">${intentOptions}</select>
              <button class="btn btn-sm btn-primary resolve-existing-btn" type="button">Map & Retrain</button>
            </div>
          </div>
          <div>
            <label style="font-size:11px;font-weight:600;">Or Create New FAQ Tag & Answer:</label>
            <input class="form-control new-tag-input" placeholder="new_intent_tag" style="margin-top:4px;margin-bottom:4px;" />
            <input class="form-control new-resp-input" placeholder="Official answer for students..." />
            <div style="margin-top:6px;display:flex;gap:6px;">
              <button class="btn btn-sm btn-accent resolve-new-btn" type="button">Create FAQ & Retrain</button>
              <button class="btn btn-sm btn-danger dismiss-btn" type="button">Dismiss</button>
            </div>
          </div>
        </div>
      </div>`
    )
    .join("");

  box.querySelectorAll(".resolve-existing-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const card = btn.closest("[data-qid]");
      const qid = card.dataset.qid;
      const target_tag = card.querySelector(".existing-select").value;
      await apiFetch(`/api/admin/unanswered/${qid}/resolve`, {
        method: "POST",
        body: JSON.stringify({ mode: "existing", target_tag, retrain_now: true }),
      });
      await loadOverview();
    });
  });

  box.querySelectorAll(".resolve-new-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const card = btn.closest("[data-qid]");
      const qid = card.dataset.qid;
      const target_tag = card.querySelector(".new-tag-input").value.trim();
      const response_text = card.querySelector(".new-resp-input").value.trim();
      if (!target_tag || !response_text) {
        alert("Please provide both a new intent tag and an answer.");
        return;
      }
      await apiFetch(`/api/admin/unanswered/${qid}/resolve`, {
        method: "POST",
        body: JSON.stringify({
          mode: "new",
          target_tag,
          category: "General",
          response_text,
          retrain_now: true,
        }),
      });
      await loadOverview();
    });
  });

  box.querySelectorAll(".dismiss-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const card = btn.closest("[data-qid]");
      await apiFetch(`/api/admin/unanswered/${card.dataset.qid}`, { method: "DELETE" });
      await loadOverview();
    });
  });
}

function renderIntents(intents) {
  const tbody = document.getElementById("intents-tbody");
  tbody.innerHTML = intents
    .map(
      (i) => `
      <tr>
        <td><code>${escapeHtml(i.tag)}</code></td>
        <td><span class="badge badge-blue">${escapeHtml(i.category || "General")}</span></td>
        <td>${escapeHtml((i.patterns || []).slice(0, 3).join(" | "))} (${(i.patterns || []).length})</td>
        <td>${escapeHtml((i.responses?.[0] || "").slice(0, 100))}...</td>
        <td style="white-space:nowrap;">
          <button class="btn btn-sm edit-intent-btn" data-tag="${escapeHtml(i.tag)}" type="button">Edit</button>
          <button class="btn btn-sm btn-danger del-intent-btn" data-tag="${escapeHtml(i.tag)}" type="button">Delete</button>
        </td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll(".edit-intent-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const found = cachedIntents.find((x) => x.tag === btn.dataset.tag);
      if (!found) return;
      document.getElementById("intent-tag").value = found.tag;
      document.getElementById("intent-cat").value = found.category || "General";
      document.getElementById("intent-patterns").value = (found.patterns || []).join("\n");
      document.getElementById("intent-response").value = (found.responses || [])[0] || "";
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });

  tbody.querySelectorAll(".del-intent-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm(`Delete intent '${btn.dataset.tag}'?`)) return;
      await apiFetch(`/api/admin/intents/${btn.dataset.tag}`, { method: "DELETE" });
      await loadOverview();
    });
  });
}

document.getElementById("intent-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    tag: document.getElementById("intent-tag").value,
    category: document.getElementById("intent-cat").value,
    patterns: document.getElementById("intent-patterns").value.split("\n").map((s) => s.trim()).filter(Boolean),
    responses: [document.getElementById("intent-response").value.trim()],
  };
  await apiFetch("/api/admin/intents", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  e.target.reset();
  alert("Saved FAQ! Click 'Retrain AI Model' in the top bar when ready.");
  await loadOverview();
});

function renderNotices(notices) {
  const box = document.getElementById("admin-notices-list");
  box.innerHTML = notices
    .map(
      (n) => `
      <div class="notice-mini" style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
        <div>
          <div class="cat">${escapeHtml(n.category)} • ${escapeHtml(n.created_at)}</div>
          <div class="title">${escapeHtml(n.title)}</div>
          <div class="desc">${escapeHtml(n.content)}</div>
        </div>
        <button class="btn btn-sm btn-danger del-notice-btn" data-id="${n.id}" type="button">Delete</button>
      </div>`
    )
    .join("");

  box.querySelectorAll(".del-notice-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/admin/notices/${btn.dataset.id}`, { method: "DELETE" });
      await loadOverview();
    });
  });
}

document.getElementById("notice-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    title: document.getElementById("notice-title").value,
    category: document.getElementById("notice-cat").value,
    content: document.getElementById("notice-content").value,
  };
  await apiFetch("/api/admin/notices", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  e.target.reset();
  await loadOverview();
});

function renderAnalytics(analytics) {
  const topBox = document.getElementById("top-intents-box");
  const top = analytics.top_intents || [];
  topBox.innerHTML = top.length
    ? top.map((t) => `<span class="badge badge-blue" style="margin-right:6px;">${escapeHtml(t.intent)}: ${t.count}</span>`).join("")
    : "<p style='font-size:13px;color:#64748b;'>No queries logged yet.</p>";

  const tbody = document.getElementById("logs-tbody");
  tbody.innerHTML = (analytics.recent_logs || [])
    .map(
      (r) => `
      <tr>
        <td>${escapeHtml(r.created_at)}</td>
        <td>${escapeHtml(r.query)}</td>
        <td><code>${escapeHtml(r.predicted_intent)}</code></td>
        <td>${Math.round((r.confidence || 0) * 100)}%</td>
        <td><span class="badge ${r.decision_tier === "confident" ? "badge-green" : r.decision_tier === "ambiguous" ? "badge-warn" : "badge-red"}">${escapeHtml(r.decision_tier)}</span></td>
        <td>${escapeHtml(r.module_used)}</td>
      </tr>`
    )
    .join("");
}

function renderLearning(learning) {
  const sumBox = document.getElementById("learning-summary-box");
  if (!sumBox) return;
  const pend = learning.pending_count ?? 0;
  const thr = learning.threshold ?? 5;
  sumBox.innerHTML = `
    <span class="badge badge-blue">Active Version: ${escapeHtml(learning.active_version || "v1.0")}</span>
    <span class="badge badge-warn">Buffer: ${pend} / ${thr} verified signals</span>
    <span class="badge badge-green">Total Promoted Signals: ${learning.total_promoted_samples ?? 0}</span>
    <span class="badge badge-teal">Feedback Events: ${learning.total_feedback_events ?? 0}</span>
  `;

  const bufEl = document.getElementById("learning-buffer-list");
  const samples = learning.pending_samples || [];
  bufEl.innerHTML = samples.length
    ? samples
        .map(
          (s) => `<span class="badge badge-blue" style="margin:3px;">"${escapeHtml(s.query)}" → ${escapeHtml(s.confirmed_intent)} (${escapeHtml(s.source)})</span>`
        )
        .join("")
    : `<p style="font-size:12px;color:#64748b;">Buffer empty — collects student thumbs-up, disambiguation clicks, and corrections automatically.</p>`;

  const verBody = document.getElementById("versions-tbody");
  verBody.innerHTML = (learning.versions || [])
    .map(
      (v) => `
      <tr>
        <td><strong>${escapeHtml(v.version_label)}</strong></td>
        <td><span class="badge ${v.status === "rejected" ? "badge-red" : "badge-green"}">${escapeHtml(v.status)}</span></td>
        <td>${v.num_samples} (+${v.new_samples_added})</td>
        <td>${v.train_accuracy}%</td>
        <td>${v.val_accuracy}%</td>
        <td style="font-size:12px;">${escapeHtml(v.notes)}</td>
        <td>${escapeHtml(v.created_at)}</td>
      </tr>`
    )
    .join("");
}

function renderAdminDocs(docs) {
  const box = document.getElementById("admin-docs-list");
  if (!box) return;
  const official = docs.filter((d) => d.scope === "official");
  if (!official.length) {
    box.innerHTML = `<p style="font-size:13px;color:#64748b;">No official documents uploaded yet.</p>`;
    return;
  }
  box.innerHTML = official
    .map(
      (d) => `
      <div class="notice-mini" style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
        <div>
          <div class="cat">${escapeHtml(d.created_at)} • ${d.page_count} page(s) • ${d.chunk_count} chunks</div>
          <div class="title">${escapeHtml(d.filename)}</div>
        </div>
        <button class="btn btn-sm btn-danger del-admin-doc-btn" data-id="${d.id}" type="button">Delete</button>
      </div>`
    )
    .join("");

  box.querySelectorAll(".del-admin-doc-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await apiFetch(`/api/admin/docs/${btn.dataset.id}`, { method: "DELETE" });
      await loadOverview();
    });
  });
}

document.getElementById("admin-doc-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileEl = document.getElementById("admin-doc-file");
  if (!fileEl.files || !fileEl.files[0]) return;
  const fd = new FormData();
  fd.append("file", fileEl.files[0]);
  const res = await fetch("/api/admin/docs/upload", {
    method: "POST",
    headers: { Authorization: `Bearer ${authToken}` },
    body: fd,
  });
  if (!res.ok) {
    const err = await res.json();
    alert(err.detail || "Upload failed");
    return;
  }
  fileEl.value = "";
  await loadOverview();
});

document.getElementById("export-kb-btn")?.addEventListener("click", async () => {
  const res = await apiFetch("/api/admin/export");
  const data = await res.json();
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `campusassist_learned_kb_${Date.now()}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

if (authToken) {
  showDashboard();
  loadOverview().catch(() => {});
} else {
  showLogin();
}
