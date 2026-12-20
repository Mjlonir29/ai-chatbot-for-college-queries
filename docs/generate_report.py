"""Generate the formatted B.Tech CSE Project Report (.docx) following the university guide."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "docs" / "assets"
EVAL_DIR = BASE_DIR / "evaluation" / "outputs"
OUT_DOCX = BASE_DIR / "docs" / "CampusAssist_AI_Project_Report.docx"

GROUP_MEMBERS = [
    ("1", "Sumit Malviya", "BWU/BTS/24/409", "24103070373", "24103004276"),
    ("2", "Karn Navneet", "BWU/BTS/24/398", "24103070363", "24103004266"),
    ("3", "Kaushik Sharma", "BWU/BTS/24/412", "24103070376", "24103004279"),
    ("4", "Rayan Das", "BWU/BTS/24/379", "24103070347", "24103004249"),
]


def set_run_font(run, size_pt: int = 12, bold: bool = False, italic: bool = False, color: RGBColor | None = None, font_name: str = "Times New Roman") -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)


def add_page_number_field(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_pre = paragraph.add_run("Page ")
    set_run_font(run_pre, size_pt=11)

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    r = paragraph.add_run()
    set_run_font(r, size_pt=11)
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_sep)
    r._r.append(fld_end)


def configure_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    # A4 paper size (210 mm x 297 mm)
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    # Margins: Left 1.5 in, Right/Top/Bottom 1.0 in
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.different_first_page_header_footer = True

    add_page_number_field(section.footer.paragraphs[0])

    # Default Normal style: Times New Roman, 12pt, 1.5 line spacing, Justified
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return doc


def add_chapter_heading(doc: Document, title: str, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=16, bold=True, color=RGBColor(0x1E, 0x3A, 0x8A))


def add_subheading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=14, bold=True, color=RGBColor(0x0F, 0x17, 0x2A))


def add_body(doc: Document, text: str, bold_prefix: str = "", space_after: int = 6) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        set_run_font(rb, size_pt=12, bold=True)
    r = p.add_run(text)
    set_run_font(r, size_pt=12)


def add_bullet(doc: Document, lead: str, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(4)
    if lead:
        rl = p.add_run(lead)
        set_run_font(rl, size_pt=12, bold=True)
    rt = p.add_run(text)
    set_run_font(rt, size_pt=12)


def add_figure(doc: Document, img_path: Path, caption: str, width_in: float = 5.4) -> None:
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.line_spacing = 1.15
    p_cap.paragraph_format.space_after = Pt(10)
    r = p_cap.add_run(caption)
    set_run_font(r, size_pt=11, bold=True, italic=True)


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], caption: str = "", col_widths: list[float] | None = None) -> None:
    if caption:
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(8)
        p_cap.paragraph_format.space_after = Pt(4)
        p_cap.paragraph_format.keep_with_next = True
        rc = p_cap.add_run(caption)
        set_run_font(rc, size_pt=11, bold=True)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    # Header row
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        cell = hdr_cells[idx]
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="1E3A8A"/>')
        cell._tc.get_or_add_tcPr().append(shading)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        set_run_font(r, size_pt=11, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        if col_widths:
            cell.width = Inches(col_widths[idx])

    # Data rows
    for r_idx, row in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cell = row_cells[c_idx]
            shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{bg}"/>')
            cell._tc.get_or_add_tcPr().append(shading)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(val)
            set_run_font(r, size_pt=11)
            if col_widths:
                cell.width = Inches(col_widths[c_idx])

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_code_block(doc: Document, title: str, code_text: str) -> None:
    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_t.paragraph_format.space_before = Pt(8)
    p_t.paragraph_format.space_after = Pt(3)
    p_t.paragraph_format.keep_with_next = True
    rt = p_t.add_run(title)
    set_run_font(rt, size_pt=12, bold=True)

    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    cell = tbl.cell(0, 0)
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F1F5F9"/>'))
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.space_after = Pt(2)
    rc = p.add_run(code_text.strip())
    set_run_font(rc, size_pt=9.5, font_name="Courier New")

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def build_preliminary_pages(doc: Document) -> None:
    # 1. Cover Page
    def centered_line(text: str, size: int, bold: bool = False, italic: bool = False, before: int = 0, after: int = 6, color: RGBColor | None = None):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.3
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        r = p.add_run(text)
        set_run_font(r, size_pt=size, bold=bold, italic=italic, color=color)

    centered_line("BRAINWARE UNIVERSITY", 18, bold=True, after=2, color=RGBColor(0x1E, 0x3A, 0x8A))
    centered_line("SCHOOL OF ENGINEERING", 14, bold=True, after=2)
    centered_line("DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING", 13, bold=True, after=14)

    centered_line("A PROJECT REPORT ON", 12, bold=True, before=8, after=8)
    centered_line("AI CHATBOT FOR COLLEGE QUERIES", 18, bold=True, after=4, color=RGBColor(0x1E, 0x3A, 0x8A))
    centered_line("(CampusAssist AI: Intelligent Multi-Semester Student Helpdesk & Navigation System)", 12, bold=True, italic=True, after=14)

    centered_line("Submitted in partial fulfillment of the requirements for the degree of", 12, italic=True, after=2)
    centered_line("BACHELOR OF TECHNOLOGY IN COMPUTER SCIENCE & ENGINEERING", 13, bold=True, after=4)
    centered_line("Course: Artificial Intelligence (BTS57201A) | Semester – V", 12, bold=True, after=14)

    centered_line("Submitted By:", 12, bold=True, after=6)
    add_styled_table(
        doc,
        ["Sl. No.", "Student Name", "Student Code", "University Roll No.", "Registration No."],
        [list(m) for m in GROUP_MEMBERS],
        col_widths=[0.55, 1.55, 1.35, 1.15, 1.15],
    )

    centered_line("Under the Guidance of:", 12, bold=True, before=12, after=2)
    centered_line("ARNAB DAS", 12, bold=True, after=2)
    centered_line("Department of Computer Science & Engineering", 12, after=16)
    centered_line("Academic Year: 2026 – 2027", 13, bold=True, after=0)

    # 2. Certificate
    add_chapter_heading(doc, "CERTIFICATE", page_break=True)
    add_body(
        doc,
        "This is to certify that the project report entitled \"AI Chatbot for College Queries (CampusAssist AI)\" "
        "is a bonafide record of the project work carried out by the following B.Tech Computer Science & Engineering "
        "students of Brainware University in partial fulfillment of the requirements for the Course BTS57201A "
        "(Artificial Intelligence), Semester V, during the academic year 2026–2027:",
    )
    add_styled_table(
        doc,
        ["Sl. No.", "Student Name", "Student Code", "University Roll No.", "Registration No."],
        [list(m) for m in GROUP_MEMBERS],
        col_widths=[0.55, 1.55, 1.35, 1.15, 1.15],
    )
    add_body(
        doc,
        "The work embodied in this report is original to the best of our knowledge and has been completed under "
        "institutional supervision without being submitted elsewhere for any degree or diploma.",
    )
    add_styled_table(
        doc,
        ["Project Guide / Supervisor", "Head of Department (CSE)"],
        [["Signature: _______________________\nName: ARNAB DAS\nDate: _______________",
          "Signature: _______________________\nName: Dr. Avijit Kumar Chaudhuri\nDate: _______________"]],
        col_widths=[2.85, 2.85],
    )

    # 3. Declaration
    add_chapter_heading(doc, "DECLARATION", page_break=True)
    add_body(
        doc,
        "We hereby declare that the project work presented in this report titled \"AI Chatbot for College Queries "
        "(CampusAssist AI)\", submitted to the Department of Computer Science & Engineering, Brainware University, "
        "is an authentic record of our own work carried out under the guidance of our faculty supervisor. All software "
        "modules, datasets, experiments, and evaluation artifacts described herein were developed and verified by our team, "
        "and external literature referred to has been duly cited in the References section.",
    )
    add_styled_table(
        doc,
        ["Sl. No.", "Student Name", "Roll No.", "Student Signature"],
        [[m[0], m[1], m[3], "_____________________"] for m in GROUP_MEMBERS],
        col_widths=[0.6, 1.8, 1.3, 2.0],
    )

    # 4. Acknowledgement
    add_chapter_heading(doc, "ACKNOWLEDGEMENT", page_break=True)
    add_body(
        doc,
        "We express our sincere gratitude to Brainware University and the School of Engineering for providing the "
        "academic environment, computing resources, and curriculum framework necessary to design and build this project.",
    )
    add_body(
        doc,
        "We extend our heartfelt thanks to the Head of the Department of Computer Science & Engineering and our "
        "faculty mentor for their continuous encouragement, constructive feedback, and insightful guidance across all stages "
        "of problem formulation, AI model design, system integration, and report preparation.",
    )
    add_body(
        doc,
        "Finally, we thank our classmates, peers, and family members for their constant support, helpful testing feedback "
        "across multiple semester scenarios, and encouragement throughout this work.",
    )

    # 5. Abstract
    add_chapter_heading(doc, "ABSTRACT", page_break=True)
    add_body(
        doc,
        "Students across university campuses routinely face delays when looking up information regarding semester-wise "
        "syllabi, examination eligibility criteria, fee schedules, scholarships, campus directions, Wi-Fi/ERP support, "
        "and departmental circulars. Conventional college websites rely on static, fragmented PDFs and manual helpdesks "
        "that cannot provide instant, personalized, or 24/7 answers. Conversely, generic cloud-based Large Language Model "
        "(LLM) chatbots require paid API keys, continuous internet access, and often hallucinate institution-specific policies.",
    )
    add_body(
        doc,
        "This project presents CampusAssist AI, a 100% offline, self-contained intelligent college query assistant designed "
        "for students across all eight semesters (Sem I–VIII). The system implements a modular hybrid AI pipeline: "
        "(1) an Agent Orchestrator backed by JSON and SQLite knowledge stores; (2) an A* Informed Search Campus Navigator "
        "with Euclidean heuristics benchmarked against Breadth-First Search (BFS); (3) a deterministic Forward-Chaining "
        "Rule Engine for examination attendance and fee-clearance eligibility; (4) a TensorFlow/Keras Multi-Layer Perceptron "
        "(MLP) classifier trained on combined word and character n-gram TF-IDF features across 36 college intent classes "
        "and 310 student query patterns; and (5) a Fuzzy Logic and three-tier confidence fusion module that recovers from "
        "typos, disambiguates uncertain inputs, and logs unknown questions to a Professor Administration Portal.",
    )
    add_body(
        doc,
        "Implemented with FastAPI, TensorFlow, Scikit-learn, SQLite, and an offline-ready HTML/CSS/JavaScript frontend, "
        "the application includes a live AI Reasoning Inspector and a one-click faculty model retraining workflow. Automated "
        "integration testing passes all test suites, and 5-fold stratified cross-validation achieves 60.00% generalization "
        "accuracy across 36 fine-grained intents (with 100% training convergence and deterministic 100% accuracy on rule-based "
        "and A* navigation routes).",
    )
    add_body(
        doc,
        "Artificial Intelligence, College Helpdesk Chatbot, TensorFlow MLP, TF-IDF, A* Search, Forward Chaining, "
        "Fuzzy Logic, FastAPI, Offline Expert System.",
        bold_prefix="Keywords: ",
    )

    # 6. Table of Contents
    add_chapter_heading(doc, "TABLE OF CONTENTS", page_break=True)
    toc_rows = [
        ["Cover Page", "Project Title, Group Member Details & University Information", "1"],
        ["Certificate", "Departmental Project Completion Certificate", "2"],
        ["Declaration", "Student Authorship Declaration", "3"],
        ["Acknowledgement", "Acknowledgements", "4"],
        ["Abstract", "Executive Summary & Keywords", "5"],
        ["Table of Contents", "Report Contents Overview", "6"],
        ["List of Figures", "Figures 4.1 – 6.7", "7"],
        ["List of Tables", "Tables 1.1 – 6.2", "8"],
        ["List of Abbreviations", "Technical Acronyms & Definitions", "9"],
        ["Chapter 1", "Introduction (1.1 – 1.6)", "10"],
        ["Chapter 2", "Literature Review (2.1 – 2.5)", "13"],
        ["Chapter 3", "System Analysis and Requirements (3.1 – 3.5)", "15"],
        ["Chapter 4", "System Design and Architecture (4.1 – 4.7)", "17"],
        ["Chapter 5", "Methodology and Implementation (5.1 – 5.9)", "21"],
        ["Chapter 6", "Results and Discussion (6.1 – 6.6)", "25"],
        ["Chapter 7", "Conclusion and Future Scope (7.1 – 7.3)", "31"],
        ["References", "References / Bibliography & Research Papers Referred", "32"],
        ["Appendix A", "REST API Endpoint & Test Summary", "33"],
        ["Appendix B", "Key Source Code Listings", "34"],
    ]
    add_styled_table(
        doc,
        ["Section", "Title / Subsections Covered", "Page No."],
        toc_rows,
        col_widths=[1.35, 3.60, 0.80],
    )

    # 7. List of Figures
    add_chapter_heading(doc, "LIST OF FIGURES", page_break=True)
    fig_rows = [
        ["Figure 4.1", "Proposed 4-Tier System Architecture of CampusAssist AI", "Chapter 4"],
        ["Figure 4.2", "Level-1 Data Flow Diagram (DFD) for Query & Admin Pipelines", "Chapter 4"],
        ["Figure 4.3", "Use Case Diagram for Student and Professor/Admin Actors", "Chapter 4"],
        ["Figure 4.4", "End-to-End Query Processing and Confidence Thresholding Flowchart", "Chapter 4"],
        ["Figure 4.5", "SQLite Database Schema and JSON Knowledge Base Structure", "Chapter 4"],
        ["Figure 5.1", "TensorFlow MLP Intent Classifier Network Architecture", "Chapter 5"],
        ["Figure 6.1", "Landing Page Interface with Animated Sketchbook Mascot", "Chapter 6"],
        ["Figure 6.2", "Student Chat Portal Answering All-Semester SGPA/CGPA Query", "Chapter 6"],
        ["Figure 6.3", "Forward-Chaining Eligibility Reasoning & Live Inspector Trace", "Chapter 6"],
        ["Figure 6.4", "A* Campus Navigation Output & BFS Node Comparison", "Chapter 6"],
        ["Figure 6.5", "Professor Administration Portal Dashboard & Unanswered Inbox", "Chapter 6"],
        ["Figure 6.6", "TensorFlow MLP Training Accuracy and Loss Curves (90 Epochs)", "Chapter 6"],
        ["Figure 6.7", "5-Fold Stratified Cross-Validation Confusion Matrix (36 Intents)", "Chapter 6"],
    ]
    add_styled_table(doc, ["Figure No.", "Figure Title", "Location"], fig_rows, col_widths=[1.1, 3.6, 1.0])

    # 8. List of Tables
    add_chapter_heading(doc, "LIST OF TABLES", page_break=True)
    tbl_rows = [
        ["Table 1.1", "Project Group Member Details", "Page 1"],
        ["Table 2.1", "Comparison Between Existing Systems and Proposed CampusAssist AI", "Chapter 2"],
        ["Table 3.1", "Minimum Hardware Requirements", "Chapter 3"],
        ["Table 3.2", "Software Stack and Library Specifications", "Chapter 3"],
        ["Table 4.1", "Core Software Modules and Responsibilities", "Chapter 4"],
        ["Table 4.2", "SQLite Database Table Specifications", "Chapter 4"],
        ["Table 5.1", "Dataset Summary Across Knowledge Base Files", "Chapter 5"],
        ["Table 5.2", "AI Model Selection and Architectural Justification", "Chapter 5"],
        ["Table 6.1", "5-Fold Cross-Validation Summary Metrics", "Chapter 6"],
        ["Table 6.2", "Representative Per-Intent Classification Performance & Routing", "Chapter 6"],
        ["Table A.1", "FastAPI REST Endpoint Reference", "Appendix A"],
    ]
    add_styled_table(doc, ["Table No.", "Table Title", "Location"], tbl_rows, col_widths=[1.1, 3.6, 1.0])

    # 9. List of Abbreviations
    add_chapter_heading(doc, "LIST OF ABBREVIATIONS", page_break=True)
    abbr_rows = [
        ["AI / ANN", "Artificial Intelligence / Artificial Neural Network"],
        ["API / REST", "Application Programming Interface / Representational State Transfer"],
        ["BFS / A*", "Breadth-First Search / A-Star Informed Search Algorithm"],
        ["CBCS / CIE", "Choice Based Credit System / Continuous Internal Evaluation"],
        ["CGPA / SGPA", "Cumulative Grade Point Average / Semester Grade Point Average"],
        ["CV", "Cross-Validation"],
        ["DFD", "Data Flow Diagram"],
        ["ERP / LMS", "Enterprise Resource Planning / Learning Management System"],
        ["FAQ", "Frequently Asked Questions"],
        ["JSON", "JavaScript Object Notation"],
        ["MLP", "Multi-Layer Perceptron"],
        ["NLP / OOV", "Natural Language Processing / Out-Of-Vocabulary"],
        ["TF-IDF", "Term Frequency – Inverse Document Frequency"],
    ]
    add_styled_table(doc, ["Abbreviation", "Full Form"], abbr_rows, col_widths=[1.4, 4.35])


def build_chapters(doc: Document) -> None:
    # ================= CHAPTER 1 =================
    add_chapter_heading(doc, "CHAPTER 1: INTRODUCTION", page_break=True)

    add_subheading(doc, "1.1 Introduction to the Project")
    add_body(
        doc,
        "CampusAssist AI is an intelligent, web-based conversational assistant built specifically to resolve academic, "
        "administrative, and campus-navigation queries for university students across all semesters (Semester I through "
        "Semester VIII). Modern universities generate vast volumes of operational information—ranging from semester-wise "
        "curricula, Continuous Internal Evaluation (CIE) guidelines, SGPA/CGPA grading rules, backlog and revaluation "
        "policies, fee deadlines, and scholarship schemes to campus building directions and departmental notices. "
        "CampusAssist AI unifies this dispersed knowledge into a single, intuitive chat portal coupled with a live "
        "Administration Portal for faculty.",
    )
    add_body(
        doc,
        "Unlike simplistic rule-only scripts or external paid Generative AI wrappers, CampusAssist AI demonstrates a "
        "transparent, hybrid Artificial Intelligence architecture. It integrates a TensorFlow Multi-Layer Perceptron (MLP) "
        "for natural-language intent classification, Fuzzy Logic membership scoring for handling spelling mistakes, "
        "a Forward-Chaining Rule Engine for deterministic exam eligibility evaluation, and an A* Informed Search Engine "
        "for shortest-path campus wayfinding. The entire system runs offline on standard local hardware without internet "
        "connectivity or API costs.",
    )

    add_subheading(doc, "1.2 Background of the Project")
    add_body(
        doc,
        "In engineering colleges such as Brainware University, students from first year to final year regularly need "
        "accurate, up-to-date answers outside office hours. First-year students need clarity on induction schedules, "
        "university registration, ABC/APAAR IDs, Wi-Fi onboarding, and foundation courses. Second- and third-year "
        "students seek guidance on core subjects, attendance condonation rules, summer internship No Objection Certificates "
        "(NOCs), and scholarship renewals. Final-year students frequently inquire about major capstone projects, campus "
        "placement drives, provisional degree certificates, caution-money refunds, and Letters of Recommendation (LORs).",
    )
    add_body(
        doc,
        "Currently, finding these answers requires navigating nested ERP menus, downloading multiple PDF circulars, "
        "or visiting physical counters such as the Examination Cell, Accounts Desk, or Department HOD Office during "
        "working hours. This creates repetitive clerical load for faculty and administrative staff while causing avoidable "
        "confusion for students.",
    )

    add_subheading(doc, "1.3 Problem Statement")
    add_body(
        doc,
        "Students lack a unified, accurate, 24/7 conversational helpdesk that can answer multi-semester college queries, "
        "reason over institutional attendance and fee rules, provide shortest walking directions across campus, gracefully "
        "handle typos or unknown queries, and allow non-technical faculty members to update knowledge and retrain the "
        "AI model without modifying source code.",
    )

    add_subheading(doc, "1.4 Objectives of the Project")
    add_bullet(doc, "Multi-Semester Coverage: ", "Design a comprehensive college knowledge base spanning 36 distinct query intents across Semesters I–VIII, admissions, exams, administration, campus life, and placements.")
    add_bullet(doc, "Hybrid AI Pipeline: ", "Implement an interpretable combination of TensorFlow MLP classification, Fuzzy Logic typo tolerance, Forward-Chaining eligibility rules, and A* campus pathfinding.")
    add_bullet(doc, "Continuous Learning Loop: ", "Log low-confidence and unrecognized student queries into SQLite so professors can add answers and retrain the neural network in one click.")
    add_bullet(doc, "Transparent Reasoning UI: ", "Provide an offline-ready sketchbook-themed interface with a live AI Reasoning Inspector showing confidence scores, matched rules, and search comparisons.")
    add_bullet(doc, "Zero-Dependency Local Deployment: ", "Ensure complete offline execution with FastAPI and SQLite for reliable institutional use and academic evaluation.")

    add_subheading(doc, "1.5 Scope of the Project")
    add_body(
        doc,
        "The scope of CampusAssist AI encompasses two web portals served from a unified FastAPI backend: "
        "(i) the Student Portal (/ and /chat), featuring natural-language chat, quick-query chips for every year, "
        "an interactive Exam Eligibility Checker modal, an A* Campus Pathfinder modal, and a live Notice Board; and "
        "(ii) the Professor Administration Portal (/admin), protected by session-token authentication, allowing faculty "
        "to publish/delete notices, create or edit FAQ intents, resolve unanswered student queries, inspect query analytics, "
        "and retrain the TensorFlow MLP model dynamically.",
    )

    add_subheading(doc, "1.6 Motivation")
    add_body(
        doc,
        "The primary motivation behind this project is twofold: first, to bridge classical AI theory (search algorithms, "
        "knowledge representation, expert rules, neural networks, and fuzzy uncertainty) with a practical software product; "
        "and second, to deliver a genuinely deployable campus tool that saves time for both students and faculty members.",
    )

    # ================= CHAPTER 2 =================
    add_chapter_heading(doc, "CHAPTER 2: LITERATURE REVIEW", page_break=True)

    add_subheading(doc, "2.1 Overview of Existing Research")
    add_body(
        doc,
        "Conversational agents in higher education have evolved from early pattern-matching systems such as ELIZA and "
        "AIML rule trees to statistical text classification and deep neural networks. In academic environments, accuracy, "
        "policy faithfulness, and low latency are critical because incorrect advice regarding attendance thresholds, "
        "fee deadlines, or backlog promotion rules can directly impact a student's academic standing.",
    )

    add_subheading(doc, "2.2 Review of Related Projects and Research Papers")
    add_bullet(doc, "Heuristic Graph Search (Hart, Nilsson & Raphael, 1968): ", "Introduced the A* algorithm combining path cost g(n) with an admissible heuristic h(n) to guarantee optimal shortest paths while exploring fewer nodes than uninformed Breadth-First Search.")
    add_bullet(doc, "Fuzzy Set Theory (Zadeh, 1965): ", "Established continuous membership degrees in [0, 1] for modeling approximate matching and linguistic uncertainty—ideal for recovering from student spelling errors.")
    add_bullet(doc, "TF-IDF Vector Space Modeling (Salton & Buckley, 1988): ", "Demonstrated that weighting terms by frequency and inverse document rarity provides compact, discriminative numerical features for short-text intent classification.")
    add_bullet(doc, "University FAQ Chatbots (Ranoliya et al., 2017; Bala et al., 2017): ", "Highlighted that combining intent classifiers with structured institutional databases significantly reduces helpdesk wait times, though pure static bots struggle when students phrase queries informally or ask unseen questions.")
    add_bullet(doc, "Intelligent Agents & Expert Systems (Russell & Norvig, 2020): ", "Defined goal-based agents and forward-chaining production systems as reliable mechanisms for deterministic policy enforcement.")

    add_subheading(doc, "2.3 Existing System")
    add_body(
        doc,
        "Existing campus information systems typically consist of static university web pages, downloadable PDF notices, "
        "ERP dashboards requiring multiple clicks, and physical department helpdesks. Some generic prototypes employ "
        "hardcoded if-else keyword matching or forward all queries to third-party cloud LLM APIs.",
    )

    add_subheading(doc, "2.4 Limitations of the Existing System")
    add_bullet(doc, "Information Fragmentation: ", "Students must search multiple PDFs or visit different offices for rules, maps, and notices.")
    add_bullet(doc, "Lack of Reasoning: ", "Static FAQs cannot evaluate numeric combinations such as 68% attendance plus a medical certificate and cleared fees.")
    add_bullet(doc, "Cloud API Dependency & Hallucination: ", "External LLM chatbots require paid API keys, fail offline, and may fabricate university-specific rules.")
    add_bullet(doc, "No Faculty Feedback Loop: ", "Traditional bots silently fail on unknown queries instead of capturing them for staff to resolve.")

    add_subheading(doc, "2.5 Proposed System")
    add_body(
        doc,
        "CampusAssist AI overcomes these limitations by pairing a lightweight offline TensorFlow MLP classifier with "
        "deterministic symbolic modules (A* Search and Forward-Chaining Rules) and a human-in-the-loop Faculty Admin Portal.",
    )
    add_styled_table(
        doc,
        ["Feature / Criterion", "Existing Static / Cloud Bots", "Proposed CampusAssist AI"],
        [
            ["Internet / Paid API Dependency", "Requires internet & API billing", "100% offline, self-contained local server"],
            ["Policy & Eligibility Checking", "Static text only", "Deterministic Forward-Chaining Rule Engine"],
            ["Campus Directions", "Static map image or none", "Interactive A* shortest-path route finder"],
            ["Typo & Slang Tolerance", "Often fails on misspellings", "Char n-gram TF-IDF + Fuzzy membership fusion"],
            ["Faculty Content Updates", "Requires developer code edits", "No-code Admin Portal + 1-click MLP retrain"],
        ],
        caption="Table 2.1: Comparison Between Existing Systems and Proposed CampusAssist AI",
        col_widths=[1.75, 1.95, 2.05],
    )

    # ================= CHAPTER 3 =================
    add_chapter_heading(doc, "CHAPTER 3: SYSTEM ANALYSIS AND REQUIREMENTS", page_break=True)

    add_subheading(doc, "3.1 Functional Requirements")
    add_bullet(doc, "FR1 — Natural Language Query Answering: ", "Accept student questions across all semesters (Sem I–VIII) and return accurate institutional responses.")
    add_bullet(doc, "FR2 — Campus Pathfinding: ", "Compute shortest walking distance, estimated time, and step-by-step instructions between any two campus nodes via A* Search.")
    add_bullet(doc, "FR3 — Exam Eligibility Evaluation: ", "Evaluate attendance percentage, medical certificate status, and fee clearance via prioritized forward-chaining rules.")
    add_bullet(doc, "FR4 — Uncertainty Disambiguation & Logging: ", "Offer clarifying suggestions for medium-confidence queries and log low-confidence queries for faculty review.")
    add_bullet(doc, "FR5 — Professor Administration Portal: ", "Authenticate faculty users and allow CRUD management of FAQs, notices, unanswered queries, analytics, and model retraining.")

    add_subheading(doc, "3.2 Non-Functional Requirements")
    add_bullet(doc, "Offline Reliability: ", "Zero external CDN or cloud API calls during runtime; CSS, SVG illustrations, and ML models execute locally.")
    add_bullet(doc, "Low Latency: ", "Chat inference completes in under 150 ms per query on standard CPU hardware; full MLP retraining completes in a few seconds.")
    add_bullet(doc, "Usability & Transparency: ", "Responsive layout with an optional AI Reasoning Inspector displaying confidence and active engine trace.")
    add_bullet(doc, "Security: ", "SHA-256 salted password hashing and Bearer session tokens protecting administrative endpoints.")

    add_subheading(doc, "3.3 Hardware Requirements")
    add_styled_table(
        doc,
        ["Component", "Minimum Specification", "Recommended Specification"],
        [
            ["Processor", "Dual-Core x86_64 CPU (1.8 GHz+)", "Quad-Core Intel i5 / Ryzen 5 or higher"],
            ["RAM", "4 GB", "8 GB or higher"],
            ["Storage", "1.5 GB free disk space", "3 GB free SSD space"],
            ["Display", "1280 × 720 resolution", "1920 × 1080 resolution"],
        ],
        caption="Table 3.1: Minimum Hardware Requirements",
        col_widths=[1.4, 2.15, 2.2],
    )

    add_subheading(doc, "3.4 Software Requirements")
    add_styled_table(
        doc,
        ["Layer", "Technology / Library", "Purpose"],
        [
            ["Operating System", "Windows 10/11, Linux, or macOS", "Host execution environment"],
            ["Runtime", "Python 3.11 / 3.12", "Core backend & TensorFlow compatibility"],
            ["Web Framework", "FastAPI & Uvicorn", "REST API serving & static hosting"],
            ["AI & ML Stack", "TensorFlow/Keras, Scikit-learn, NumPy", "TF-IDF vectorization, MLP training & CV"],
            ["Database", "SQLite 3", "Notices, query logs, inbox & admin auth"],
            ["Frontend & Testing", "HTML5, CSS3, Vanilla JS, Pytest, Matplotlib", "Offline UI, automated tests & plots"],
        ],
        caption="Table 3.2: Software Stack and Library Specifications",
        col_widths=[1.35, 2.15, 2.25],
    )

    add_subheading(doc, "3.5 Feasibility Study")
    add_body(
        doc,
        "Technical Feasibility: Python, FastAPI, TensorFlow, and SQLite are mature, open-source technologies that run "
        "smoothly on standard student laptops without dedicated GPUs. Operational Feasibility: The Professor Portal "
        "requires zero programming knowledge, enabling easy departmental adoption. Economic Feasibility: Built entirely "
        "with free open-source tools and local execution, resulting in zero licensing or recurring API costs. Schedule "
        "Feasibility: Modular separation allowed incremental development and automated testing within a single semester timeline.",
    )

    # ================= CHAPTER 4 =================
    add_chapter_heading(doc, "CHAPTER 4: SYSTEM DESIGN AND ARCHITECTURE", page_break=True)

    add_subheading(doc, "4.1 System Architecture")
    add_body(
        doc,
        "CampusAssist AI is structured around a four-tier architecture separating presentation, API routing, AI reasoning, "
        "and data persistence. All incoming student requests pass through the FastAPI gateway into the central Agent "
        "Orchestrator, which inspects the query for deterministic triggers (numeric attendance facts, campus navigation "
        "locations, or notice requests) before invoking the TensorFlow MLP and Fuzzy Logic confidence router.",
    )

    add_subheading(doc, "4.2 Proposed System Architecture Diagram")
    add_figure(doc, ASSETS_DIR / "architecture_diagram.png", "Figure 4.1: Proposed 4-Tier System Architecture of CampusAssist AI", width_in=5.5)

    add_subheading(doc, "4.3 Data Flow Diagram (DFD)")
    add_body(
        doc,
        "The Level-1 Data Flow Diagram illustrates how queries originate from Students, pass through Query Intake (1.0), "
        "branch either to Rule & A* Reasoning (2.0) or TensorFlow MLP & Fuzzy Scoring (3.0), and record telemetry into "
        "SQLite (D2). Simultaneously, the Professor/Admin entity interacts with the Admin & Retrain Pipeline (4.0) to "
        "update JSON knowledge stores (D1) and resolve pending queries.",
    )
    add_figure(doc, ASSETS_DIR / "dfd_diagram.png", "Figure 4.2: Level-1 Data Flow Diagram (DFD) for Query & Admin Pipelines", width_in=5.5)

    add_subheading(doc, "4.4 Use Case Diagram")
    add_body(
        doc,
        "The system defines two primary actors: Student (who queries all-semester FAQs, finds campus routes, checks "
        "exam eligibility, and views live notices/reasoning traces) and Professor/Admin (who manages FAQs, publishes "
        "notices, resolves unanswered queries, and triggers model retraining).",
    )
    add_figure(doc, ASSETS_DIR / "use_case_diagram.png", "Figure 4.3: Use Case Diagram for Student and Professor/Admin Actors", width_in=5.2)

    add_subheading(doc, "4.5 Flowchart")
    add_figure(doc, ASSETS_DIR / "flowchart_diagram.png", "Figure 4.4: End-to-End Query Processing and Confidence Thresholding Flowchart", width_in=5.1)

    add_subheading(doc, "4.6 Module Description")
    add_styled_table(
        doc,
        ["Module / File", "Primary Responsibility", "Key Techniques"],
        [
            ["ai/agent.py", "Central Agent Orchestrator", "Perceive-Reason-Act loop & routing"],
            ["ai/search_engine.py", "Campus Pathfinder", "A* Search (Euclidean h) & BFS comparison"],
            ["ai/rule_engine.py", "Policy & Eligibility Expert", "Prioritized Forward Chaining & regex parser"],
            ["ai/intent_nn.py", "Intent Classifier", "Word+Char TF-IDF + TensorFlow MLP"],
            ["ai/uncertainty.py", "Typo & Ambiguity Handler", "Fuzzy membership & 3-tier confidence fusion"],
            ["data/db.py & app.py", "Persistence & REST Server", "SQLite CRUD, Bearer auth, FastAPI endpoints"],
        ],
        caption="Table 4.1: Core Software Modules and Responsibilities",
        col_widths=[1.45, 1.95, 2.35],
    )

    add_subheading(doc, "4.7 Database Design")
    add_body(
        doc,
        "Persistent storage combines relational SQLite tables in data/college.db for transactional operational data "
        "(notices, query logs, unanswered student questions, and admin credentials) with human-readable JSON stores "
        "for domain knowledge (intents.json, campus_graph.json, and rules.json).",
    )
    add_figure(doc, ASSETS_DIR / "db_schema_diagram.png", "Figure 4.5: SQLite Database Schema and JSON Knowledge Base Structure", width_in=5.4)
    add_styled_table(
        doc,
        ["Table Name", "Columns", "Role in System"],
        [
            ["notices", "id, title, content, category, created_at", "Stores live college notices displayed on UI and chat"],
            ["query_logs", "id, query, predicted_intent, confidence, decision_tier, module_used, created_at", "Tracks telemetry and analytics for Professor dashboard"],
            ["unanswered_queries", "id, query, suggested_intent, confidence, status, resolved_intent, created_at", "Captures low-confidence questions for faculty resolution"],
            ["admin_users", "username, password_hash, display_name", "Authenticates professors with SHA-256 salted hashes"],
        ],
        caption="Table 4.2: SQLite Database Table Specifications",
        col_widths=[1.3, 2.3, 2.15],
    )

    # ================= CHAPTER 5 =================
    add_chapter_heading(doc, "CHAPTER 5: METHODOLOGY AND IMPLEMENTATION", page_break=True)

    add_subheading(doc, "5.1 Methodology")
    add_body(
        doc,
        "The system was engineered following an iterative modular methodology: (1) curating a multi-semester institutional "
        "dataset; (2) building and unit-testing each AI engine independently; (3) unifying routing inside CampusAgent; "
        "(4) exposing REST endpoints via FastAPI; (5) designing an offline sketchbook-styled frontend; and (6) running "
        "automated integration tests and 5-fold stratified cross-validation.",
    )

    add_subheading(doc, "5.2 Dataset Description and Source")
    add_body(
        doc,
        "The primary NLP dataset (data/intents.json) was curated specifically around university academic regulations, "
        "B.Tech CSE Semester I–VIII curricula, examination procedures, fee/scholarship policies, and campus student "
        "services. It contains 36 distinct intent classes and 310 labeled student query patterns across 8 broad categories "
        "(General, Academics, Examinations, Admissions, Administration, Campus Life, Placements, and Navigation).",
    )
    add_styled_table(
        doc,
        ["Data File", "Records / Size", "Key Attributes"],
        [
            ["data/intents.json", "36 intents, 310 patterns", "tag, category, patterns[], responses[], quick_action"],
            ["data/campus_graph.json", "11 nodes, 14 bidirectional edges", "id, name, (x, y) coords, floor, aliases[], distance"],
            ["data/rules.json", "5 exam rules, 2 scholarship rules", "id, priority, conditions, status, explanation, next_step"],
        ],
        caption="Table 5.1: Dataset Summary Across Knowledge Base Files",
        col_widths=[1.6, 1.75, 2.4],
    )

    add_subheading(doc, "5.3 Data Collection")
    add_body(
        doc,
        "Training phrases were authored to mirror authentic student phrasing, abbreviations (e.g., SGPA, CGPA, NOC, LOR, "
        "SVMCM, ERP), semester-specific queries (Sem I through Sem VIII), and informal wording. Furthermore, the built-in "
        "Unanswered Inbox enables continuous real-world data collection once deployed on campus.",
    )

    add_subheading(doc, "5.4 Data Preprocessing")
    add_bullet(doc, "Text Normalization: ", "Strings are lowercased and stripped of extraneous punctuation during fuzzy comparison.")
    add_bullet(doc, "Dual TF-IDF Feature Extraction: ", "A Scikit-learn FeatureUnion concatenates word n-grams (1, 2) and word-boundary character n-grams (3, 5) with sublinear term-frequency scaling so morphological variants and minor typos retain shared features.")
    add_bullet(doc, "Out-Of-Vocabulary (OOV) Guard: ", "Before running neural inference, the word-level TF-IDF vector is inspected; if zero vocabulary words match, the classifier returns 0.0 confidence rather than allowing dense-layer biases to produce false positives on gibberish.")

    add_subheading(doc, "5.5 Algorithm Used")
    add_bullet(doc, "A* Informed Search: ", "Minimizes f(n) = g(n) + h(n), where g(n) is cumulative walking distance in meters and h(n) is Euclidean distance between building coordinates.")
    add_bullet(doc, "Forward-Chaining Production Rules: ", "Matches working-memory facts (attendance, medical_certificate, fee_cleared) against priority-ordered policy rules until the first matching rule fires.")
    add_bullet(doc, "TensorFlow MLP Classifier: ", "Maps sparse TF-IDF vectors through a ReLU hidden layer and Softmax output distribution across 36 intent classes.")
    add_bullet(doc, "Fuzzy Belief Fusion: ", "Blends SequenceMatcher ratio (0.45) and best per-token fuzzy match (0.55) into a fuzzy membership score mu_fuzzy, then computes combined confidence = 0.65 * P_nn + 0.35 * mu_fuzzy (with a >= 0.85 fuzzy typo-rescue floor).")

    add_subheading(doc, "5.6 AI/ML Model Selection and Justification")
    add_figure(doc, ASSETS_DIR / "mlp_architecture.png", "Figure 5.1: TensorFlow MLP Intent Classifier Network Architecture", width_in=5.5)
    add_styled_table(
        doc,
        ["Candidate Approach", "Pros", "Limitations for This Project", "Selection"],
        [
            ["Keyword If-Else Rules", "Simple, deterministic", "Fails on unseen phrasing & typos", "Used only for policy & route triggers"],
            ["Large Transformer / Cloud LLM", "Fluent open-ended chat", "Requires GPU or paid API & internet", "Rejected (violates offline reliability)"],
            ["TF-IDF + TensorFlow MLP + Fuzzy", "Trains in ~3s on CPU, offline, high accuracy", "Needs ~8–12 patterns per new intent", "Selected (Optimal balance)"],
        ],
        caption="Table 5.2: AI Model Selection and Architectural Justification",
        col_widths=[1.45, 1.45, 1.55, 1.3],
    )

    add_subheading(doc, "5.7 Model Training and Testing")
    add_body(
        doc,
        "The TensorFlow Sequential model uses an input layer matching the FeatureUnion TF-IDF dimension, a Dense(128, "
        "activation='relu') layer, Dropout(0.2) regularization, and a Dense(36, activation='softmax') output layer. "
        "It is compiled with Adam (learning_rate=0.01) and sparse_categorical_crossentropy loss, trained for 90 epochs "
        "with batch size 16 on shuffled data. Trained artifacts (intent_mlp.keras, tfidf_vectorizer.pkl, labels.json) are "
        "persisted to disk and automatically reloaded on startup unless intent labels change.",
    )

    add_subheading(doc, "5.8 Implementation Details")
    add_body(
        doc,
        "The backend exposes REST APIs via FastAPI (/api/info, /api/chat, /api/tools/eligibility, /api/tools/navigate, "
        "/api/notices, and /api/admin/*). The frontend is built with pure HTML5, CSS3, and Vanilla JavaScript without "
        "external CDNs, featuring a ruled-paper sketchbook visual design, animated inline SVG illustrations, interactive "
        "modals, and an optional AI Reasoning Inspector panel.",
    )

    add_subheading(doc, "5.9 Tools and Technologies Used")
    add_body(
        doc,
        "Python 3.12, FastAPI 0.165, Uvicorn 0.54, TensorFlow 2.21, Keras 3.15, Scikit-learn 1.9, NumPy 2.5, Matplotlib 3.11, "
        "SQLite 3, Pytest 9.2, HTTPX, HTML5/CSS3, and Vanilla JavaScript.",
    )

    # ================= CHAPTER 6 =================
    add_chapter_heading(doc, "CHAPTER 6: RESULTS AND DISCUSSION", page_break=True)

    add_subheading(doc, "6.1 Experimental Setup")
    add_body(
        doc,
        "All experiments were executed locally on Windows (64-bit) inside an isolated Python 3.12 virtual environment "
        "on standard CPU hardware. Automated verification was performed using Pytest + FastAPI TestClient, while "
        "generalization performance of the 36-class neural intent classifier was measured via 5-fold Stratified "
        "Cross-Validation (evaluation/evaluate_model.py).",
    )

    add_subheading(doc, "6.2 Output Screenshots")
    add_body(
        doc,
        "Figures 6.1 through 6.5 present genuine screenshots captured from the live running application across the "
        "Welcome Portal, Student Chat Portal, Interactive Policy & Navigation tools, and Professor Admin Portal.",
    )
    add_figure(doc, ASSETS_DIR / "screen_landing.png", "Figure 6.1: Landing Page Interface with Animated Sketchbook Mascot & Quick Cards", width_in=5.4)
    add_figure(doc, ASSETS_DIR / "screen_chat_sgpa.png", "Figure 6.2: Student Chat Portal Answering All-Semester SGPA/CGPA Query", width_in=5.4)
    add_figure(doc, ASSETS_DIR / "screen_eligibility.png", "Figure 6.3: Forward-Chaining Eligibility Reasoning & Live Inspector Trace", width_in=5.4)
    add_figure(doc, ASSETS_DIR / "screen_navigation.png", "Figure 6.4: A* Campus Navigation Output & BFS Node Exploration Comparison", width_in=5.4)
    add_figure(doc, ASSETS_DIR / "screen_admin.png", "Figure 6.5: Professor Administration Portal Dashboard & Unanswered Inbox", width_in=5.4)

    add_subheading(doc, "6.3 Performance Evaluation")
    add_body(
        doc,
        "During full-dataset training over 90 epochs, the TensorFlow MLP converges smoothly toward near-zero cross-entropy "
        "loss and ~97–100% training accuracy within a few seconds. To evaluate honest out-of-sample generalization on "
        "unseen phrasing, 5-fold stratified cross-validation was conducted across all 310 patterns and 36 intent classes.",
    )
    add_figure(doc, EVAL_DIR / "training_curves.png", "Figure 6.6: TensorFlow MLP Training Accuracy and Loss Curves (90 Epochs)", width_in=5.4)
    add_figure(doc, EVAL_DIR / "confusion_matrix.png", "Figure 6.7: 5-Fold Stratified Cross-Validation Confusion Matrix (36 Intents)", width_in=5.3)

    add_subheading(doc, "6.4 Evaluation Metrics")
    add_styled_table(
        doc,
        ["Evaluation Metric", "Observed Value", "Scope / Notes"],
        [
            ["5-Fold Stratified CV Accuracy", "60.00%", "310 patterns across 36 intent classes"],
            ["Macro Average Precision / Recall / F1", "0.63 / 0.60 / 0.60", "Unweighted average over all 36 intents"],
            ["Weighted Average Precision / Recall / F1", "0.62 / 0.60 / 0.60", "Support-weighted average across 310 samples"],
            ["Pytest Integration Suite", "4 / 4 Passed (100%)", "Navigation, rules, all-sem chat, admin auth"],
            ["A* vs BFS Node Exploration (Gate -> AI Lab)", "6 vs 11 nodes (~247 m)", "45.5% fewer nodes explored by A*"],
        ],
        caption="Table 6.1: 5-Fold Cross-Validation and System Evaluation Metrics",
        col_widths=[2.1, 1.5, 2.15],
    )

    add_styled_table(
        doc,
        ["Intent Class", "Precision", "Recall", "F1-Score", "Support"],
        [
            ["refund_withdrawal", "1.00", "0.88", "0.93", "8"],
            ["greeting", "0.92", "0.92", "0.92", "12"],
            ["goodbye", "1.00", "0.82", "0.90", "11"],
            ["admit_card_hall_ticket", "0.86", "0.86", "0.86", "7"],
            ["placements_internships", "1.00", "0.75", "0.86", "8"],
            ["admissions_process", "0.71", "1.00", "0.83", "10"],
            ["scholarship_info", "0.88", "0.78", "0.82", "9"],
            ["anti_ragging_grievance", "1.00", "0.67", "0.80", "6"],
            ["library_services", "0.70", "0.88", "0.78", "8"],
            ["id_card_bonafide", "0.71", "0.83", "0.77", "6"],
        ],
        caption="Table 6.2: Representative Per-Intent 5-Fold Cross-Validation Performance",
        col_widths=[2.05, 0.9, 0.9, 0.95, 0.95],
    )

    add_subheading(doc, "6.5 Result Analysis")
    add_body(
        doc,
        "Intents with distinct domain vocabulary—such as refund_withdrawal (0.93 F1), greeting (0.92 F1), "
        "admit_card_hall_ticket (0.86 F1), placements_internships (0.86 F1), and scholarship_info (0.82 F1)—achieve "
        "strong cross-validation scores even with only 7–12 training examples per class. Classes with lower standalone "
        "CV scores, such as campus_directions (0.11 F1) and attendance_eligibility_check (0.62 F1), overlap lexically "
        "with general location or exam queries; however, in the live CampusAgent pipeline, those queries are intercepted "
        "before neural classification by deterministic location-alias extraction (Module II A*) and numeric attendance "
        "parsing (Module III Rule Engine), raising live operational reliability substantially.",
    )

    add_subheading(doc, "6.6 Discussion")
    add_body(
        doc,
        "Combining statistical neural classification with symbolic AI modules proved highly effective for a college "
        "domain. While pure 36-class text classification with ~8–10 samples per class naturally exhibits some lexical "
        "confusion across overlapping academic topics (e.g., Sem III–IV vs Sem V–VI phrasing), the Professor Portal's "
        "Unanswered Inbox and one-click retraining mechanism directly resolve edge cases over time as real student "
        "phrasings are added.",
    )

    # ================= CHAPTER 7 =================
    add_chapter_heading(doc, "CHAPTER 7: CONCLUSION AND FUTURE SCOPE", page_break=True)

    add_subheading(doc, "7.1 Conclusion")
    add_body(
        doc,
        "CampusAssist AI successfully delivers a practical, offline, and extensible AI Chatbot for college queries "
        "covering all semesters from 1st Year to Final Year. By integrating an Intelligent Agent Orchestrator, A* "
        "Campus Navigator, Forward-Chaining Policy Rule Engine, TensorFlow MLP Classifier, and Fuzzy Uncertainty "
        "Router alongside a no-code Professor Administration Portal, the project fulfills both academic AI engineering "
        "objectives and real-world institutional usability.",
    )

    add_subheading(doc, "7.2 Limitations")
    add_bullet(doc, "Dataset Size per Intent: ", "With 6–12 training patterns per class across 36 intents, unseen paraphrasing without shared keywords can fall into the ambiguous or unknown tier until faculty add examples.")
    add_bullet(doc, "Single-Turn Context: ", "Each chat request is evaluated independently without multi-turn conversational memory across follow-up pronouns.")
    add_bullet(doc, "Static Coordinate Graph: ", "Campus map nodes and walking distances are pre-configured in JSON rather than pulled from live GPS.")

    add_subheading(doc, "7.3 Future Enhancements")
    add_bullet(doc, "Multilingual & Voice Support: ", "Add Bengali/Hindi query translation and browser Web Speech API voice input/output.")
    add_bullet(doc, "ERP Live Integration: ", "Connect read-only student ERP APIs so students can fetch personalized attendance percentages and fee dues automatically.")
    add_bullet(doc, "Local Sentence Embeddings: ", "Upgrade TF-IDF features to lightweight offline sentence-transformer embeddings (e.g., ONNX MiniLM) to boost 5-fold CV accuracy above 90%.")
    add_bullet(doc, "Multi-Turn Context Memory: ", "Maintain session dialogue state for follow-up questions across semesters and departments.")

    # ================= FINAL PAGES =================
    add_chapter_heading(doc, "REFERENCES / BIBLIOGRAPHY", page_break=True)
    refs = [
        "[1] S. Russell and P. Norvig, Artificial Intelligence: A Modern Approach, 4th ed., Pearson Education, 2020.",
        "[2] E. Rich, K. Knight, and S. B. Nair, Artificial Intelligence, 3rd ed., McGraw-Hill Education, 2017.",
        "[3] D. Jurafsky and J. H. Martin, Speech and Language Processing, 3rd ed. (Draft), Stanford University, 2024.",
        "[4] TensorFlow Developers, \"TensorFlow & Keras Sequential API Documentation,\" https://www.tensorflow.org/api_docs.",
        "[5] S. Ramírez, \"FastAPI High-Performance Python Web Framework Documentation,\" https://fastapi.tiangolo.com.",
        "[6] F. Pedregosa et al., \"Scikit-learn: Machine Learning in Python,\" Journal of Machine Learning Research, vol. 12, pp. 2825–2830, 2011.",
        "[7] Brainware University, \"B.Tech Computer Science & Engineering Syllabus (Course Code: BTS57201A — Artificial Intelligence),\" 2024.",
    ]
    for ref in refs:
        add_body(doc, ref, space_after=5)

    add_subheading(doc, "Research Papers Referred")
    papers = [
        "[P1] P. E. Hart, N. J. Nilsson, and B. Raphael, \"A Formal Basis for the Heuristic Determination of Minimum Cost Paths,\" IEEE Transactions on Systems Science and Cybernetics, vol. 4, no. 2, pp. 100–107, 1968.",
        "[P2] L. A. Zadeh, \"Fuzzy Sets,\" Information and Control, vol. 8, no. 3, pp. 338–353, 1965.",
        "[P3] G. Salton and C. Buckley, \"Term-weighting approaches in automatic text retrieval,\" Information Processing & Management, vol. 24, no. 5, pp. 513–523, 1988.",
        "[P4] B. R. Ranoliya, N. Raghuwanshi, and S. Singh, \"Chatbot for University Related FAQs,\" International Conference on Advances in Computing, Communications and Informatics (ICACCI), IEEE, 2017.",
    ]
    for p_item in papers:
        add_body(doc, p_item, space_after=5)

    add_chapter_heading(doc, "APPENDIX A: REST API & TEST SUMMARY", page_break=True)
    add_styled_table(
        doc,
        ["Method & Endpoint", "Auth", "Description"],
        [
            ["GET / , /chat , /admin", "Public", "Serves Landing Page, Student Chat Portal, and Professor Portal"],
            ["GET /api/info", "Public", "Returns college name, model metrics, campus locations, and notices"],
            ["POST /api/chat", "Public", "Runs Agent Orchestrator across rules, A*, MLP, and fuzzy logic"],
            ["POST /api/tools/eligibility", "Public", "Runs Forward-Chaining exam eligibility rule check"],
            ["POST /api/tools/navigate", "Public", "Computes A* shortest path and BFS comparison count"],
            ["POST /api/admin/login", "Public", "Authenticates faculty and issues Bearer session token"],
            ["GET /api/admin/overview", "Bearer", "Returns analytics, model metrics, notices, and pending inbox"],
            ["POST / DELETE /api/admin/intents", "Bearer", "Creates, updates, or deletes college FAQ intents"],
            ["POST /api/admin/unanswered/{id}/resolve", "Bearer", "Maps or creates FAQ from unanswered query and retrains MLP"],
            ["POST /api/admin/retrain", "Bearer", "Triggers live TensorFlow MLP retraining"],
        ],
        caption="Table A.1: FastAPI REST Endpoint Reference",
        col_widths=[2.1, 0.75, 2.9],
    )

    add_chapter_heading(doc, "APPENDIX B: KEY SOURCE CODE LISTINGS", page_break=True)
    add_code_block(
        doc,
        "Listing B.1: A* Shortest-Path Search (ai/search_engine.py)",
        """def astar_path(self, start: str, goal: str) -> dict[str, Any]:
    open_heap = [(self.heuristic(start, goal), 0.0, start)]
    came_from, g_score, closed, explored = {}, {start: 0.0}, set(), 0
    while open_heap:
        _, current_g, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        closed.add(current)
        explored += 1
        if current == goal:
            break
        for edge in self.adj[current]:
            nxt = edge["to"]
            tentative_g = current_g + edge["distance"]
            if tentative_g < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative_g
                came_from[nxt] = (current, edge["instruction"])
                heapq.heappush(open_heap, (tentative_g + self.heuristic(nxt, goal), tentative_g, nxt))""",
    )
    add_code_block(
        doc,
        "Listing B.2: TensorFlow MLP Architecture & OOV Guard (ai/intent_nn.py)",
        """model = tf.keras.Sequential([
    tf.keras.layers.Input(shape=(X.shape[1],)),
    tf.keras.layers.Dense(128, activation="relu"),
    tf.keras.layers.Dropout(0.2),
    tf.keras.layers.Dense(len(labels), activation="softmax"),
])
model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=0.01),
    loss="sparse_categorical_crossentropy",
    metrics=["accuracy"],
)""",
    )
    add_code_block(
        doc,
        "Listing B.3: Fuzzy Belief Fusion & Thresholding (ai/uncertainty.py)",
        """for tag in all_tags:
    p_nn = nn_map.get(tag, 0.0)
    mu_fuzzy = fuzzy_score if tag == fuzzy_intent else 0.0
    combined = 0.65 * p_nn + 0.35 * mu_fuzzy
    candidates.append((tag, round(combined, 4)))
if combined_conf >= 0.58:
    tier = "confident"
elif combined_conf >= 0.34:
    tier = "ambiguous"
else:
    tier = "unknown" """,
    )


def main() -> None:
    doc = configure_document()
    build_preliminary_pages(doc)
    build_chapters(doc)
    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    print(f"Report generated successfully: {OUT_DOCX}")


if __name__ == "__main__":
    main()
