"""Generate crisp academic diagrams for Chapter 4 and Chapter 5 of the Project Report."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle

OUT_DIR = Path(__file__).resolve().parent / "assets"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle="", fc="#eff6ff", ec="#1e3a8a", title_size=10, sub_size=8.2):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.02",
        facecolor=fc, edgecolor=ec, linewidth=1.6
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=title_size, fontweight="bold", color="#0f172a")
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=sub_size, color="#334155")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_size, fontweight="bold", color="#0f172a")


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#1e293b", lw=1.4, lx_off=0.0, ly_off=0.0):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, mutation_scale=13)
    )
    if label:
        mx, my = (x1 + x2) / 2 + lx_off, (y1 + y2) / 2 + ly_off
        ax.text(mx, my, label, ha="center", va="center", fontsize=7.8, color="#1e293b",
                bbox=dict(boxstyle="round,pad=0.15", fc="#ffffff", ec="none", alpha=0.88))


def make_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.96, "Proposed System Architecture — CampusAssist AI", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    # Tier 1: Presentation Layer
    ax.add_patch(FancyBboxPatch((0.04, 0.76), 0.92, 0.15, boxstyle="round,pad=0.01", fc="#f8fafc", ec="#94a3b8", ls="--", lw=1.2))
    ax.text(0.06, 0.89, "1. Presentation Layer (Offline HTML5 / CSS3 / Vanilla JS)", fontsize=9, fontweight="bold", color="#1e40af")
    draw_box(ax, 0.07, 0.78, 0.25, 0.085, "Landing Portal (/)", "Stats & Quick Launch", fc="#fef9c3", ec="#a16207")
    draw_box(ax, 0.37, 0.78, 0.26, 0.085, "Student Chat (/chat)", "Chat + Reasoning Inspector", fc="#dbeafe", ec="#1d4ed8")
    draw_box(ax, 0.68, 0.78, 0.25, 0.085, "Professor Portal (/admin)", "FAQs, Notices & Retrain", fc="#dcfce7", ec="#15803d")

    # Tier 2: API Layer
    ax.add_patch(FancyBboxPatch((0.04, 0.54), 0.92, 0.15, boxstyle="round,pad=0.01", fc="#f8fafc", ec="#94a3b8", ls="--", lw=1.2))
    ax.text(0.06, 0.67, "2. Application & API Layer (FastAPI / Uvicorn)", fontsize=9, fontweight="bold", color="#1e40af")
    draw_box(ax, 0.12, 0.56, 0.48, 0.085, "REST API Endpoints (app.py)", "/api/chat, /api/tools/*, /api/notices, /api/admin/*", fc="#e0e7ff", ec="#3730a3")
    draw_box(ax, 0.65, 0.56, 0.26, 0.085, "Bearer Session Auth", "SHA-256 + Token Store", fc="#fce7f3", ec="#9d174d")

    # Tier 3: AI & Reasoning Engine
    ax.add_patch(FancyBboxPatch((0.04, 0.26), 0.92, 0.22, boxstyle="round,pad=0.01", fc="#f8fafc", ec="#94a3b8", ls="--", lw=1.2))
    ax.text(0.06, 0.46, "3. Hybrid AI & Reasoning Layer (ai/)", fontsize=9, fontweight="bold", color="#1e40af")
    draw_box(ax, 0.30, 0.365, 0.40, 0.075, "Agent Orchestrator (agent.py)", "Perceive -> Route -> Reason -> Log", fc="#ede9fe", ec="#5b21b6")
    draw_box(ax, 0.06, 0.275, 0.20, 0.072, "A* Navigator", "search_engine.py", fc="#cffafe", ec="#0e7490", title_size=9.2)
    draw_box(ax, 0.28, 0.275, 0.20, 0.072, "Rule Engine", "rule_engine.py", fc="#dcfce7", ec="#15803d", title_size=9.2)
    draw_box(ax, 0.50, 0.275, 0.21, 0.072, "TensorFlow MLP", "intent_nn.py", fc="#ffedd5", ec="#c2410c", title_size=9.2)
    draw_box(ax, 0.73, 0.275, 0.21, 0.072, "Fuzzy Uncertainty", "uncertainty.py", fc="#fee2e2", ec="#b91c1c", title_size=9.2)

    # Tier 4: Data Layer
    ax.add_patch(FancyBboxPatch((0.04, 0.04), 0.92, 0.16, boxstyle="round,pad=0.01", fc="#f8fafc", ec="#94a3b8", ls="--", lw=1.2))
    ax.text(0.06, 0.18, "4. Knowledge Base & Persistence Layer (data/)", fontsize=9, fontweight="bold", color="#1e40af")
    draw_box(ax, 0.07, 0.06, 0.27, 0.09, "JSON Knowledge Stores", "intents.json, campus_graph.json, rules.json", fc="#fef3c7", ec="#b45309", title_size=9.2)
    draw_box(ax, 0.37, 0.06, 0.26, 0.09, "SQLite DB (college.db)", "Notices, Logs, Unanswered, Admin", fc="#e2e8f0", ec="#334155", title_size=9.2)
    draw_box(ax, 0.66, 0.06, 0.27, 0.09, "Saved Model Artifacts", "intent_mlp.keras, tfidf_vectorizer.pkl", fc="#fae8ff", ec="#86198f", title_size=9.2)

    # Arrows
    draw_arrow(ax, 0.20, 0.78, 0.25, 0.645)
    draw_arrow(ax, 0.50, 0.78, 0.45, 0.645)
    draw_arrow(ax, 0.80, 0.78, 0.78, 0.645)
    draw_arrow(ax, 0.65, 0.60, 0.60, 0.60)
    draw_arrow(ax, 0.36, 0.56, 0.45, 0.44)
    draw_arrow(ax, 0.36, 0.365, 0.16, 0.347)
    draw_arrow(ax, 0.45, 0.365, 0.38, 0.347)
    draw_arrow(ax, 0.55, 0.365, 0.60, 0.347)
    draw_arrow(ax, 0.65, 0.365, 0.83, 0.347)
    draw_arrow(ax, 0.16, 0.275, 0.18, 0.15)
    draw_arrow(ax, 0.38, 0.275, 0.25, 0.15)
    draw_arrow(ax, 0.50, 0.275, 0.50, 0.15)
    draw_arrow(ax, 0.62, 0.275, 0.78, 0.15)

    plt.tight_layout()
    plt.savefig(OUT_DIR / "architecture_diagram.png", dpi=200)
    plt.close()


def make_dfd_diagram() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.95, "Data Flow Diagram (Level 1) — CampusAssist AI", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    # External Entities
    draw_box(ax, 0.04, 0.62, 0.17, 0.12, "Student\n(External Entity)", fc="#fef9c3", ec="#a16207")
    draw_box(ax, 0.04, 0.18, 0.17, 0.12, "Professor / Admin\n(External Entity)", fc="#dcfce7", ec="#15803d")

    # Processes
    draw_box(ax, 0.29, 0.62, 0.20, 0.12, "1.0 Query Intake\n& Preprocessing", "Normalize + Route Check", fc="#dbeafe", ec="#1d4ed8")
    draw_box(ax, 0.58, 0.72, 0.24, 0.12, "2.0 Rule & A*\nSearch Reasoning", "Eligibility / Shortest Path", fc="#cffafe", ec="#0e7490")
    draw_box(ax, 0.58, 0.48, 0.24, 0.12, "3.0 TensorFlow MLP\n& Fuzzy Scoring", "36-Class + Confidence Tier", fc="#ede9fe", ec="#5b21b6")
    draw_box(ax, 0.29, 0.18, 0.22, 0.12, "4.0 Admin & Retrain\nPipeline", "Resolve Inbox + Update KB", fc="#ffedd5", ec="#c2410c")

    # Data Stores
    draw_box(ax, 0.60, 0.26, 0.29, 0.09, "D1: intents.json / rules.json\n/ campus_graph.json", fc="#fef3c7", ec="#b45309", title_size=8.6)
    draw_box(ax, 0.60, 0.08, 0.29, 0.09, "D2: SQLite (college.db)\n[notices, logs, unanswered]", fc="#e2e8f0", ec="#334155", title_size=8.6)

    # Flows
    draw_arrow(ax, 0.21, 0.70, 0.29, 0.70, "Student Query", ly_off=0.03)
    draw_arrow(ax, 0.29, 0.64, 0.21, 0.64, "Answer + Trace", ly_off=-0.03)

    draw_arrow(ax, 0.49, 0.71, 0.58, 0.76, "Facts / Nodes", ly_off=0.03)
    draw_arrow(ax, 0.49, 0.65, 0.58, 0.55, "Query Text", ly_off=-0.025)

    draw_arrow(ax, 0.74, 0.35, 0.74, 0.48, "Patterns", lx_off=0.05)
    draw_arrow(ax, 0.87, 0.35, 0.82, 0.76, "Rules / Graph", lx_off=0.055, ly_off=0.02)
    draw_arrow(ax, 0.65, 0.48, 0.65, 0.17, "Log / Unknown", lx_off=-0.065)

    draw_arrow(ax, 0.21, 0.26, 0.29, 0.26, "FAQ / Notice", ly_off=0.03)
    draw_arrow(ax, 0.29, 0.20, 0.21, 0.20, "Analytics", ly_off=-0.03)
    draw_arrow(ax, 0.51, 0.27, 0.60, 0.29, "Save KB", ly_off=0.025)
    draw_arrow(ax, 0.51, 0.20, 0.60, 0.13, "Resolve / Publish", ly_off=-0.028)

    plt.tight_layout()
    plt.savefig(OUT_DIR / "dfd_diagram.png", dpi=200)
    plt.close()


def make_use_case_diagram() -> None:
    fig, ax = plt.subplots(figsize=(9.5, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.95, "Use Case Diagram — CampusAssist AI", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    # System boundary
    ax.add_patch(FancyBboxPatch((0.24, 0.07), 0.52, 0.82, boxstyle="round,pad=0.01", fc="#f8fafc", ec="#1e3a8a", lw=2))
    ax.text(0.50, 0.86, "CampusAssist AI System", ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1e3a8a")

    # Actors (stick figures)
    def draw_actor(cx, cy, label):
        ax.add_patch(Circle((cx, cy + 0.07), 0.028, fc="#fff", ec="#0f172a", lw=1.8))
        ax.plot([cx, cx], [cy + 0.042, cy - 0.03], color="#0f172a", lw=1.8)
        ax.plot([cx - 0.035, cx + 0.035], [cy + 0.02, cy + 0.02], color="#0f172a", lw=1.8)
        ax.plot([cx, cx - 0.03], [cy - 0.03, cy - 0.08], color="#0f172a", lw=1.8)
        ax.plot([cx, cx + 0.03], [cy - 0.03, cy - 0.08], color="#0f172a", lw=1.8)
        ax.text(cx, cy - 0.12, label, ha="center", va="center", fontsize=10, fontweight="bold", color="#0f172a")

    draw_actor(0.11, 0.55, "Student")
    draw_actor(0.89, 0.42, "Professor /\nAdmin")

    # Student Use Cases
    student_ucs = [
        (0.50, 0.77, "Ask College Queries (Sem I–VIII)"),
        (0.50, 0.65, "Find Shortest Campus Route (A*)"),
        (0.50, 0.53, "Check Exam Eligibility Rules"),
        (0.50, 0.41, "Inspect Live AI Reasoning & Notices"),
    ]
    admin_ucs = [
        (0.50, 0.29, "Manage FAQs & Publish Notices"),
        (0.50, 0.17, "Resolve Unanswered Queries & Retrain MLP"),
    ]

    for x, y, txt in student_ucs:
        draw_box(ax, x - 0.21, y - 0.04, 0.42, 0.08, txt, fc="#dbeafe", ec="#1d4ed8", title_size=9.2)
        ax.plot([0.145, x - 0.21], [0.56, y], color="#334155", lw=1.2)

    for x, y, txt in admin_ucs:
        draw_box(ax, x - 0.21, y - 0.04, 0.42, 0.08, txt, fc="#dcfce7", ec="#15803d", title_size=9.2)
        ax.plot([0.855, x + 0.21], [0.43, y], color="#334155", lw=1.2)

    # Admin can also view notices/chat
    ax.plot([0.855, 0.71], [0.45, 0.41], color="#64748b", lw=1.0, ls="--")

    plt.tight_layout()
    plt.savefig(OUT_DIR / "use_case_diagram.png", dpi=200)
    plt.close()


def make_flowchart() -> None:
    fig, ax = plt.subplots(figsize=(9.5, 7.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.96, "Query Processing Flowchart — CampusAssist AI", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    draw_box(ax, 0.38, 0.86, 0.24, 0.06, "Start / Student Query", fc="#dcfce7", ec="#15803d", title_size=9.5)
    draw_box(ax, 0.33, 0.74, 0.34, 0.07, "Extract Facts & Campus Nodes", fc="#eff6ff", ec="#1d4ed8", title_size=9.2)

    draw_box(ax, 0.05, 0.56, 0.26, 0.09, "Numeric Attendance?\n-> Policy Rule Engine", fc="#fef9c3", ec="#a16207", title_size=8.8)
    draw_box(ax, 0.37, 0.56, 0.26, 0.09, "Campus Location?\n-> A* Shortest Path", fc="#cffafe", ec="#0e7490", title_size=8.8)
    draw_box(ax, 0.69, 0.56, 0.26, 0.09, "General Text Query?\n-> TF-IDF + TensorFlow MLP", fc="#ede9fe", ec="#5b21b6", title_size=8.8)

    draw_box(ax, 0.63, 0.39, 0.32, 0.08, "Fuse NN Prob + Fuzzy Score\n(0.65 * P_nn + 0.35 * Fuzzy)", fc="#ffedd5", ec="#c2410c", title_size=8.8)

    draw_box(ax, 0.06, 0.21, 0.26, 0.08, "Score >= 0.58\nReturn Confident Answer", fc="#dcfce7", ec="#15803d", title_size=8.8)
    draw_box(ax, 0.37, 0.21, 0.26, 0.08, "0.34 <= Score < 0.58\nShow 'Did you mean?'", fc="#fef3c7", ec="#b45309", title_size=8.8)
    draw_box(ax, 0.68, 0.21, 0.27, 0.08, "Score < 0.34 (Unknown)\nSave to Professor Inbox", fc="#fee2e2", ec="#b91c1c", title_size=8.8)

    draw_box(ax, 0.33, 0.05, 0.34, 0.07, "Log to SQLite & Render Reply + Trace", fc="#e2e8f0", ec="#334155", title_size=9.2)

    draw_arrow(ax, 0.50, 0.86, 0.50, 0.81)
    draw_arrow(ax, 0.40, 0.74, 0.18, 0.65)
    draw_arrow(ax, 0.50, 0.74, 0.50, 0.65)
    draw_arrow(ax, 0.60, 0.74, 0.82, 0.65)

    draw_arrow(ax, 0.18, 0.56, 0.38, 0.12)
    draw_arrow(ax, 0.50, 0.56, 0.50, 0.12)
    draw_arrow(ax, 0.82, 0.56, 0.80, 0.47)

    draw_arrow(ax, 0.70, 0.39, 0.19, 0.29)
    draw_arrow(ax, 0.76, 0.39, 0.50, 0.29)
    draw_arrow(ax, 0.82, 0.39, 0.82, 0.29)

    draw_arrow(ax, 0.19, 0.21, 0.40, 0.12)
    draw_arrow(ax, 0.50, 0.21, 0.50, 0.12)
    draw_arrow(ax, 0.82, 0.21, 0.60, 0.12)

    plt.tight_layout()
    plt.savefig(OUT_DIR / "flowchart_diagram.png", dpi=200)
    plt.close()


def make_db_schema() -> None:
    fig, ax = plt.subplots(figsize=(10.0, 5.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.94, "Database Schema & JSON Knowledge Stores", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    tables = [
        (0.04, 0.52, 0.28, 0.34, "SQLite: notices",
         "PK  id (INTEGER)\n    title (TEXT)\n    content (TEXT)\n    category (TEXT)\n    created_at (TEXT)", "#fef9c3", "#a16207"),
        (0.36, 0.52, 0.28, 0.34, "SQLite: query_logs",
         "PK  id (INTEGER)\n    query (TEXT)\n    predicted_intent (TEXT)\n    confidence (REAL)\n    decision_tier (TEXT)\n    module_used (TEXT)\n    created_at (TEXT)", "#dbeafe", "#1d4ed8"),
        (0.68, 0.52, 0.28, 0.34, "SQLite: unanswered_queries",
         "PK  id (INTEGER)\n    query (TEXT)\n    suggested_intent (TEXT)\n    confidence (REAL)\n    status (TEXT)\n    resolved_intent (TEXT)\n    created_at (TEXT)", "#fee2e2", "#b91c1c"),
        (0.04, 0.10, 0.28, 0.30, "SQLite: admin_users",
         "PK  username (TEXT)\n    password_hash (TEXT)\n    display_name (TEXT)", "#dcfce7", "#15803d"),
        (0.36, 0.10, 0.60, 0.30, "JSON Knowledge Base Files (data/*.json)",
         "• intents.json: 36 intents, 310 training patterns, official responses\n"
         "• campus_graph.json: 11 building nodes (x,y), 14 bidirectional edges\n"
         "• rules.json: 5 prioritized exam eligibility rules + scholarship rules", "#ede9fe", "#5b21b6"),
    ]

    for x, y, w, h, header, body, fc, ec in tables:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01", fc="#ffffff", ec=ec, lw=1.6))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.065), w, 0.065, boxstyle="round,pad=0.01", fc=fc, ec=ec, lw=1.6))
        ax.text(x + w / 2, y + h - 0.032, header, ha="center", va="center", fontsize=9.2, fontweight="bold", color="#0f172a")
        ax.text(x + 0.015, y + h - 0.09, body, ha="left", va="top", fontsize=8.0, family="monospace", color="#1e293b")

    plt.tight_layout()
    plt.savefig(OUT_DIR / "db_schema_diagram.png", dpi=200)
    plt.close()


def make_mlp_diagram() -> None:
    fig, ax = plt.subplots(figsize=(10.0, 4.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.92, "TensorFlow MLP Intent Classifier Architecture", ha="center", va="center",
            fontsize=13, fontweight="bold", color="#0f172a")

    draw_box(ax, 0.03, 0.34, 0.16, 0.34, "Raw Query\nText", "Lowercase +\nTokenize", fc="#fef9c3", ec="#a16207", title_size=9.5)
    draw_box(ax, 0.23, 0.30, 0.20, 0.42, "FeatureUnion\nTF-IDF", "Word (1,2) +\nChar_wb (3,5)\nSublinear TF", fc="#dbeafe", ec="#1d4ed8", title_size=9.5)
    draw_box(ax, 0.47, 0.30, 0.16, 0.42, "Dense Layer\n128 Units", "Activation:\nReLU", fc="#ede9fe", ec="#5b21b6", title_size=9.5)
    draw_box(ax, 0.67, 0.34, 0.12, 0.34, "Dropout\n(0.20)", "Regularization", fc="#ffedd5", ec="#c2410c", title_size=9.5)
    draw_box(ax, 0.83, 0.30, 0.14, 0.42, "Output Layer\n36 Classes", "Softmax\nProbabilities", fc="#dcfce7", ec="#15803d", title_size=9.5)

    draw_arrow(ax, 0.19, 0.51, 0.23, 0.51)
    draw_arrow(ax, 0.43, 0.51, 0.47, 0.51)
    draw_arrow(ax, 0.63, 0.51, 0.67, 0.51)
    draw_arrow(ax, 0.79, 0.51, 0.83, 0.51)

    ax.text(0.50, 0.12, "Optimizer: Adam (lr = 0.01)  |  Loss: Sparse Categorical Crossentropy  |  Epochs: 90",
            ha="center", va="center", fontsize=9.2, color="#334155",
            bbox=dict(boxstyle="round,pad=0.35", fc="#f8fafc", ec="#cbd5e1"))

    plt.tight_layout()
    plt.savefig(OUT_DIR / "mlp_architecture.png", dpi=200)
    plt.close()


if __name__ == "__main__":
    make_architecture_diagram()
    make_dfd_diagram()
    make_use_case_diagram()
    make_flowchart()
    make_db_schema()
    make_mlp_diagram()
    print(f"Generated 6 diagrams in {OUT_DIR}")
