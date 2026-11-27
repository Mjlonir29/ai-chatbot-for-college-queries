# AI Chatbot for College Queries (CampusAssist AI)

A smart, friendly, and easy-to-use college helpdesk web app.  
Students can ask college questions in plain English, find the shortest walking path inside campus, and check their exam eligibility. Professors can log in to post notices, update answers, and teach the chatbot new questions — **no coding needed**.

Everything runs **100% offline** on your own computer with zero paid API keys.

---

## What This Project Can Do

- **Welcome Page (`/`):** Clean, hand-drawn notebook style home page with quick shortcuts to every feature.
- **Student Chat (`/chat`):** Ask questions about syllabus, admissions, fees, scholarships, library, hostel, placements, or notices.
- **Campus Map Finder:** Finds the shortest walking path between any two college buildings (for example, Main Gate to AI Lab).
- **Exam Eligibility Checker:** Checks your attendance %, medical certificate, and fee status to tell you if you can sit for semester exams.
- **Smart Typo Handling:** Still understands your question even if you make spelling mistakes (like *"sylabus"* instead of *"syllabus"*).
- **AI Reasoning Panel:** Optional side panel that shows *how* the AI picked each answer and how confident it is.
- **Professor Admin Portal (`/admin`):**
  - Default login: **`professor`** / **`brainware123`**
  - Post or delete college notices.
  - See questions the chatbot could not answer, type the right answer, and retrain the AI in one click.
  - Edit or add new FAQs and view simple usage stats.

---

## Project Folder Structure

```text
ai-chatbot-for-college-queries/
│
├── app.py                     # Main FastAPI web server (connects frontend & AI)
├── requirements.txt           # Python libraries needed to run the project
├── README.md                  # Project guide
│
├── ai/                        # The "brain" of the chatbot
│   ├── agent.py               # Main controller that decides how to answer each question
│   ├── intent_nn.py           # Neural Network (TensorFlow) that understands student questions
│   ├── search_engine.py       # Campus Map Finder using A* and BFS shortest-path search
│   ├── rule_engine.py         # Simple IF-THEN rules for exam eligibility checks
│   └── uncertainty.py         # Fuzzy matching for typos & handling unsure questions
│
├── data/                      # College data stored in simple JSON files
│   ├── intents.json           # Questions and answers the chatbot knows
│   ├── campus_graph.json      # Campus buildings, locations, and walking distances
│   ├── rules.json             # College attendance & scholarship rules
│   └── db.py                  # SQLite database helper for notices, logs & unanswered questions
│
├── static/                    # Web pages (HTML, CSS, JavaScript — works offline)
│   ├── welcome.html           # Landing / Welcome page
│   ├── index.html             # Student Chat page
│   ├── admin.html             # Professor Admin Dashboard
│   ├── app.js                 # Student Chat logic
│   ├── admin.js               # Professor Dashboard logic
│   └── styles.css             # Hand-drawn notebook theme & animations
│
├── evaluation/                # Model testing & accuracy charts
│   ├── evaluate_model.py      # Script that trains, tests, and draws accuracy graphs
│   └── outputs/               # Saved accuracy curves, confusion matrix & report
│
└── tests/
    └── test_ai.py             # Automated tests to make sure everything works
```

---

## How the AI Works (In Simple Words)

1. **Understands Questions (TensorFlow Neural Network):** Converts your sentence into number patterns and predicts what topic you are asking about (fees, syllabus, hostel, etc.).
2. **Fixes Spelling Mistakes (Fuzzy Matching):** Compares your words with saved patterns so small typos still work.
3. **Handles Unsure Questions:** If the AI is slightly unsure, it asks *"Did you mean...?"*. If it has no idea, it saves the question so a professor can teach it later.
4. **Finds Campus Routes (A\* Search):** Looks at the campus map graph and picks the shortest path step by step.
5. **Checks Exam Rules (IF-THEN Rules):** Checks your attendance %, medical leave, and fee payment in clear steps and explains the result.

---

## How to Run This Project on Your Computer

> **Requirement:** Python **3.11** or **3.12** (recommended for TensorFlow on Windows).

### 1. Download the project
```bash
git clone https://github.com/Mjlonir29/ai-chatbot-for-college-queries.git
cd ai-chatbot-for-college-queries
```

### 2. Create a virtual environment & install packages
**On Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**On Mac / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Start the web app
```bash
uvicorn app:app --reload
```

### 4. Open in your browser
- **Welcome Page:** `http://127.0.0.1:8000`
- **Student Chat:** `http://127.0.0.1:8000/chat`
- **Professor Portal:** `http://127.0.0.1:8000/admin` (Username: `professor`, Password: `brainware123`)

---

## Run Tests & Generate Accuracy Graphs

Run the automated tests:
```bash
pytest -v
```

Generate fresh training accuracy graphs and the confusion matrix:
```bash
python evaluation/evaluate_model.py
```

### Model Training & Evaluation Charts
![Training Curves](evaluation/outputs/training_curves.png)
![Confusion Matrix](evaluation/outputs/confusion_matrix.png)
