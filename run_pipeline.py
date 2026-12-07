"""End-to-end entrypoint for the Insurance Claims Cleaning & Reconciliation Pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.clean_claims import run_cleaning
from src.db_reconcile import load_tables_to_sqlite, run_sql_reconciliation
from src.excel_report import generate_excel_report


PROJECT_ROOT = Path(__file__).resolve().parent


def main(raw_csv: Path | None = None) -> int:
    raw_csv_path = raw_csv or (PROJECT_ROOT / "data" / "raw" / "insurance_claims.csv")
    cleaned_csv_path = PROJECT_ROOT / "data" / "cleaned" / "cleaned_claims.csv"
    quarantine_csv_path = PROJECT_ROOT / "data" / "cleaned" / "quarantine_claims.csv"
    audit_json_path = PROJECT_ROOT / "data" / "cleaned" / "cleaning_audit_log.json"
    db_path = PROJECT_ROOT / "data" / "db" / "insurance_claims.db"
    schema_sql_path = PROJECT_ROOT / "sql" / "01_schema.sql"
    recon_sql_path = PROJECT_ROOT / "sql" / "02_reconciliation.sql"
    checklist_sql_path = PROJECT_ROOT / "sql" / "03_validation_checklist.sql"
    excel_path = PROJECT_ROOT / "reports" / "insurance_claims_reconciliation.xlsx"

    print(f"[1/4] Cleaning raw dataset: {raw_csv_path}")
    cleaned_df, quarantine_df, audit = run_cleaning(
        raw_csv_path, cleaned_csv_path, quarantine_csv_path, audit_json_path
    )
    print(
        f"      Raw={audit.raw_row_count} | Cleaned={audit.cleaned_row_count} | "
        f"Quarantined={audit.quarantine_row_count} | Negative Umbrella Fixed={audit.negative_umbrella_corrected}"
    )

    print(f"[2/4] Loading raw, cleaned, and quarantine tables into SQLite: {db_path}")
    load_tables_to_sqlite(db_path, schema_sql_path, raw_csv_path, cleaned_df, quarantine_df)

    print("[3/4] Running SQL reconciliation & validation checklist...")
    sql_results = run_sql_reconciliation(db_path, recon_sql_path, checklist_sql_path)

    print("\n--- Overall SQL Reconciliation ---")
    print(sql_results["overall_reconciliation"].to_string(index=False))

    print("\n--- Automated Validation Checklist ---")
    checklist_df = sql_results["validation_checklist"]
    print(checklist_df[["check_id", "category", "check_name", "variance", "status"]].to_string(index=False))

    print(f"\n[4/4] Generating Excel workbook: {excel_path}")
    generate_excel_report(excel_path, audit, sql_results, cleaned_df, quarantine_df)

    all_passed = bool((checklist_df["status"] == "PASS").all())
    print(f"\nPipeline complete. Validation Gate: {'PASS' if all_passed else 'FAIL'}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Insurance Claims Cleaning & Reconciliation Pipeline")
    parser.add_argument("--raw-csv", type=Path, default=None, help="Optional path to raw CSV file")
    args = parser.parse_args()
    sys.exit(main(args.raw_csv))
