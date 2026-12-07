"""Excel reconciliation and validation checklist workbook generator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows

from src.clean_claims import CleaningAuditSummary


HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
TOTAL_FILL = PatternFill(start_color="F2F4F8", end_color="F2F4F8", fill_type="solid")
PASS_FILL = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
FAIL_FILL = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
WARN_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="1F4E78")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="1F4E78")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="000000")
BODY_FONT = Font(name="Calibri", size=10, color="000000")
PASS_FONT = Font(name="Calibri", size=10, bold=True, color="274E13")
FAIL_FONT = Font(name="Calibri", size=10, bold=True, color="9C0006")

THIN_SIDE = Side(style="thin", color="D0D7DE")
DOUBLE_BOTTOM = Side(style="double", color="1F4E78")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
TOTAL_BORDER = Border(top=THIN_SIDE, bottom=DOUBLE_BOTTOM, left=THIN_SIDE, right=THIN_SIDE)

CURRENCY_FMT = "$#,##0.00"
INT_FMT = "#,##0"


def _auto_fit_columns(ws, min_width: int = 12, max_width: int = 44) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            if val.startswith("="):
                continue
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def _style_header_row(ws, row_idx: int, start_col: int, end_col: int) -> None:
    for c in range(start_col, end_col + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER
    ws.row_dimensions[row_idx].height = 24


def _build_executive_summary(
    wb: Workbook,
    audit: CleaningAuditSummary,
    overall_recon_df: pd.DataFrame,
    checklist_df: pd.DataFrame,
) -> None:
    ws = wb.active
    ws.title = "Executive_Summary"
    ws.views.sheetView[0].showGridLines = True

    ws["A1"] = "Insurance Claims Data Cleaning & Reconciliation Report"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} | Source: Kaggle Auto Insurance Claims (insurance_claims.csv)"
    ws["A2"].font = Font(name="Calibri", size=9, italic=True, color="595959")

    # KPI Summary Banner
    ws["A4"] = "1. Overall Portfolio Reconciliation (Raw = Cleaned + Quarantine)"
    ws["A4"].font = SECTION_FONT

    headers = ["Metric", "Raw Table", "Cleaned Table", "Quarantine Table", "Reconciled (Cleaned + Quar)", "Variance", "Status"]
    for idx, h in enumerate(headers, start=1):
        ws.cell(row=5, column=idx, value=h)
    _style_header_row(ws, 5, 1, len(headers))

    for i, row in overall_recon_df.iterrows():
        r = 6 + i
        is_count = "Count" in str(row["metric"])
        num_fmt = INT_FMT if is_count else CURRENCY_FMT

        ws.cell(row=r, column=1, value=row["metric"]).font = BOLD_FONT
        c_raw = ws.cell(row=r, column=2, value=float(row["raw_value"]))
        c_cln = ws.cell(row=r, column=3, value=float(row["cleaned_value"]))
        c_qua = ws.cell(row=r, column=4, value=float(row["quarantine_value"]))
        c_rec = ws.cell(row=r, column=5, value=f"=C{r}+D{r}")
        c_var = ws.cell(row=r, column=6, value=f"=B{r}-E{r}")
        c_sta = ws.cell(row=r, column=7, value=f'=IF(ABS(F{r})<0.01,"PASS","FAIL")')

        for col_i, cell in enumerate([ws.cell(row=r, column=1), c_raw, c_cln, c_qua, c_rec, c_var, c_sta], start=1):
            cell.border = CELL_BORDER
            if col_i in (2, 3, 4, 5, 6):
                cell.font = BODY_FONT
                cell.number_format = num_fmt
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_i == 7:
                cell.font = PASS_FONT if abs(float(row["variance"])) < 0.01 else FAIL_FONT
                cell.fill = PASS_FILL if abs(float(row["variance"])) < 0.01 else FAIL_FILL
                cell.alignment = Alignment(horizontal="center", vertical="center")

    # Section 2: Cleaning Actions Audit
    start_row = 14
    ws.cell(row=start_row, column=1, value="2. Data Cleaning & Anomaly Remediation Summary").font = SECTION_FONT
    audit_headers = ["Cleaning Dimension", "Action Taken", "Records / Cells Affected"]
    for idx, h in enumerate(audit_headers, start=1):
        ws.cell(row=start_row + 1, column=idx, value=h)
    _style_header_row(ws, start_row + 1, 1, 3)

    audit_rows = [
        ("Placeholders ('?')", "collision_type mapped to 'Not Applicable' for Theft/Parked Car", audit.placeholders_replaced.get("collision_type", 0)),
        ("Placeholders ('?')", "property_damage '?' standardized to 'UNKNOWN'", audit.placeholders_replaced.get("property_damage", 0)),
        ("Placeholders ('?')", "police_report_available '?' standardized to 'UNKNOWN'", audit.placeholders_replaced.get("police_report_available", 0)),
        ("Null / Literal 'None'", "authorities_contacted missing/'None' normalized to 'No Authority'", audit.nulls_imputed.get("authorities_contacted", 0)),
        ("Date Logic Quarantine", "incident_date < policy_bind_date quarantined (preserved in quarantine_claims)", audit.date_logic_violations_quarantined),
        ("Exact Duplicates", "Exact duplicate rows removed to quarantine", audit.exact_duplicates_quarantined),
        ("Duplicate Keys", "Duplicate policy_number rows removed to quarantine", audit.duplicate_policy_numbers_quarantined),
        ("Invalid Domain Outlier", "Negative umbrella_limit (-1,000,000) clamped to 0 and logged", audit.negative_umbrella_corrected),
        ("IQR Outliers (Flagged)", "policy_annual_premium outside 1.5*IQR flagged (preserved for tie-out)", audit.iqr_outlier_counts.get("policy_annual_premium", 0)),
        ("IQR Outliers (Flagged)", "total_claim_amount outside 1.5*IQR flagged (preserved for tie-out)", audit.iqr_outlier_counts.get("total_claim_amount", 0)),
        ("IQR Outliers (Flagged)", "property_claim outside 1.5*IQR flagged (preserved for tie-out)", audit.iqr_outlier_counts.get("property_claim", 0)),
    ]

    for idx, (dim, action, count_val) in enumerate(audit_rows):
        r = start_row + 2 + idx
        c1 = ws.cell(row=r, column=1, value=dim)
        c2 = ws.cell(row=r, column=2, value=action)
        c3 = ws.cell(row=r, column=3, value=int(count_val))
        c1.font = BOLD_FONT
        c2.font = BODY_FONT
        c3.font = BODY_FONT
        c3.number_format = INT_FMT
        c3.alignment = Alignment(horizontal="right", vertical="center")
        for c in (c1, c2, c3):
            c.border = CELL_BORDER

    # Section 3: Validation Rollup linked via formulas to Validation_Checklist
    v_row = start_row + 2 + len(audit_rows) + 2
    ws.cell(row=v_row, column=1, value="3. Automated Validation Gate").font = SECTION_FONT
    n_checks = len(checklist_df)
    last_check_row = 5 + n_checks
    ws.cell(row=v_row + 1, column=1, value="Checks Passed").font = BOLD_FONT
    ws.cell(row=v_row + 1, column=2, value=f'=COUNTIF(Validation_Checklist!G6:G{last_check_row},"PASS")').number_format = INT_FMT
    ws.cell(row=v_row + 2, column=1, value="Checks Failed").font = BOLD_FONT
    ws.cell(row=v_row + 2, column=2, value=f'=COUNTIF(Validation_Checklist!G6:G{last_check_row},"FAIL")').number_format = INT_FMT
    ws.cell(row=v_row + 3, column=1, value="Overall Gate Status").font = BOLD_FONT
    gate_cell = ws.cell(
        row=v_row + 3,
        column=2,
        value=f'=IF(COUNTIF(Validation_Checklist!G6:G{last_check_row},"FAIL")=0,"PASS","FAIL")',
    )
    all_passed = bool((checklist_df["status"] == "PASS").all())
    gate_cell.font = PASS_FONT if all_passed else FAIL_FONT
    gate_cell.fill = PASS_FILL if all_passed else FAIL_FILL
    gate_cell.alignment = Alignment(horizontal="center", vertical="center")
    for rr in range(v_row + 1, v_row + 4):
        ws.cell(row=rr, column=1).border = CELL_BORDER
        ws.cell(row=rr, column=2).border = CELL_BORDER

    _auto_fit_columns(ws, min_width=16, max_width=56)


def _build_validation_checklist(wb: Workbook, checklist_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Validation_Checklist")
    ws["A1"] = "Automated SQL & Pipeline Validation Checklist"
    ws["A1"].font = TITLE_FONT

    n_checks = len(checklist_df)
    last_row = 5 + n_checks
    ws["A3"] = "Overall Status:"
    ws["A3"].font = BOLD_FONT
    ws["B3"] = f'=IF(COUNTIF(G6:G{last_row},"FAIL")=0,"ALL " & COUNTIF(G6:G{last_row},"PASS") & " CHECKS PASSED","FAILED CHECKS DETECTED")'
    all_passed = bool((checklist_df["status"] == "PASS").all())
    ws["B3"].font = PASS_FONT if all_passed else FAIL_FONT
    ws["B3"].fill = PASS_FILL if all_passed else FAIL_FILL

    headers = ["Check ID", "Category", "Validation Rule", "Expected Condition", "Observed Value", "Variance", "Status"]
    for idx, h in enumerate(headers, start=1):
        ws.cell(row=5, column=idx, value=h)
    _style_header_row(ws, 5, 1, len(headers))

    for i, row in checklist_df.iterrows():
        r = 6 + i
        vals = [
            int(row["check_id"]),
            row["category"],
            row["check_name"],
            row["expected_rule"],
            row["actual_value"],
            float(row["variance"]),
            row["status"],
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c_idx, value=val)
            cell.border = CELL_BORDER
            cell.font = BODY_FONT
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif c_idx == 6:
                cell.number_format = "0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 7:
                is_pass = str(val) == "PASS"
                cell.font = PASS_FONT if is_pass else FAIL_FONT
                cell.fill = PASS_FILL if is_pass else FAIL_FILL
                cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.freeze_panes = "A6"
    _auto_fit_columns(ws, min_width=14, max_width=58)


def _write_breakdown_table(
    ws,
    title: str,
    df: pd.DataFrame,
    group_col_label: str,
    group_col_key: str,
    start_row: int,
) -> int:
    ws.cell(row=start_row, column=1, value=title).font = SECTION_FONT
    headers = [
        group_col_label,
        "Raw Count",
        "Cleaned Count",
        "Quarantine Count",
        "Count Variance",
        "Raw Premium ($)",
        "Cleaned Premium ($)",
        "Quarantine Premium ($)",
        "Premium Variance ($)",
        "Raw Claims ($)",
        "Cleaned Claims ($)",
        "Quarantine Claims ($)",
        "Claim Variance ($)",
    ]
    header_row = start_row + 1
    for c_idx, h in enumerate(headers, start=1):
        ws.cell(row=header_row, column=c_idx, value=h)
    _style_header_row(ws, header_row, 1, len(headers))

    first_data = header_row + 1
    for i, row in df.iterrows():
        r = first_data + i
        ws.cell(row=r, column=1, value=row[group_col_key]).font = BOLD_FONT
        ws.cell(row=r, column=2, value=int(row["raw_count"])).number_format = INT_FMT
        ws.cell(row=r, column=3, value=int(row["cleaned_count"])).number_format = INT_FMT
        ws.cell(row=r, column=4, value=int(row["quarantine_count"])).number_format = INT_FMT
        ws.cell(row=r, column=5, value=f"=B{r}-(C{r}+D{r})").number_format = INT_FMT

        ws.cell(row=r, column=6, value=float(row["raw_premium"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=7, value=float(row["cleaned_premium"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=8, value=float(row["quarantine_premium"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=9, value=f"=F{r}-(G{r}+H{r})").number_format = CURRENCY_FMT

        ws.cell(row=r, column=10, value=float(row["raw_claims"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=11, value=float(row["cleaned_claims"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=12, value=float(row["quarantine_claims"])).number_format = CURRENCY_FMT
        ws.cell(row=r, column=13, value=f"=J{r}-(K{r}+L{r})").number_format = CURRENCY_FMT

        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r, column=c_idx)
            cell.border = CELL_BORDER
            if c_idx > 1:
                cell.font = BODY_FONT
                cell.alignment = Alignment(horizontal="right", vertical="center")

    last_data = first_data + len(df) - 1
    total_row = last_data + 1
    ws.cell(row=total_row, column=1, value="TOTAL").font = BOLD_FONT
    ws.cell(row=total_row, column=1).fill = TOTAL_FILL
    ws.cell(row=total_row, column=1).border = TOTAL_BORDER

    for c_idx in range(2, len(headers) + 1):
        col_letter = get_column_letter(c_idx)
        cell = ws.cell(row=total_row, column=c_idx, value=f"=SUM({col_letter}{first_data}:{col_letter}{last_data})")
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = TOTAL_BORDER
        cell.number_format = INT_FMT if c_idx <= 5 else CURRENCY_FMT
        cell.alignment = Alignment(horizontal="right", vertical="center")

    return total_row + 3


def _build_sql_reconciliation(
    wb: Workbook,
    state_df: pd.DataFrame,
    incident_df: pd.DataFrame,
) -> None:
    ws = wb.create_sheet("SQL_Reconciliation")
    ws["A1"] = "SQL Multi-Grain Reconciliation (Raw vs Cleaned + Quarantine)"
    ws["A1"].font = TITLE_FONT

    next_row = _write_breakdown_table(
        ws,
        "1. Reconciliation by Policy State",
        state_df,
        "Policy State",
        "policy_state",
        start_row=3,
    )
    _write_breakdown_table(
        ws,
        "2. Reconciliation by Incident Type",
        incident_df,
        "Incident Type",
        "incident_type",
        start_row=next_row,
    )
    _auto_fit_columns(ws, min_width=14, max_width=32)


def _build_exceptions_and_outliers(
    wb: Workbook,
    cleaned_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
) -> None:
    ws = wb.create_sheet("Exceptions_&_Outliers")
    ws["A1"] = "Quarantined Records & Flagged Statistical / Domain Outliers"
    ws["A1"].font = TITLE_FONT

    # Section A: Quarantine Table
    ws["A3"] = f"1. Quarantined Records ({len(quarantine_df)} rows)"
    ws["A3"].font = SECTION_FONT
    q_cols = [
        "raw_row_id",
        "policy_number",
        "policy_state",
        "policy_bind_date",
        "incident_date",
        "days_bind_to_incident",
        "policy_annual_premium",
        "total_claim_amount",
        "quarantine_reason",
    ]
    for idx, col in enumerate(q_cols, start=1):
        ws.cell(row=4, column=idx, value=col)
    _style_header_row(ws, 4, 1, len(q_cols))

    if quarantine_df.empty:
        ws.cell(row=5, column=1, value="No records quarantined.").font = BODY_FONT
        next_start = 7
    else:
        for i, row in quarantine_df[q_cols].iterrows():
            r = 5 + i
            for c_idx, col in enumerate(q_cols, start=1):
                cell = ws.cell(row=r, column=c_idx, value=row[col])
                cell.border = CELL_BORDER
                cell.font = FAIL_FONT if col == "quarantine_reason" else BODY_FONT
                cell.fill = FAIL_FILL if col == "quarantine_reason" else PatternFill(fill_type=None)
                if col == "policy_annual_premium":
                    cell.number_format = CURRENCY_FMT
                elif col == "total_claim_amount":
                    cell.number_format = CURRENCY_FMT
        next_start = 5 + len(quarantine_df) + 2

    # Section B: Flagged Outliers in Cleaned Table
    outliers_df = cleaned_df[cleaned_df["is_outlier"] == 1].copy()
    ws.cell(row=next_start, column=1, value=f"2. Flagged Outliers & Domain Corrections in Cleaned Data ({len(outliers_df)} rows)").font = SECTION_FONT
    o_cols = [
        "raw_row_id",
        "policy_number",
        "policy_state",
        "umbrella_limit_raw",
        "umbrella_limit",
        "policy_annual_premium",
        "total_claim_amount",
        "property_claim",
        "outlier_flags",
    ]
    header_r = next_start + 1
    for idx, col in enumerate(o_cols, start=1):
        ws.cell(row=header_r, column=idx, value=col)
    _style_header_row(ws, header_r, 1, len(o_cols))

    for i, (_, row) in enumerate(outliers_df[o_cols].iterrows()):
        r = header_r + 1 + i
        for c_idx, col in enumerate(o_cols, start=1):
            cell = ws.cell(row=r, column=c_idx, value=row[col])
            cell.border = CELL_BORDER
            cell.font = BODY_FONT
            if col == "outlier_flags":
                cell.fill = WARN_FILL
            if col in {"policy_annual_premium", "total_claim_amount", "property_claim"}:
                cell.number_format = CURRENCY_FMT
            elif col in {"umbrella_limit_raw", "umbrella_limit"}:
                cell.number_format = INT_FMT

    _auto_fit_columns(ws, min_width=14, max_width=48)


def _build_cleaned_data_sheet(wb: Workbook, cleaned_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Cleaned_Claims")
    for r_idx, row in enumerate(dataframe_to_rows(cleaned_df, index=False, header=True), start=1):
        ws.append(row)
        if r_idx == 1:
            _style_header_row(ws, 1, 1, len(cleaned_df.columns))

    currency_cols = {"policy_annual_premium", "total_claim_amount", "injury_claim", "property_claim", "vehicle_claim"}
    col_indices = {name: idx + 1 for idx, name in enumerate(cleaned_df.columns)}
    for col_name in currency_cols:
        if col_name in col_indices:
            c_idx = col_indices[col_name]
            for r in range(2, len(cleaned_df) + 2):
                ws.cell(row=r, column=c_idx).number_format = CURRENCY_FMT

    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cleaned_df.columns))}{len(cleaned_df) + 1}"
    _auto_fit_columns(ws, min_width=12, max_width=32)


def generate_excel_report(
    output_xlsx_path: str | Path,
    audit: CleaningAuditSummary,
    sql_results: dict[str, pd.DataFrame],
    cleaned_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
) -> Path:
    """Generate formatted multi-sheet Excel reconciliation & validation workbook."""
    output_xlsx_path = Path(output_xlsx_path)
    output_xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    _build_executive_summary(
        wb,
        audit,
        sql_results["overall_reconciliation"],
        sql_results["validation_checklist"],
    )
    _build_validation_checklist(wb, sql_results["validation_checklist"])
    _build_sql_reconciliation(
        wb,
        sql_results["reconciliation_by_state"],
        sql_results["reconciliation_by_incident_type"],
    )
    _build_exceptions_and_outliers(wb, cleaned_df, quarantine_df)
    _build_cleaned_data_sheet(wb, cleaned_df)

    wb.save(output_xlsx_path)
    return output_xlsx_path
