"""Unit and integration tests for the Insurance Claims Cleaning & Reconciliation Pipeline."""

from __future__ import annotations

from contextlib import closing
import sqlite3
import sys
import unittest
from pathlib import Path

import openpyxl
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.clean_claims import clean_claims_dataframe
from src.db_reconcile import load_tables_to_sqlite, run_sql_reconciliation
from src.excel_report import generate_excel_report


class TestClaimsPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.raw_csv = PROJECT_ROOT / "data" / "raw" / "insurance_claims.csv"
        self.raw_df = pd.read_csv(self.raw_csv, keep_default_na=False)

    def test_dirty_synthetic_edge_cases(self) -> None:
        """Verify handling of duplicates, currency strings, nulls, '?', negative umbrella, and bad dates."""
        base = self.raw_df.head(5).copy()

        # Inject dirty types & whitespace on row 0 (cast numeric col to object to simulate dirty CSV)
        base["policy_annual_premium"] = base["policy_annual_premium"].astype(object)
        base.loc[0, "policy_annual_premium"] = " $1,406.91 "
        base.loc[0, "collision_type"] = "?"
        base.loc[0, "incident_type"] = "Parked Car"
        base.loc[0, "authorities_contacted"] = "None"
        base.loc[0, "umbrella_limit"] = -2000000

        # Row 1: exact duplicate of row 2
        dup_exact = base.iloc[[2]].copy()
        # Row 2 extra: duplicate policy_number with different incident_date
        dup_key = base.iloc[[3]].copy()
        dup_key["incident_date"] = "2015-02-15"
        # Row 3 extra: incident before policy bind date
        bad_date = base.iloc[[4]].copy()
        bad_date["policy_number"] = 9999991
        bad_date["policy_bind_date"] = "2015-03-01"
        bad_date["incident_date"] = "2015-02-01"

        dirty = pd.concat([base, dup_exact, dup_key, bad_date], ignore_index=True)
        cleaned, quarantine, audit = clean_claims_dataframe(dirty)

        self.assertEqual(audit.raw_row_count, len(dirty))
        self.assertEqual(len(cleaned) + len(quarantine), len(dirty))
        self.assertEqual(audit.exact_duplicates_quarantined, 1)
        self.assertEqual(audit.duplicate_policy_numbers_quarantined, 1)
        self.assertGreaterEqual(audit.date_logic_violations_quarantined, 1)
        self.assertEqual(audit.negative_umbrella_corrected, 1)

        row0 = cleaned.loc[cleaned["raw_row_id"] == 1].iloc[0]
        self.assertAlmostEqual(float(row0["policy_annual_premium"]), 1406.91, places=2)
        self.assertEqual(row0["collision_type"], "Not Applicable")
        self.assertEqual(row0["authorities_contacted"], "No Authority")
        self.assertEqual(int(row0["umbrella_limit"]), 0)
        self.assertIn("CORRECTED_NEGATIVE_UMBRELLA", row0["outlier_flags"])

    def test_real_dataset_end_to_end_reconciliation(self) -> None:
        """Verify full real-dataset pipeline: cleaning, SQLite load, SQL checks, and Excel workbook."""
        cleaned_df, quarantine_df, audit = clean_claims_dataframe(self.raw_df)

        self.assertEqual(audit.raw_row_count, 1000)
        self.assertEqual(audit.cleaned_row_count, 999)
        self.assertEqual(audit.quarantine_row_count, 1)
        self.assertEqual(audit.negative_umbrella_corrected, 1)
        self.assertEqual(quarantine_df.iloc[0]["quarantine_reason"], "INCIDENT_BEFORE_BIND_DATE")

        # Verify conservation of dollars to the cent
        self.assertAlmostEqual(
            audit.raw_total_premium,
            audit.cleaned_total_premium + audit.quarantine_total_premium,
            places=2,
        )
        self.assertAlmostEqual(
            audit.raw_total_claim,
            audit.cleaned_total_claim + audit.quarantine_total_claim,
            places=2,
        )

        # Load into SQLite and run SQL reconciliation + validation checklist
        db_path = PROJECT_ROOT / "data" / "db" / "test_insurance_claims.db"
        xlsx_path = PROJECT_ROOT / "reports" / "test_reconciliation.xlsx"
        try:
            load_tables_to_sqlite(
                db_path,
                PROJECT_ROOT / "sql" / "01_schema.sql",
                self.raw_csv,
                cleaned_df,
                quarantine_df,
            )
            results = run_sql_reconciliation(
                db_path,
                PROJECT_ROOT / "sql" / "02_reconciliation.sql",
                PROJECT_ROOT / "sql" / "03_validation_checklist.sql",
            )

            overall = results["overall_reconciliation"]
            self.assertTrue((overall["variance"].abs() < 0.01).all())

            checklist = results["validation_checklist"]
            self.assertEqual(len(checklist), 10)
            self.assertTrue((checklist["status"] == "PASS").all())

            with closing(sqlite3.connect(db_path)) as conn:
                run_status = conn.execute(
                    "SELECT overall_status FROM reconciliation_runs ORDER BY run_id DESC LIMIT 1"
                ).fetchone()[0]
                self.assertEqual(run_status, "PASS")

            generate_excel_report(xlsx_path, audit, results, cleaned_df, quarantine_df)
            self.assertTrue(xlsx_path.exists())

            wb = openpyxl.load_workbook(xlsx_path)
            self.assertEqual(
                wb.sheetnames,
                [
                    "Executive_Summary",
                    "Validation_Checklist",
                    "SQL_Reconciliation",
                    "Exceptions_&_Outliers",
                    "Cleaned_Claims",
                ],
            )
            self.assertEqual(wb["Executive_Summary"]["E6"].value, "=C6+D6")
            self.assertEqual(wb["Cleaned_Claims"].max_row, 1000)  # 1 header + 999 cleaned rows
        finally:
            if db_path.exists():
                db_path.unlink()
            if xlsx_path.exists():
                xlsx_path.unlink()


if __name__ == "__main__":
    unittest.main()
