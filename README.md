# CampusAssist AI — Intelligent College Query & Campus Assistant

**CampusAssist AI** is a self-contained, full-stack web application designed to automate college helpdesk queries, campus navigation, and academic policy checks. It provides a responsive Student Portal for instant assistance and a dedicated Faculty/Admin Portal for content management, notice publishing, and continuous model retraining—operating **100% offline** with no external API dependencies.

---

## Table of Contents

1. [Project Report & Presentation](#project-report--presentation)
2. [Key Capabilities](#key-capabilities)
3. [System Design & Architecture](#system-design--architecture)
4. [Request Processing Workflow](#request-processing-workflow)
5. [Repository Structure](#repository-structure)
6. [Technology Stack](#technology-stack)
7. [Installation & Execution](#installation--execution)
8. [Testing & Model Evaluation](#testing--model-evaluation)

---

## Project Report & Presentation

| Document | Format | Link |
| :--- | :--- | :--- |
| **Complete B.Tech Project Report (34 Pages)** | PDF (Print-Ready) | [CampusAssist_AI_Project_Report.pdf](docs/CampusAssist_AI_Project_Report.pdf) |
| **Complete B.Tech Project Report (Editable)** | Microsoft Word (`.docx`) | [CampusAssist_AI_Project_Report.docx](docs/CampusAssist_AI_Project_Report.docx) |
| **Project Presentation (10 Slides)** | PDF Preview | [CampusAssist_AI_Presentation.pdf](docs/CampusAssist_AI_Presentation.pdf) |
| **Project Presentation (Editable)** | PowerPoint (`.pptx`) | [CampusAssist_AI_Presentation.pptx](docs/CampusAssist_AI_Presentation.pptx) |

---

## Key Capabilities

- **Interactive Landing & Student Chat Portal (`/`, `/chat`):** Allows students to ask academic, administrative, and campus questions in natural language, inspect live AI reasoning confidence, and access quick-action tools.
- **Shortest-Path Campus Navigator:** Computes optimal walking routes across campus buildings using the **A\* Search** algorithm with Euclidean distance heuristics and benchmarks node exploration against **Breadth-First Search (BFS)**.
- **Rule-Based Eligibility Advisor:** Evaluates semester examination eligibility using a deterministic **Forward-Chaining Rule Engine** across attendance percentage, medical documentation, and fee clearance status.
- **Neural Intent Classification & Typo Recovery:** Combines a **TensorFlow Multi-Layer Perceptron (MLP)** with word and character n-gram TF-IDF features and **Fuzzy Logic** string/token matching to handle spelling mistakes and informal phrasing.
- **Faculty Administration Portal (`/admin`):** Enables authorized faculty (`professor` / `brainware123` by default) to publish notices, manage FAQ intents, resolve low-confidence unanswered student queries, view usage analytics, and retrain the neural model in one click.

---

## System Design & Architecture

The application follows a **three-tier modular architecture** separating the offline frontend interface, the FastAPI orchestration/AI service layer, and the hybrid JSON + SQLite storage layer.

```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Static HTML / CSS / JS)"]
        LP["Landing Page (/)"]
        SP["Student Chat Portal (/chat)"]
        AP["Professor Admin Portal (/admin)"]
    end

    subgraph API["Application Layer (FastAPI - app.py)"]
        AUTH["Bearer Session Auth"]
        ROUTES["REST API Endpoints (/api/*)"]
    end

    subgraph AI["AI & Reasoning Engine (ai/)"]
        AG["Agent Orchestrator (agent.py)"]
        RE["Forward-Chaining Rule Engine (rule_engine.py)"]
        NAV["A* & BFS Campus Navigator (search_engine.py)"]
        NN["TensorFlow MLP Classifier (intent_nn.py)"]
        UNC["Fuzzy Logic & Confidence Router (uncertainty.py)"]
    end

    subgraph Data["Persistence Layer (data/)"]
        KB["Knowledge Base JSONs (intents, campus_graph, rules)"]
        DB[("SQLite Database (college.db)")]
        ART["Saved Model Artifacts (.keras & .pkl)"]
    end

    LP --> ROUTES
    SP --> ROUTES
    AP --> AUTH --> ROUTES

    ROUTES --> AG
    AG --> RE
    AG --> NAV
    AG --> NN
    NN --> UNC

    RE --> KB
    NAV --> KB
    NN --> ART
    AG --> DB
    ROUTES --> DB
```

### Core AI Component Breakdown

| Component | File | Design Purpose |
| :--- | :--- | :--- |
| **Agent Orchestrator** | `ai/agent.py` | Coordinates input perception, deterministic tool routing (rules/navigation/notices), neural classification, and query logging. |
| **Campus Navigator** | `ai/search_engine.py` | Models campus buildings as a weighted undirected graph (`f(n) = g(n) + h(n)`) for A\* optimal pathfinding. |
| **Policy Rule Engine** | `ai/rule_engine.py` | Evaluates prioritized `IF-THEN` conditions over student facts and outputs a step-by-step execution trace. |
| **Intent Classifier** | `ai/intent_nn.py` | Sequential MLP (`Input -> Dense(64, ReLU) -> Dropout(0.3) -> Dense(32, ReLU) -> Softmax`) trained on word + character TF-IDF vectors. |
| **Uncertainty Handler** | `ai/uncertainty.py` | Fuses neural network probability (`0.65`) with fuzzy membership (`0.35`) into three tiers: `confident`, `ambiguous`, and `unknown`. |

---

## Request Processing Workflow

1. **Input Reception:** A student submits a query through `/chat` (`POST /api/chat`).
2. **Deterministic Routing Check:**
   - If numeric attendance or eligibility parameters are detected, the **Policy Rule Engine** evaluates exam eligibility directly.
   - If campus locations and navigation keywords are detected, the **Campus Navigator** computes the shortest A\* path.
   - If notice/circular keywords are detected, the latest records are fetched from **SQLite**.
3. **Neural + Fuzzy Classification:** All general queries are vectorized and scored by the **TensorFlow MLP** and compared against known patterns via **Fuzzy Matching**.
4. **Confidence Thresholding & Learning Loop:**
   - **Confident (`>= 0.58`):** Returns the verified answer and updates the live Reasoning Inspector.
   - **Ambiguous (`0.34 – 0.57`):** Prompts the user with top matching topic suggestions.
   - **Unknown (`< 0.34`):** Logs the query into the `unanswered_queries` table so faculty can assign an answer in `/admin` and retrain the model.

---

## Repository Structure

```text
ai-chatbot-for-college-queries/
├── app.py                     # FastAPI application entry point and REST endpoints
├── requirements.txt           # Top-level Python package dependencies
├── README.md                  # System documentation and setup guide
├── ai/                        # Modular AI and reasoning engines
│   ├── __init__.py
│   ├── agent.py               # Central agent pipeline and routing logic
│   ├── intent_nn.py           # TensorFlow MLP training, persistence, and inference
│   ├── search_engine.py       # A* and BFS shortest-path campus navigation
│   ├── rule_engine.py         # Forward-chaining eligibility rule evaluator
│   └── uncertainty.py         # Fuzzy matching and 3-tier confidence decision logic
├── data/                      # Structured knowledge base and SQLite persistence
│   ├── intents.json           # FAQ intents, training patterns, and responses
│   ├── campus_graph.json      # Campus building coordinates, edges, and aliases
│   ├── rules.json             # Prioritized examination and scholarship policy rules
│   └── db.py                  # SQLite initialization, auth, notices, and analytics
├── static/                    # Offline-ready frontend interface
│   ├── welcome.html           # Landing page with interactive feature cards
│   ├── index.html             # Student chat portal, modals, and inspector panel
│   ├── admin.html             # Faculty administration dashboard
│   ├── app.js                 # Student portal client logic
│   ├── admin.js               # Admin portal client logic
│   └── styles.css             # Sketchbook UI styling and CSS/SVG animations
├── evaluation/                # Offline evaluation and visualization scripts
│   ├── evaluate_model.py      # 5-fold cross-validation and plot generator
│   └── outputs/               # Accuracy/loss curves, confusion matrix, and report
├── docs/                      # Formatted project report, presentation slides & diagrams
│   ├── CampusAssist_AI_Project_Report.pdf
│   ├── CampusAssist_AI_Project_Report.docx
│   ├── CampusAssist_AI_Presentation.pdf
│   ├── CampusAssist_AI_Presentation.pptx
│   └── assets/                # Architecture diagrams, screenshots & slide graphics
└── tests/
    └── test_ai.py             # Automated unit and API integration tests
```

---

## Technology Stack

- **Backend Framework:** FastAPI, Uvicorn, Pydantic
- **Machine Learning & Math:** TensorFlow / Keras, Scikit-learn (TF-IDF, Stratified K-Fold), NumPy
- **Database:** SQLite3 (Python standard library)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Inline SVG Animations (zero external CDN dependencies)
- **Testing & Visualization:** Pytest, HTTPX, Matplotlib

---

## Installation & Execution

> **Prerequisites:** Python **3.11** or **3.12** (recommended for TensorFlow compatibility on Windows).

### 1. Clone the Repository
```bash
git clone https://github.com/Mjlonir29/ai-chatbot-for-college-queries.git
cd ai-chatbot-for-college-queries
```

### 2. Create a Virtual Environment & Install Dependencies
**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Run the Application Server
```bash
uvicorn app:app --reload
```

### 4. Access the Portals
- **Landing Page:** `http://127.0.0.1:8000`
- **Student Chat Portal:** `http://127.0.0.1:8000/chat`
- **Professor Admin Portal:** `http://127.0.0.1:8000/admin` (Local default credentials: `professor` / `brainware123`, configurable via `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `ADMIN_SALT` environment variables)

---

## Cloud Deployment (Render.com)

This repository includes a production-ready [render.yaml](render.yaml) Blueprint and lightweight [requirements-render.txt](requirements-render.txt) (`tensorflow-cpu`, single-worker tuning, `/health` check, disabled Swagger docs in cloud mode, HTTP security headers, and brute-force login protection).

1. Sign in to [Render.com](https://render.com) with your GitHub account.
2. Click **New + → Blueprint** and select `Mjlonir29/ai-chatbot-for-college-queries`.
3. Render automatically creates the `campusassist-ai` web service and auto-generates secure `ADMIN_PASSWORD` and `ADMIN_SALT` values.
4. Retrieve your generated `ADMIN_PASSWORD` in **Render Dashboard → Environment** to sign in at `/admin`.

---

## Testing & Model Evaluation

Execute the automated integration test suite:
```bash
pytest -v
```

Run 5-fold stratified cross-validation and regenerate evaluation artifacts:
```bash
python evaluation/evaluate_model.py
```

### Evaluation Artifacts
![Training Accuracy and Loss Curves](evaluation/outputs/training_curves.png)
![5-Fold Cross-Validation Confusion Matrix](evaluation/outputs/confusion_matrix.png)
