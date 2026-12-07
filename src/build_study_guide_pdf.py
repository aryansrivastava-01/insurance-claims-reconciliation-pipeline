"""Generate a beginner-friendly Project Guide & Data Analyst Interview Q&A PDF."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#1F4E78")
SLATE = colors.HexColor("#334155")
LIGHT_BG = colors.HexColor("#F1F5F9")
ALT_ROW = colors.HexColor("#F8FAFC")
ACCENT_BLUE = colors.HexColor("#D9E1F2")
PASS_BG = colors.HexColor("#E2EFDA")
PASS_TEXT = colors.HexColor("#274E13")
WARN_BG = colors.HexColor("#FFF2CC")
BORDER_GRAY = colors.HexColor("#CBD5E1")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DocTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=25,
            textColor=colors.white,
            alignment=TA_LEFT,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#E2E8F0"),
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=NAVY,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=SLATE,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.8,
            leading=14,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "BulletItem",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=13.5,
            leftIndent=14,
            firstLineIndent=-8,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=3.5,
        ),
        "code": ParagraphStyle(
            "CodeBlock",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.HexColor("#0F172A"),
            backColor=LIGHT_BG,
            borderPadding=6,
            spaceBefore=3,
            spaceAfter=6,
        ),
        "qa_q": ParagraphStyle(
            "Question",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.2,
            leading=14,
            textColor=NAVY,
            spaceBefore=8,
            spaceAfter=2,
            keepWithNext=True,
        ),
        "qa_a": ParagraphStyle(
            "Answer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=13.5,
            leftIndent=10,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=6,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=11.5,
            textColor=colors.white,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.6,
            leading=11.5,
            textColor=colors.HexColor("#1E293B"),
        ),
        "callout": ParagraphStyle(
            "Callout",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=13.5,
            textColor=colors.HexColor("#0F172A"),
        ),
    }


def _styled_table(rows: list[list[str]], col_widths: list[float], st: dict) -> Table:
    data = []
    for r_idx, row in enumerate(rows):
        style_use = st["tbl_hdr"] if r_idx == 0 else st["tbl_cell"]
        data.append([Paragraph(str(cell), style_use) for cell in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _callout_box(text: str, bg_color, st: dict, width: float = 6.9 * inch) -> Table:
    tbl = Table([[Paragraph(text, st["callout"])]], colWidths=[width])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                ("BOX", (0, 0), (-1, -1), 0.75, NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return tbl


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(0.8 * inch, 0.45 * inch, "Project 1: Insurance Claims Data Cleaning & Reconciliation Pipeline")
    canvas.drawRightString(LETTER[0] - 0.8 * inch, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    st = _styles()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.7 * inch,
        title="Insurance Claims Data Cleaning & Reconciliation Pipeline - Study Guide & Interview Q&A",
    )

    story = []

    # Banner Header
    banner = Table(
        [
            [Paragraph("Insurance Claims Data Cleaning &amp; Reconciliation Pipeline", st["title"])],
            [
                Paragraph(
                    "Simple Step-by-Step Project Breakdown + Data Analyst Interview Questions &amp; Answers<br/>"
                    "Tools: Python (pandas) | SQL (SQLite) | Excel (openpyxl) | Automated Testing (unittest)",
                    st["subtitle"],
                )
            ],
        ],
        colWidths=[6.9 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 12))

    # Section 1: Big Picture
    story.append(Paragraph("1. The Big Picture (Explained Simply)", st["h1"]))
    story.append(
        Paragraph(
            "Imagine an insurance company hands you a messy spreadsheet of <b>1,000 car insurance claims</b>. "
            "Before finance teams or analysts can trust those numbers for reports, you have to clean the mess, "
            "catch impossible mistakes, prove no money went missing, and deliver a clean report.",
            st["body"],
        )
    )
    story.append(
        _callout_box(
            "<b>One-Sentence Summary for Interviews:</b><br/>"
            "\"My pipeline cleans messy insurance data in Python, routes invalid records to a quarantine table "
            "instead of silently deleting them, proves in SQL that 100% of rows and dollars reconcile with $0.00 variance, "
            "and generates a formula-driven Excel audit report.\"",
            ACCENT_BLUE,
            st,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "• <b>Step 1 — Python Cleaning (src/clean_claims.py):</b> Reads 1,000 raw rows, fixes missing placeholders, "
            "formats dates/numbers, fixes or flags outliers, and splits rows into <b>999 Cleaned</b> + <b>1 Quarantined</b>.<br/>"
            "• <b>Step 2 — SQLite &amp; SQL Proof (sql/ + src/db_reconcile.py):</b> Loads Raw, Cleaned, and Quarantine tables "
            "into <i>insurance_claims.db</i>, enforces database CHECK rules, and runs 10 automated PASS/FAIL checks.<br/>"
            "• <b>Step 3 — Excel Business Report (src/excel_report.py):</b> Creates a 5-tab workbook "
            "(<i>insurance_claims_reconciliation.xlsx</i>) with live Excel formulas for managers and auditors.",
            st["body"],
        )
    )

    # Section 2: Problems found in Raw Data
    story.append(Paragraph("2. What Was Wrong in the Raw Data (5 Real Issues Found)", st["h1"]))
    story.append(
        Paragraph(
            "The raw file (<i>data/raw/insurance_claims.csv</i>) comes from a public Kaggle Auto Insurance dataset "
            "(1,000 rows, 39 columns). When we profiled it, we uncovered five real-world data problems:",
            st["body"],
        )
    )
    issues_table = [
        ["#", "Problem Found", "Where & How Many", "What Our Pipeline Did"],
        [
            "1",
            "Question marks ('?') instead of real values",
            "collision_type (178), property_damage (360), police_report_available (343)",
            "Mapped collision_type '?' to 'Not Applicable' for Vehicle Theft (94) & Parked Car (84); mapped the flag '?' values to 'UNKNOWN'.",
        ],
        [
            "2",
            "Silent 'None' CSV parser trap",
            "authorities_contacted (91 rows had the word 'None')",
            "Normal pandas read_csv() turns 'None' into blank NaN. We read with keep_default_na=False and standardized it to 'No Authority'.",
        ],
        [
            "3",
            "Messy column names & wrong types",
            "policy_deductable typo; capital-gains / capital-loss hyphens; integer ZIPs",
            "Renamed to clean snake_case (policy_deductible, capital_gains, capital_loss); kept IDs/ZIPs as text; parsed dates to YYYY-MM-DD.",
        ],
        [
            "4",
            "Impossible negative coverage limit",
            "Policy 526039 had umbrella_limit = -1,000,000",
            "Clamped to 0, preserved original value in umbrella_limit_raw, and logged 'CORRECTED_NEGATIVE_UMBRELLA'.",
        ],
        [
            "5",
            "Impossible date order",
            "Policy 794731: incident_date (2015-02-02) was 20 days BEFORE bind date (2015-02-22)",
            "Quarantined into quarantine_claims with reason INCIDENT_BEFORE_BIND_DATE instead of silently deleting it.",
        ],
    ]
    story.append(_styled_table(issues_table, [0.35 * inch, 1.55 * inch, 2.0 * inch, 3.0 * inch], st))
    story.append(Spacer(1, 8))

    # Section 3: Detailed Breakdown of Each Stage
    story.append(Paragraph("3. Step-by-Step Breakdown of How the Project Works", st["h1"]))

    story.append(Paragraph("A. Python Cleaning &amp; Quarantine (src/clean_claims.py)", st["h2"]))
    story.append(
        Paragraph(
            "• <b>Why Quarantine instead of df.dropna()?</b> Deleting Policy 794731 would erase $973.50 of premiums "
            "and $51,090.00 of claims—leaving finance asking where the money went. Putting it in <i>quarantine_claims</i> "
            "keeps 100% of dollars accounted for.<br/>"
            "• <b>Duplicate &amp; Type Protection:</b> Strips spaces and currency symbols (e.g., '$1,406.91'), catches exact "
            "duplicate rows and duplicate policy numbers, and checks that <i>total_claim_amount = injury + property + vehicle</i>.<br/>"
            "• <b>Outlier Strategy:</b> Impossible numbers (like negative umbrella_limit) are fixed and logged. High statistical "
            "outliers (outside 1.5 x IQR on premiums/claims) are <i>flagged</i> (is_outlier = 1) without altering dollar totals.",
            st["body"],
        )
    )

    story.append(Paragraph("B. SQLite Database &amp; SQL Audit (sql/ + src/db_reconcile.py)", st["h2"]))
    story.append(
        Paragraph(
            "• <b>01_schema.sql (Database Rules):</b> Creates 4 tables in <i>insurance_claims.db</i>: <i>raw_claims</i>, "
            "<i>cleaned_claims</i>, <i>quarantine_claims</i>, and <i>reconciliation_runs</i>. Enforces SQL CHECK constraints "
            "on <i>cleaned_claims</i> so invalid dates, negative limits, or mismatched claim math can never enter.<br/>"
            "• <b>02_reconciliation.sql (Financial Tie-Out):</b> Uses SQL CTEs (WITH blocks) and LEFT JOINs to verify "
            "<b>Raw = Cleaned + Quarantine</b> overall, by state (IL, IN, OH), and by incident type.<br/>"
            "• <b>03_validation_checklist.sql (10-Point Gate):</b> Runs 10 PASS/FAIL assertions covering row conservation, "
            "100% raw_row_id lineage, premium tie-out, claim tie-out, component sum math, date logic, vehicle year logic, "
            "primary-key uniqueness, zero leftover '?'/NULLs, and domain bounds.",
            st["body"],
        )
    )

    recon_table = [
        ["Metric", "Raw Table", "Cleaned Table", "Quarantine Table", "Variance", "Status"],
        ["Record Count", "1,000", "999", "1", "0", "PASS"],
        ["Total Annual Premium", "$1,256,406.15", "$1,255,432.65", "$973.50", "$0.00", "PASS"],
        ["Total Claim Amount", "$52,761,940.00", "$52,710,850.00", "$51,090.00", "$0.00", "PASS"],
        ["Injury Claim Total", "$7,433,420.00", "$7,425,560.00", "$7,860.00", "$0.00", "PASS"],
        ["Property Claim Total", "$7,399,570.00", "$7,391,710.00", "$7,860.00", "$0.00", "PASS"],
        ["Vehicle Claim Total", "$37,928,950.00", "$37,893,580.00", "$35,370.00", "$0.00", "PASS"],
    ]
    story.append(_styled_table(recon_table, [1.8 * inch, 1.05 * inch, 1.15 * inch, 1.1 * inch, 0.9 * inch, 0.9 * inch], st))
    story.append(Spacer(1, 8))

    story.append(Paragraph("C. Excel Workbook &amp; Tests (src/excel_report.py, run_pipeline.py, tests/)", st["h2"]))
    story.append(
        Paragraph(
            "• <b>5-Tab Excel Report:</b> <i>Executive_Summary</i> (live =C6+D6 &amp; =B6-E6 tie-out formulas), "
            "<i>Validation_Checklist</i> (all 10 PASS badges + COUNTIF summary), <i>SQL_Reconciliation</i> (state &amp; "
            "incident-type tables), <i>Exceptions_&amp;_Outliers</i> (quarantined policy + flagged outliers), and "
            "<i>Cleaned_Claims</i> (all 999 clean rows ready for PivotTables).<br/>"
            "• <b>One-Command Runner &amp; Tests:</b> <i>python3 run_pipeline.py</i> executes all stages end-to-end. "
            "<i>tests/test_pipeline.py</i> runs 2 automated tests: synthetic dirty data (duplicates, currency strings, bad dates) "
            "and full end-to-end Kaggle reconciliation.",
            st["body"],
        )
    )

    story.append(PageBreak())

    # Section 4: Data Analyst Interview Questions & Answers
    story.append(Paragraph("4. Data Analyst Interview Questions &amp; Model Answers", st["h1"]))
    story.append(
        Paragraph(
            "When presenting this project in a Data Analyst interview, interviewers test whether you understand "
            "<b>business impact, data integrity, SQL reasoning, and edge cases</b>—not just Python syntax. "
            "Below are the top questions you can expect and strong answers based on what you actually built.",
            st["body"],
        )
    )

    qa_sections = [
        (
            "Category A: Data Cleaning &amp; Business Judgment",
            [
                (
                    "Q1. Why did you put Policy 794731 in a quarantine table instead of deleting it with dropna()?",
                    "<b>Answer:</b> In financial and insurance analytics, silently dropping rows breaks accounting tie-outs. "
                    "Deleting Policy 794731 would hide $973.50 in annual premiums and $51,090.00 in claims. By routing it to "
                    "<i>quarantine_claims</i> with the reason <i>INCIDENT_BEFORE_BIND_DATE</i>, I kept bad data out of analytics "
                    "while proving <i>Raw = Cleaned + Quarantine</i> with $0.00 unexplained variance—and gave operations the exact "
                    "policy ID to investigate.",
                ),
                (
                    "Q2. Why did you replace '?' in collision_type with 'Not Applicable' instead of 'Unknown' or the mode?",
                    "<b>Answer:</b> I profiled '?' against <i>incident_type</i> first and discovered 100% of the 178 '?' rows were "
                    "'Vehicle Theft' (94) or 'Parked Car' (84). Replacing those with the most common collision type (like 'Rear Collision') "
                    "would fabricate false collision data. Domain-aware imputation ('Not Applicable' for non-collisions, 'UNKNOWN' for "
                    "missing yes/no flags) preserves true business meaning.",
                ),
                (
                    "Q3. Tell me about a tricky data bug you discovered during this project.",
                    "<b>Answer:</b> In <i>authorities_contacted</i>, 91 rows contained the literal string 'None' meaning no authority "
                    "was called. Standard <i>pandas.read_csv()</i> converts 'None' into <i>NaN</i> automatically, which later caused a "
                    "SQL NOT NULL failure when reloading from CSV. I solved it by ingesting with <i>keep_default_na=False</i> and "
                    "normalizing missing/none tokens to 'No Authority'.",
                ),
                (
                    "Q4. How did you decide which outliers to fix vs. keep?",
                    "<b>Answer:</b> I separated <b>invalid domain errors</b> from <b>valid statistical extremes</b>. An umbrella_limit of "
                    "-1,000,000 (Policy 526039) is impossible, so I clamped it to 0 and kept <i>umbrella_limit_raw</i> for auditability. "
                    "By contrast, high premiums and claims flagged by Tukey's 1.5 x IQR fence can be legitimate severe accidents—so I "
                    "flagged them in <i>outlier_flags</i> without altering the dollar amounts, preserving exact financial reconciliation.",
                ),
            ],
        ),
        (
            "Category B: SQL &amp; Reconciliation Logic",
            [
                (
                    "Q5. Explain how your SQL reconciliation proves no records were lost or double-counted.",
                    "<b>Answer:</b> Every raw row receives a unique <i>raw_row_id</i> (1 to 1,000). In <i>03_validation_checklist.sql</i>, "
                    "Check #1 verifies <i>COUNT(raw) = COUNT(cleaned) + COUNT(quarantine)</i>, and Check #2 uses <i>NOT EXISTS</i> "
                    "and an <i>INNER JOIN</i> across <i>raw_row_id</i> to prove 0 raw IDs are missing and 0 appear in both tables. "
                    "<i>02_reconciliation.sql</i> also reconciles premiums and claims at state and incident-type grain.",
                ),
                (
                    "Q6. Why add SQL CHECK constraints in 01_schema.sql if Python already cleaned the data?",
                    "<b>Answer:</b> Defense in depth. Python cleans the batch today, but database CHECK constraints "
                    "(like <i>umbrella_limit &gt;= 0</i> and <i>DATE(incident_date) &gt;= DATE(policy_bind_date)</i>) ensure that "
                    "even if another script or manual insert touches <i>cleaned_claims</i> later, the database rejects corrupt rows.",
                ),
                (
                    "Q7. Which SQL concepts did you use in your reconciliation queries?",
                    "<b>Answer:</b> Common Table Expressions (<i>WITH</i> clauses) to aggregate raw, cleaned, and quarantine metrics "
                    "separately; <i>LEFT JOIN</i> with <i>COALESCE(..., 0.0)</i> so states/categories with 0 quarantined rows still tie out; "
                    "<i>UNION ALL</i> to build a unified 10-row validation checklist; and <i>CASE WHEN</i>, <i>DATE()</i>, and "
                    "<i>STRFTIME()</i> for automated PASS/FAIL date assertions.",
                ),
                (
                    "Q8. Live SQL Follow-Up: How would you analyze fraud rate or average claim by state using cleaned_claims?",
                    "<b>Answer:</b> I can query <i>cleaned_claims</i> directly:<br/>"
                    "<font face='Courier' size='8.2'>SELECT policy_state, COUNT(*) AS claims, ROUND(AVG(is_fraud)*100, 2) AS fraud_pct, "
                    "ROUND(AVG(total_claim_amount), 2) AS avg_claim FROM cleaned_claims GROUP BY policy_state ORDER BY fraud_pct DESC;</font>",
                ),
            ],
        ),
        (
            "Category C: Stakeholder Reporting, Testing &amp; Scaling",
            [
                (
                    "Q9. Why generate an Excel workbook if the clean data is already in SQLite and CSV?",
                    "<b>Answer:</b> Finance, audit, and operations stakeholders live in Excel, not SQLite. Putting the reconciliation "
                    "summary, 10-point PASS/FAIL checklist, quarantined/outlier rows, and 999 cleaned records into one formatted workbook "
                    "with live Excel formulas (<i>=C6+D6</i>, <i>=B6-E6</i>, <i>=COUNTIF(...)</i>) lets stakeholders verify the math themselves.",
                ),
                (
                    "Q10. The Kaggle CSV had 0 duplicate rows—how do you know your duplicate handling actually works?",
                    "<b>Answer:</b> I wrote an automated unit test (<i>test_dirty_synthetic_edge_cases</i> in <i>tests/test_pipeline.py</i>) "
                    "that injects exact duplicate rows, duplicate <i>policy_number</i> keys, formatted currency strings ('$1,406.91'), "
                    "negative limits, and bad dates into the cleaner and asserts that each is caught and quarantined accurately.",
                ),
                (
                    "Q11. How would you present a failed validation check or quarantined record to a non-technical manager?",
                    "<b>Answer:</b> Lead with clarity and action: 'Out of 1,000 claims totaling $52.76M, 999 claims ($52.71M) passed all "
                    "10 quality checks and are ready for reporting. One policy (#794731, $51,090 claim) was held in quarantine because "
                    "the incident date precedes the policy bind date by 20 days—please confirm the correct bind date with underwriting.'",
                ),
                (
                    "Q12. How would you scale this pipeline from 1,000 rows in SQLite to millions of rows in production?",
                    "<b>Answer:</b> Swap SQLite for a cloud warehouse (PostgreSQL, Snowflake, or BigQuery), process incremental daily "
                    "batches using a <i>batch_id</i> instead of full reloads, convert <i>03_validation_checklist.sql</i> into automated "
                    "<b>dbt tests</b> orchestrated by Airflow/Prefect, and send Slack/email alerts whenever any check returns FAIL.",
                ),
            ],
        ),
    ]

    for cat_title, items in qa_sections:
        story.append(Paragraph(cat_title, st["h2"]))
        for q_text, a_text in items:
            story.append(Paragraph(q_text, st["qa_q"]))
            story.append(Paragraph(a_text, st["qa_a"]))

    # Section 5: 60-Second Cheat Sheet
    story.append(Spacer(1, 6))
    story.append(Paragraph("5. Interview Numbers Cheat Sheet (Keep Handy)", st["h1"]))
    cheat_rows = [
        ["Item", "Exact Verified Value"],
        ["Dataset Size", "1,000 raw rows x 39 columns -> 999 cleaned + 1 quarantined"],
        ["Placeholders & Nulls Fixed", "collision_type: 178 | property_damage: 360 | police_report_available: 343 | authorities_contacted: 91"],
        ["Quarantined Record", "Policy #794731 (raw_row_id 579): incident 2015-02-02 < bind 2015-02-22 ($973.50 prem, $51,090 claim)"],
        ["Domain Outlier Fixed", "Policy #526039: umbrella_limit -1,000,000 -> 0 (IQR flags: 9 premium, 1 total claim, 5 property claim)"],
        ["Financial Tie-Out", "Premiums: $1,256,406.15 | Claims: $52,761,940.00 | Variance: $0.00 across all tables"],
        ["Validation & Tests", "10 / 10 SQL Validation Checks PASS | 2 / 2 Automated Python Tests OK"],
    ]
    story.append(_styled_table(cheat_rows, [2.1 * inch, 4.8 * inch], st))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "reports" / "Insurance_Claims_Project_Guide_and_Interview_QA.pdf"
    result = build_pdf(out)
    print(f"Generated PDF: {result}")
