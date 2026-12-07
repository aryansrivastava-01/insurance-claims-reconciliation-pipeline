# Insurance Claims Data Cleaning & Reconciliation Pipeline

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.2%2B-150458?logo=pandas&logoColor=white)
![SQLite](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Excel](https://img.shields.io/badge/Excel-openpyxl-217346?logo=microsoftexcel&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-Passing-2ea44f)

An end-to-end **Python (`pandas`) + SQL (`SQLite`) + Excel (`openpyxl`)** data cleaning, quarantine, and financial reconciliation pipeline built on the public Kaggle **Auto Insurance Claims** dataset (`insurance_claims.csv`, 1,000 records × 39 columns).

---

## Architecture Overview

```text
Raw CSV (1,000 messy rows)
   │
   ▼  [1. Python Cleaning & Standardization — src/clean_claims.py]
   ├──► data/cleaned/cleaned_claims.csv      (999 validated records)
   └──► data/cleaned/quarantine_claims.csv   (1 quarantined record + failure reason)
   │
   ▼  [2. SQLite Load & SQL Audit — src/db_reconcile.py + sql/]
   ├──► Enforces DDL CHECK constraints on cleaned_claims (sql/01_schema.sql)
   ├──► Reconciles Raw = Cleaned + Quarantine by portfolio, state & incident (sql/02_reconciliation.sql)
   └──► Runs 10-point PASS/FAIL validation gate (sql/03_validation_checklist.sql)
   │
   ▼  [3. Business Reporting — src/excel_report.py]
   └──► reports/insurance_claims_reconciliation.xlsx  (5-tab formula-driven Excel workbook)
```

---

## Data Quality Issues Detected & Remediated

Instead of silently dropping invalid records (which breaks financial totals), this pipeline preserves **100% conservation of rows and dollars** (`Raw Total = Cleaned Total + Quarantined Total`):

| Defect Type | Observed in Raw Dataset | Remediation Applied |
| :--- | :--- | :--- |
| **Placeholder Strings (`'?'`)** | `collision_type` (178), `property_damage` (360), `police_report_available` (343) | Mapped `collision_type = '?'` on `Vehicle Theft` (94) & `Parked Car` (84) to `Not Applicable`; mapped missing flags to `UNKNOWN`. |
| **Silent NA-Token Trap (`'None'`)** | `authorities_contacted` (91 literal `'None'` strings) | Read CSV with `keep_default_na=False` so `'None'` is not silently dropped as `NaN`; standardized to `No Authority`. |
| **Schema & Type Inconsistencies** | `policy_deductable`, `capital-gains`, `capital-loss`, integer IDs/ZIPs | Renamed to clean snake_case (`policy_deductible`, `capital_gains`, `capital_loss`); cast `policy_number` & `insured_zip` to strings; parsed ISO dates (`YYYY-MM-DD`); currency-safe numeric coercion. |
| **Invalid Domain Outlier** | Policy `526039` had `umbrella_limit = -1,000,000` | Clamped to `0`, retained original value in `umbrella_limit_raw`, and tagged `CORRECTED_NEGATIVE_UMBRELLA`. |
| **Statistical Outliers (`1.5 × IQR`)** | `policy_annual_premium` (9), `total_claim_amount` (1), `property_claim` (5) | Flagged in `outlier_flags` (`is_outlier = 1`) without altering dollar amounts so financial totals tie out to the cent. |
| **Date Logic Violation** | Policy `794731` (`raw_row_id = 579`): `incident_date` (`2015-02-02`) precedes `policy_bind_date` (`2015-02-22`) | Quarantined in `quarantine_claims` with `quarantine_reason = INCIDENT_BEFORE_BIND_DATE`. |
| **Duplicate Protection** | Verified via synthetic unit tests | Exact duplicate rows and duplicate `policy_number` keys are routed to `quarantine_claims`. |

---

## SQL Reconciliation Results

| Metric | Raw Table | Cleaned Table | Quarantine Table | Variance | Status |
| :--- | ---: | ---: | ---: | ---: | :---: |
| **Record Count** | 1,000 | 999 | 1 | 0 | PASS |
| **Total Annual Premium** | $1,256,406.15 | $1,255,432.65 | $973.50 | $0.00 | PASS |
| **Total Claim Amount** | $52,761,940.00 | $52,710,850.00 | $51,090.00 | $0.00 | PASS |
| **Injury Claim Total** | $7,433,420.00 | $7,425,560.00 | $7,860.00 | $0.00 | PASS |
| **Property Claim Total** | $7,399,570.00 | $7,391,710.00 | $7,860.00 | $0.00 | PASS |
| **Vehicle Claim Total** | $37,928,950.00 | $37,893,580.00 | $35,370.00 | $0.00 | PASS |

Reconciliation is also validated at **`policy_state`** (`IL`, `IN`, `OH`) and **`incident_type`** granularity in [`sql/02_reconciliation.sql`](sql/02_reconciliation.sql).

---

## 10-Point Automated Validation Checklist ([`sql/03_validation_checklist.sql`](sql/03_validation_checklist.sql))

1. **Row Count Conservation**: `raw_claims = cleaned_claims + quarantine_claims` (`1000 = 999 + 1`, variance `0`)
2. **100% Lineage Coverage**: Every `raw_row_id` exists in exactly one downstream table (`0` unmatched, `0` overlap)
3. **Annual Premium Tie-Out**: `$1,256,406.15 = $1,255,432.65 + $973.50` (variance `$0.00`)
4. **Total Claim Tie-Out**: `$52,761,940.00 = $52,710,850.00 + $51,090.00` (variance `$0.00`)
5. **Claim Component Math**: `total_claim_amount = injury_claim + property_claim + vehicle_claim` (`0` mismatches)
6. **Date Logic**: `DATE(incident_date) >= DATE(policy_bind_date)` (`0` violations in `cleaned_claims`)
7. **Vehicle Model Year Logic**: `auto_year <= YEAR(incident_date)` (`0` violations)
8. **Primary Key Uniqueness**: `COUNT(*) = COUNT(DISTINCT policy_number)` (`0` duplicates)
9. **Null & Placeholder Elimination**: `0` `'?'`, empty strings, or `NULL`s across cleaned categorical fields
10. **Domain Bounds**: `umbrella_limit >= 0`, `policy_annual_premium > 0`, `total_claim_amount >= 0` (`0` violations)

---

## Excel Workbook Output ([`reports/insurance_claims_reconciliation.xlsx`](reports/insurance_claims_reconciliation.xlsx))

1. **`Executive_Summary`**: Portfolio tie-out with live Excel formulas (`=C6+D6`, `=B6-E6`), cleaning remediation counts, and validation gate rollup.
2. **`Validation_Checklist`**: All 10 SQL checks with `=COUNTIF(...)` gate summary and conditional `PASS` / `FAIL` styling.
3. **`SQL_Reconciliation`**: State-level and incident-type breakdowns with dynamic `SUM` totals and variance formulas.
4. **`Exceptions_&_Outliers`**: Quarantined record (`794731`), corrected negative umbrella policy (`526039`), and IQR-flagged outliers.
5. **`Cleaned_Claims`**: Full 999 cleaned records with frozen headers, auto-filters, and currency formatting ready for PivotTables.

---

## Project Structure

```text
insurance-claims-pipeline/
├── data/
│   ├── raw/
│   │   └── insurance_claims.csv                           # Public Kaggle Auto Insurance Claims dataset (1,000 rows)
│   ├── cleaned/
│   │   ├── cleaned_claims.csv                             # 999 validated & standardized records
│   │   ├── quarantine_claims.csv                          # Quarantined records with failure reason
│   │   └── cleaning_audit_log.json                        # Machine-readable cleaning & tie-out summary
│   └── db/
│       └── insurance_claims.db                            # SQLite database (raw, cleaned, quarantine, runs)
├── sql/
│   ├── 01_schema.sql                                      # DDL with CHECK constraints on cleaned_claims
│   ├── 02_reconciliation.sql                              # Portfolio, State, and Incident-Type SQL tie-outs
│   └── 03_validation_checklist.sql                        # 10-point automated SQL PASS/FAIL validation gate
├── src/
│   ├── clean_claims.py                                    # Pandas cleaning, normalization, outlier & quarantine logic
│   ├── db_reconcile.py                                    # SQLite loader & SQL reconciliation runner
│   ├── excel_report.py                                    # 5-tab formula-driven Excel workbook generator
│   └── build_study_guide_pdf.py                           # Generates project guide & Data Analyst Q&A PDF
├── reports/
│   ├── insurance_claims_reconciliation.xlsx               # Formatted 5-tab Excel reconciliation report
│   └── Insurance_Claims_Project_Guide_and_Interview_QA.pdf# Project walkthrough & interview Q&A guide
├── tests/
│   └── test_pipeline.py                                   # Unit + end-to-end integration tests
├── run_pipeline.py                                        # Single-command pipeline entrypoint
├── requirements.txt
└── .gitignore
```

---

## Quick Start

### 1. Install Dependencies
```bash
cd insurance-claims-pipeline
python3 -m pip install -r requirements.txt
```

### 2. Run the Full Pipeline
```bash
python3 run_pipeline.py
```

### 3. Run Automated Tests
```bash
python3 -m unittest discover -s tests -v
```

### 4. Inspect SQLite Directly (Optional)
```bash
sqlite3 -header -column data/db/insurance_claims.db < sql/02_reconciliation.sql
sqlite3 -header -column data/db/insurance_claims.db < sql/03_validation_checklist.sql
```
