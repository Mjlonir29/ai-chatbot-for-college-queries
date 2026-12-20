"""Generate an eye-catching 10-slide PPTX matching the CampusAssist AI Sketchbook UI."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "docs" / "assets"
EVAL_DIR = BASE_DIR / "evaluation" / "outputs"
OUT_PPTX = BASE_DIR / "docs" / "CampusAssist_AI_Presentation.pptx"

# Website Sketchbook Color Palette
INK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x47, 0x55, 0x69)
BLUE_PEN = RGBColor(0x25, 0x63, 0xEB)
TEAL_PEN = RGBColor(0x0F, 0x76, 0x6E)
GREEN_INK = RGBColor(0x15, 0x80, 0x3D)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CREAM = RGBColor(0xFF, 0xFD, 0xF8)

HI_YELLOW = RGBColor(0xFE, 0xF0, 0x8A)
HI_MINT = RGBColor(0xBB, 0xF7, 0xD0)
HI_SKY = RGBColor(0xBA, 0xE6, 0xFD)
HI_LAVENDER = RGBColor(0xE9, 0xD5, 0xFF)
HI_PEACH = RGBColor(0xFE, 0xD7, 0xAA)
HI_ROSE = RGBColor(0xFE, 0xCD, 0xD3)
NOTE_CREAM = RGBColor(0xFF, 0xFB, 0xEB)
NOTE_BLUE = RGBColor(0xEF, 0xF6, 0xFF)
NOTE_GREEN = RGBColor(0xF0, 0xFD, 0xF4)
NOTE_PURPLE = RGBColor(0xFA, 0xF5, 0xFF)
TAPE_GOLD = RGBColor(0xFC, 0xD3, 0x4D)

FONT_HAND = "Segoe Print"
FONT_BODY = "Segoe UI"


def set_bg(slide) -> None:
    slide.shapes.add_picture(str(ASSETS_DIR / "slide_bg_notebook.png"), Inches(0), Inches(0), Inches(13.333), Inches(7.5))


def add_sketch_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor = CREAM,
    border_pt: float = 2.0,
    shadow_offset: float = 0.06,
    tape: bool = False,
    rounded: bool = True,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    # Hard offset ink shadow
    sh = slide.shapes.add_shape(shape_type, Inches(x + shadow_offset), Inches(y + shadow_offset), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = INK
    sh.line.fill.background()
    if rounded:
        sh.adjustments[0] = 0.04

    # Main card
    card = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = INK
    card.line.width = Pt(border_pt)
    if rounded:
        card.adjustments[0] = 0.04

    if tape:
        tp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x + w / 2 - 0.52), Inches(y - 0.11), Inches(1.04), Inches(0.22))
        tp.fill.solid()
        tp.fill.fore_color.rgb = TAPE_GOLD
        tp.line.color.rgb = INK
        tp.line.width = Pt(1.0)
        tp.rotation = -2.0

    return card


def add_pill(slide, x: float, y: float, w: float, h: float, text: str, fill_color: RGBColor = HI_YELLOW, text_color: RGBColor = INK, size_pt: int = 11, bold: bool = True, font_name: str = FONT_BODY):
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    pill.adjustments[0] = 0.5
    pill.fill.solid()
    pill.fill.fore_color.rgb = fill_color
    pill.line.color.rgb = INK
    pill.line.width = Pt(1.5)
    tf = pill.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = font_name
    r.font.size = Pt(size_pt)
    r.font.bold = bold
    r.font.color.rgb = text_color
    return pill


def add_text_box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size_pt: int = 13,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = INK,
    font_name: str = FONT_BODY,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font_name
    r.font.size = Pt(size_pt)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return tb


def add_bullets(slide, x: float, y: float, w: float, h: float, items: list[tuple[str, str]], size_pt: int = 13, space_after: int = 7) -> None:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.04)

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after)
        p.line_spacing = 1.2

        r_dot = p.add_run()
        r_dot.text = "▸ "
        r_dot.font.name = FONT_BODY
        r_dot.font.size = Pt(size_pt)
        r_dot.font.bold = True
        r_dot.font.color.rgb = BLUE_PEN

        if lead:
            rl = p.add_run()
            rl.text = lead
            rl.font.name = FONT_BODY
            rl.font.size = Pt(size_pt)
            rl.font.bold = True
            rl.font.color.rgb = INK

        rb = p.add_run()
        rb.text = body
        rb.font.name = FONT_BODY
        rb.font.size = Pt(size_pt)
        rb.font.color.rgb = MUTED


def add_slide_header(slide, title: str, subtitle: str, slide_num: int, highlight_color: RGBColor = HI_YELLOW) -> None:
    # Subtle marker highlight strip behind title
    hi = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.85), Inches(0.62), Inches(4.8), Inches(0.24))
    hi.fill.solid()
    hi.fill.fore_color.rgb = highlight_color
    hi.line.fill.background()

    add_text_box(slide, 0.85, 0.30, 9.5, 0.56, title, size_pt=24, bold=True, font_name=FONT_HAND, color=INK)
    add_text_box(slide, 0.85, 0.86, 9.8, 0.34, subtitle, size_pt=12.5, color=MUTED)
    add_pill(slide, 11.45, 0.38, 1.30, 0.36, f"Slide {slide_num} / 10", fill_color=HI_SKY, size_pt=11)


def add_framed_image(slide, img_path: Path, x: float, y: float, w: float, h: float, caption: str = "", fill: RGBColor = WHITE):
    add_sketch_card(slide, x, y, w, h, fill_color=fill, shadow_offset=0.06)
    pad = 0.12
    cap_h = 0.36 if caption else 0.0
    avail_w = w - 2 * pad
    avail_h = h - 2 * pad - cap_h

    with Image.open(img_path) as im:
        iw, ih = im.size
    scale = min(avail_w / iw, avail_h / ih)
    draw_w = iw * scale
    draw_h = ih * scale
    img_x = x + pad + (avail_w - draw_w) / 2
    img_y = y + pad + (avail_h - draw_h) / 2

    slide.shapes.add_picture(str(img_path), Inches(img_x), Inches(img_y), width=Inches(draw_w), height=Inches(draw_h))
    if caption:
        add_text_box(slide, x + 0.1, y + h - 0.38, w - 0.2, 0.30, caption, size_pt=11, bold=True, italic=True, align=PP_ALIGN.CENTER, color=INK)


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ==========================================================
    # SLIDE 1: TITLE SLIDE (SKETCHBOOK COVER)
    # ==========================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1)

    add_pill(s1, 0.90, 0.45, 4.95, 0.40, "BRAINWARE UNIVERSITY  •  B.TECH CSE (SEM V)", fill_color=HI_YELLOW, size_pt=11.5)

    # Marker highlight under headline
    hi1 = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.92), Inches(1.75), Inches(4.5), Inches(0.32))
    hi1.fill.solid()
    hi1.fill.fore_color.rgb = HI_MINT
    hi1.line.fill.background()

    add_text_box(s1, 0.90, 1.00, 7.1, 1.25, "AI Chatbot for\nCollege Queries", size_pt=40, bold=True, font_name=FONT_HAND, color=INK)
    add_text_box(s1, 0.90, 2.50, 7.0, 0.72, "CampusAssist AI — An Offline, Multi-Semester Student Helpdesk,\nA* Campus Navigator & Faculty Admin System", size_pt=14.5, bold=True, color=BLUE_PEN)

    # Right Mascot Sketch Card
    add_sketch_card(s1, 8.20, 0.55, 4.55, 4.15, fill_color=NOTE_CREAM, tape=True)
    s1.shapes.add_picture(str(ASSETS_DIR / "slide_mascot.png"), Inches(8.36), Inches(0.75), width=Inches(4.22))

    # Bottom Group Members Card
    add_sketch_card(s1, 0.90, 3.45, 7.05, 3.55, fill_color=CREAM, tape=True)
    add_text_box(s1, 1.12, 3.58, 6.6, 0.36, "Project Group Members", size_pt=15, bold=True, font_name=FONT_HAND, color=BLUE_PEN)

    members = [
        ("1. Sumit Malviya", "BWU/BTS/24/409  |  Roll: 24103070373  |  Reg: 24103004276"),
        ("2. Karn Navneet", "BWU/BTS/24/398  |  Roll: 24103070363  |  Reg: 24103004266"),
        ("3. Kaushik Sharma", "BWU/BTS/24/412  |  Roll: 24103070376  |  Reg: 24103004279"),
        ("4. Rayan Das", "BWU/BTS/24/379  |  Roll: 24103070347  |  Reg: 24103004249"),
    ]
    add_bullets(s1, 1.08, 4.00, 6.75, 2.85, [(m[0] + " — ", m[1]) for m in members], size_pt=12.5, space_after=8)

    # Bottom-Right Guidance Card
    add_sketch_card(s1, 8.20, 4.95, 4.55, 2.05, fill_color=NOTE_BLUE)
    add_text_box(s1, 8.40, 5.08, 4.15, 0.34, "Project Supervision", size_pt=14.5, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
    add_text_box(
        s1, 8.40, 5.45, 4.15, 1.45,
        "Guide: ARNAB DAS\nHOD (CSE): Dr. Avijit Kumar Chaudhuri\nCourse: BTS57201A (Artificial Intelligence)\nAcademic Year: 2026 – 2027",
        size_pt=12, bold=True, color=INK,
    )

    # ==========================================================
    # SLIDE 2: PROBLEM STATEMENT & OUR SOLUTION
    # ==========================================================
    s2 = prs.slides.add_slide(blank)
    set_bg(s2)
    add_slide_header(s2, "Problem Statement & Solution", "Why colleges need a dedicated offline AI assistant instead of static PDFs or cloud LLMs", 2, HI_ROSE)

    add_sketch_card(s2, 0.90, 1.42, 5.70, 3.85, fill_color=RGBColor(0xFF, 0xF1, 0xF2), tape=True)
    add_text_box(s2, 1.15, 1.60, 5.2, 0.42, "Challenges in Existing Systems", size_pt=17, bold=True, font_name=FONT_HAND, color=RGBColor(0xB9, 0x1C, 0x1C))
    add_bullets(s2, 1.12, 2.12, 5.25, 3.00, [
        ("Fragmented Information: ", "Students search scattered PDFs and visit separate counters for rules, notices, and campus directions."),
        ("No Policy Reasoning: ", "Static FAQs cannot evaluate attendance %, medical certificates, and fee status together."),
        ("Cloud LLM Drawbacks: ", "External AI APIs need paid keys, internet access, and often hallucinate college rules."),
        ("Zero Feedback Loop: ", "Traditional bots silently fail on new queries without helping faculty update answers."),
    ], size_pt=13, space_after=10)

    add_sketch_card(s2, 6.95, 1.42, 5.70, 3.85, fill_color=NOTE_GREEN, tape=True)
    add_text_box(s2, 7.20, 1.60, 5.2, 0.42, "Proposed: CampusAssist AI", size_pt=17, bold=True, font_name=FONT_HAND, color=GREEN_INK)
    add_bullets(s2, 7.17, 2.12, 5.25, 3.00, [
        ("100% Offline Execution: ", "Runs locally on Python + FastAPI + TensorFlow with zero API cost or CDN dependency."),
        ("Hybrid Intelligence: ", "Blends Neural Intent Classification with A* Campus Search and Forward-Chaining Rules."),
        ("Typo & Ambiguity Safe: ", "Fuzzy matching recovers spelling errors; low-confidence queries trigger faculty review."),
        ("No-Code Admin Portal: ", "Professors post notices, edit FAQs, and retrain the AI model in one click."),
    ], size_pt=13, space_after=10)

    stats = [
        ("36", "College Topics", NOTE_BLUE),
        ("310", "Query Patterns", NOTE_CREAM),
        ("11", "Campus Map Nodes", NOTE_GREEN),
        ("100%", "Offline & Free", NOTE_PURPLE),
    ]
    for i, (num, lbl, col) in enumerate(stats):
        sx = 0.90 + i * 3.02
        add_sketch_card(s2, sx, 5.55, 2.75, 1.40, fill_color=col)
        add_text_box(s2, sx + 0.1, 5.70, 2.55, 0.65, num, size_pt=30, bold=True, font_name=FONT_HAND, align=PP_ALIGN.CENTER, color=BLUE_PEN)
        add_text_box(s2, sx + 0.1, 6.42, 2.55, 0.38, lbl, size_pt=13, bold=True, align=PP_ALIGN.CENTER, color=INK)

    # ==========================================================
    # SLIDE 3: OBJECTIVES & ALL-SEMESTER COVERAGE
    # ==========================================================
    s3 = prs.slides.add_slide(blank)
    set_bg(s3)
    add_slide_header(s3, "Built for Every Semester (Sem I – VIII)", "Comprehensive academic, administrative, and campus support from 1st Year to Final Year", 3, HI_MINT)

    sem_cards = [
        (0.90, 1.45, NOTE_CREAM, "1st Year (Sem I – II)", [
            ("Foundation Courses: ", "Maths I & II, Physics, Chemistry, C Programming, Labs & Induction."),
            ("Onboarding Help: ", "University registration, ABC/APAAR ID, Campus Wi-Fi & ERP password."),
            ("Campus Basics: ", "Library card rules, hostel/bus passes & A* building directions."),
        ]),
        (6.95, 1.45, NOTE_BLUE, "2nd Year (Sem III – IV)", [
            ("Core Engineering: ", "DSA, Computer Org, Discrete Math, DBMS, OS & Formal Automata."),
            ("Lateral Entry: ", "Diploma-to-B.Tech Sem III admission & credit transfer rules."),
            ("Exam Tracking: ", "CIE/End-Sem split, SGPA/CGPA calculation & backlog policies."),
        ]),
        (0.90, 4.35, NOTE_GREEN, "3rd Year (Sem V – VI)", [
            ("Advanced Core: ", "Artificial Intelligence, Computer Networks, ML, Cloud & Electives."),
            ("Eligibility Advisor: ", "Rule-based check for >=75% attendance, 65–74% medical condonation & fees."),
            ("Career Prep: ", "Summer Internship NOC letters & pre-placement coding drives."),
        ]),
        (6.95, 4.35, NOTE_PURPLE, "4th Year (Sem VII – VIII)", [
            ("Capstone & Training: ", "Major Project Phases I–II, Industrial Training & Grand Viva."),
            ("Placements & Abroad: ", "Campus recruitment eligibility, LORs, MOI & official transcripts."),
            ("Graduation Exit: ", "Provisional degree, Convocation & caution-money refund clearance."),
        ]),
    ]
    for cx, cy, col, heading, pts in sem_cards:
        add_sketch_card(s3, cx, cy, 5.70, 2.60, fill_color=col, tape=True)
        add_text_box(s3, cx + 0.22, cy + 0.16, 5.25, 0.40, heading, size_pt=16, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
        add_bullets(s3, cx + 0.20, cy + 0.62, 5.30, 1.85, pts, size_pt=12, space_after=6)

    # ==========================================================
    # SLIDE 4: SYSTEM ARCHITECTURE (4-TIER DESIGN)
    # ==========================================================
    s4 = prs.slides.add_slide(blank)
    set_bg(s4)
    add_slide_header(s4, "System Architecture", "Modular 4-tier architecture separating UI, REST API, Hybrid AI Engine, and Data Stores", 4, HI_SKY)

    add_framed_image(s4, ASSETS_DIR / "architecture_diagram.png", 0.85, 1.40, 7.65, 5.55, "Figure 1: Proposed 4-Tier System Architecture")

    tiers = [
        ("1. Presentation Layer", "Offline HTML5, CSS3, Vanilla JS & animated inline SVGs for /, /chat, and /admin.", NOTE_CREAM),
        ("2. FastAPI & Auth Layer", "High-speed REST endpoints (/api/chat, /api/tools/*) + Bearer session auth.", NOTE_BLUE),
        ("3. Hybrid AI Layer", "CampusAgent routes across A* Search, Rule Engine, TensorFlow MLP & Fuzzy Logic.", NOTE_PURPLE),
        ("4. Persistence Layer", "JSON stores (intents, graph, rules), SQLite (college.db) & .keras artifacts.", NOTE_GREEN),
    ]
    for idx, (t_title, t_desc, col) in enumerate(tiers):
        ty = 1.40 + idx * 1.42
        add_sketch_card(s4, 8.75, ty, 3.95, 1.24, fill_color=col)
        add_text_box(s4, 8.92, ty + 0.10, 3.60, 0.34, t_title, size_pt=14, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
        add_text_box(s4, 8.92, ty + 0.45, 3.60, 0.72, t_desc, size_pt=11.5, color=MUTED)

    # ==========================================================
    # SLIDE 5: HYBRID AI ALGORITHMS EXPLAINED
    # ==========================================================
    s5 = prs.slides.add_slide(blank)
    set_bg(s5)
    add_slide_header(s5, "How the Hybrid AI Works", "Combining symbolic precision with neural generalization and typo recovery", 5, HI_LAVENDER)

    algos = [
        (0.90, 1.45, NOTE_BLUE, "1. A* Campus Pathfinder", "Pathfinding", [
            ("Formula: ", "f(n) = g(n) + h(n) with Euclidean coordinate heuristic."),
            ("Campus Graph: ", "11 locations & 14 bidirectional walkways with floor landmarks."),
            ("Efficiency: ", "Explores 6 nodes vs BFS 11 nodes (Gate -> AI Lab, ~247 m)."),
        ]),
        (6.95, 1.45, NOTE_GREEN, "2. Forward-Chaining Rules", "Policy Logic", [
            ("Prioritized Rules: ", "Evaluates fee clearance, attendance % & medical proof in order."),
            ("Deterministic: ", "Never hallucinates — outputs exact rule ID (e.g., R3_MEDICAL_CONDONATION)."),
            ("Explainable Trace: ", "Shows every condition checked inside the Inspector panel."),
        ]),
        (0.90, 4.35, NOTE_PURPLE, "3. TensorFlow MLP Classifier", "Neural Net", [
            ("Dual Features: ", "Word (1,2) + Char_wb (3,5) TF-IDF FeatureUnion."),
            ("Network: ", "Dense(128, ReLU) -> Dropout(0.2) -> Softmax(36 classes)."),
            ("OOV Guard: ", "Returns 0.0 confidence when zero known words match."),
        ]),
        (6.95, 4.35, NOTE_CREAM, "4. Fuzzy Logic & Uncertainty", "Smart Match", [
            ("Typo Recovery: ", "SequenceMatcher + token overlap catches 'sylabus' or 'fess'."),
            ("Belief Fusion: ", "Score = 0.65 * P_nn + 0.35 * Fuzzy Membership."),
            ("3-Tier Routing: ", "Confident (>=0.58) | Ambiguous (0.34–0.57) | Unknown (<0.34 -> Inbox)."),
        ]),
    ]
    for ax, ay, col, title, badge, pts in algos:
        add_sketch_card(s5, ax, ay, 5.70, 2.60, fill_color=col, tape=True)
        add_text_box(s5, ax + 0.22, ay + 0.16, 3.80, 0.40, title, size_pt=16, bold=True, font_name=FONT_HAND, color=INK)
        add_pill(s5, ax + 4.18, ay + 0.18, 1.32, 0.34, badge, fill_color=WHITE, size_pt=10.5)
        add_bullets(s5, ax + 0.20, ay + 0.64, 5.30, 1.85, pts, size_pt=12, space_after=6)

    # ==========================================================
    # SLIDE 6: QUERY FLOW & NEURAL PIPELINE
    # ==========================================================
    s6 = prs.slides.add_slide(blank)
    set_bg(s6)
    add_slide_header(s6, "Query Processing & Neural Pipeline", "Deterministic fast-paths paired with TF-IDF + TensorFlow classification", 6, HI_PEACH)

    add_framed_image(s6, ASSETS_DIR / "flowchart_diagram.png", 0.85, 1.40, 5.80, 5.55, "Figure 2: End-to-End Query Processing Flowchart")
    add_framed_image(s6, ASSETS_DIR / "mlp_architecture.png", 6.90, 1.40, 5.80, 3.15, "Figure 3: TensorFlow MLP Intent Classifier")

    add_sketch_card(s6, 6.90, 4.75, 5.80, 2.20, fill_color=NOTE_CREAM)
    add_text_box(s6, 7.12, 4.86, 5.35, 0.36, "Training & Inference Highlights", size_pt=15, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
    add_bullets(s6, 7.10, 5.26, 5.40, 1.55, [
        ("Fast CPU Retraining: ", "90 epochs, Adam (lr = 0.01), batch size 16 — trains in ~3–5 seconds."),
        ("Artifact Persistence: ", "Saves intent_mlp.keras, tfidf_vectorizer.pkl & labels.json for instant boot."),
        ("Live Transparency: ", "Every reply returns engine name, confidence % & reasoning steps."),
    ], size_pt=11.3, space_after=3)

    # ==========================================================
    # SLIDE 7: LIVE UI SHOWCASE — STUDENT PORTAL
    # ==========================================================
    s7 = prs.slides.add_slide(blank)
    set_bg(s7)
    add_slide_header(s7, "Live UI Showcase: Student Experience", "Handwritten sketchbook interface with animations, interactive tools & live reasoning", 7, HI_YELLOW)

    add_framed_image(s7, ASSETS_DIR / "screen_landing.png", 0.85, 1.42, 5.75, 4.45, "Landing Portal (/) — Animated Mascot & Quick Cards")
    add_framed_image(s7, ASSETS_DIR / "screen_chat_sgpa.png", 6.85, 1.42, 5.85, 4.45, "Student Chat (/chat) — SGPA/CGPA Reply & Inspector")

    pills = [
        ("Offline HTML5 / CSS3 / JS", HI_MINT),
        ("Animated SVG Mascot & Typing Pencil", HI_YELLOW),
        ("Exam Eligibility & A* Route Modals", HI_SKY),
        ("Live AI Reasoning Inspector", HI_LAVENDER),
    ]
    for idx, (ptxt, pcol) in enumerate(pills):
        add_pill(s7, 0.85 + idx * 3.00, 6.20, 2.85, 0.52, ptxt, fill_color=pcol, size_pt=11)

    # ==========================================================
    # SLIDE 8: LIVE UI SHOWCASE — PROFESSOR PORTAL
    # ==========================================================
    s8 = prs.slides.add_slide(blank)
    set_bg(s8)
    add_slide_header(s8, "Professor Portal & Continuous Learning", "Zero-code faculty dashboard to manage notices, FAQs & teach unknown queries", 8, HI_MINT)

    add_framed_image(s8, ASSETS_DIR / "screen_admin.png", 0.85, 1.42, 7.65, 5.50, "Professor Admin Dashboard (/admin) — KPIs & Unanswered Inbox")

    workflow = [
        ("Step 1: Capture Unknowns", "Queries below 0.34 confidence are logged automatically into SQLite.", NOTE_CREAM),
        ("Step 2: Faculty Review", "Professor logs in (/admin), maps query to an FAQ or writes a new answer.", NOTE_BLUE),
        ("Step 3: 1-Click Retrain", "Clicking 'Retrain AI Model' rebuilds the TensorFlow MLP live in seconds.", NOTE_GREEN),
        ("Step 4: Publish Notices", "Circulars posted in Admin appear instantly on Student Chat & Notice Board.", NOTE_PURPLE),
    ]
    for idx, (wt, wd, wc) in enumerate(workflow):
        wy = 1.42 + idx * 1.40
        add_sketch_card(s8, 8.75, wy, 3.95, 1.24, fill_color=wc)
        add_text_box(s8, 8.92, wy + 0.10, 3.60, 0.34, wt, size_pt=13.5, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
        add_text_box(s8, 8.92, wy + 0.45, 3.60, 0.72, wd, size_pt=11.5, color=MUTED)

    # ==========================================================
    # SLIDE 9: RESULTS, TESTING & EVALUATION
    # ==========================================================
    s9 = prs.slides.add_slide(blank)
    set_bg(s9)
    add_slide_header(s9, "Results, Testing & Evaluation", "Verified end-to-end via automated Pytest suite and 5-fold stratified cross-validation", 9, HI_SKY)

    add_framed_image(s9, EVAL_DIR / "training_curves.png", 0.85, 1.40, 6.25, 2.55, "Training Accuracy & Cross-Entropy Loss (90 Epochs)")
    add_framed_image(s9, EVAL_DIR / "confusion_matrix.png", 0.85, 4.08, 6.25, 2.95, "5-Fold CV Confusion Matrix (36 Intents)")

    metrics = [
        ("5-Fold CV Accuracy", "60.00% across 310 patterns & 36 fine-grained intents (Macro F1: 0.60).", NOTE_BLUE),
        ("Top Intents (F1-Score)", "Refunds: 0.93 | Greeting: 0.92 | Admit Card: 0.86 | Placements: 0.86 | Scholarships: 0.82.", NOTE_GREEN),
        ("Pytest Suite", "4 / 4 automated integration tests passed (100%) covering APIs, auth & routing.", NOTE_CREAM),
        ("Live Hybrid Boost", "A* (6 vs 11 BFS nodes) & Rule Engine intercept route/eligibility queries deterministically.", NOTE_PURPLE),
    ]
    for idx, (mt, md, mc) in enumerate(metrics):
        my = 1.40 + idx * 1.42
        add_sketch_card(s9, 7.35, my, 5.35, 1.26, fill_color=mc)
        add_text_box(s9, 7.55, my + 0.10, 4.95, 0.34, mt, size_pt=14.5, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
        add_text_box(s9, 7.55, my + 0.46, 4.95, 0.72, md, size_pt=12, color=MUTED)

    # ==========================================================
    # SLIDE 10: CONCLUSION, FUTURE SCOPE & THANK YOU
    # ==========================================================
    s10 = prs.slides.add_slide(blank)
    set_bg(s10)
    add_slide_header(s10, "Conclusion & Future Scope", "Summary of achievements, current boundaries, and next-step enhancements", 10, HI_YELLOW)

    add_sketch_card(s10, 0.90, 1.45, 5.70, 3.60, fill_color=NOTE_BLUE, tape=True)
    add_text_box(s10, 1.15, 1.62, 5.2, 0.40, "Conclusion & Current Limitations", size_pt=16.5, bold=True, font_name=FONT_HAND, color=BLUE_PEN)
    add_bullets(s10, 1.12, 2.10, 5.25, 2.80, [
        ("Ready for Campus Use: ", "Covers Sem I–VIII, runs 100% offline, and empowers faculty via /admin."),
        ("Explainable AI: ", "Live Reasoning Inspector makes every ML, rule, and search step transparent."),
        ("Current Limits: ", "Single-turn query context, static campus JSON map, and small per-class sample size."),
    ], size_pt=12.8, space_after=9)

    add_sketch_card(s10, 6.95, 1.45, 5.70, 3.60, fill_color=NOTE_GREEN, tape=True)
    add_text_box(s10, 7.20, 1.62, 5.2, 0.40, "Future Enhancements", size_pt=16.5, bold=True, font_name=FONT_HAND, color=GREEN_INK)
    add_bullets(s10, 7.17, 2.10, 5.25, 2.80, [
        ("Live ERP Integration: ", "Fetch personalized attendance %, fee dues, and timetables directly."),
        ("Local ONNX Embeddings: ", "Upgrade TF-IDF to offline MiniLM embeddings for 90%+ CV accuracy."),
        ("Voice & Multilingual: ", "Add Bengali/Hindi translation and Web Speech API voice input."),
        ("Multi-Turn Memory: ", "Support follow-up questions within an active student session."),
    ], size_pt=12.8, space_after=8)

    # Thank You Banner
    add_sketch_card(s10, 0.90, 5.32, 11.75, 1.65, fill_color=NOTE_CREAM, tape=True)
    add_text_box(s10, 1.15, 5.45, 11.25, 0.55, "Thank You!  Questions & Live Demo", size_pt=26, bold=True, font_name=FONT_HAND, align=PP_ALIGN.CENTER, color=BLUE_PEN)
    add_text_box(
        s10, 1.15, 6.08, 11.25, 0.72,
        "Team: Sumit Malviya • Karn Navneet • Kaushik Sharma • Rayan Das  |  Guide: ARNAB DAS\nGitHub: https://github.com/Mjlonir29/ai-chatbot-for-college-queries",
        size_pt=12.5, bold=True, align=PP_ALIGN.CENTER, color=INK,
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT_PPTX)
    print(f"Presentation generated: {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck()
