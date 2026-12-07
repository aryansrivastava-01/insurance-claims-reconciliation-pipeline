"""Data cleaning, standardization, outlier detection, and quarantine pipeline."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


MISSING_TOKENS = {"", "?", "na", "n/a", "null", "none", "nan", "unknown", "-"}

COLUMN_RENAME_MAP = {
    "policy_deductable": "policy_deductible",
    "capital-gains": "capital_gains",
    "capital-loss": "capital_loss",
}

NUMERIC_INT_COLS = [
    "months_as_customer",
    "age",
    "policy_deductible",
    "umbrella_limit",
    "capital_gains",
    "capital_loss",
    "incident_hour_of_the_day",
    "number_of_vehicles_involved",
    "bodily_injuries",
    "witnesses",
    "total_claim_amount",
    "injury_claim",
    "property_claim",
    "vehicle_claim",
    "auto_year",
]

NUMERIC_FLOAT_COLS = ["policy_annual_premium"]

STRING_ID_COLS = ["policy_number", "insured_zip"]

DATE_COLS = ["policy_bind_date", "incident_date"]


@dataclass
class CleaningAuditSummary:
    raw_row_count: int
    cleaned_row_count: int
    quarantine_row_count: int
    exact_duplicates_quarantined: int
    duplicate_policy_numbers_quarantined: int
    date_logic_violations_quarantined: int
    invalid_numeric_quarantined: int
    placeholders_replaced: dict[str, int]
    nulls_imputed: dict[str, int]
    negative_umbrella_corrected: int
    iqr_outlier_counts: dict[str, int]
    raw_total_premium: float
    cleaned_total_premium: float
    quarantine_total_premium: float
    raw_total_claim: float
    cleaned_total_claim: float
    quarantine_total_claim: float


def _parse_numeric_series(series: pd.Series) -> pd.Series:
    """Coerce numeric strings (handling $, commas, and whitespace) into numbers."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = (
        series.astype(str)
        .str.strip()
        .str.replace(r"[$,\s]", "", regex=True)
        .replace({"": np.nan, "?": np.nan, "NA": np.nan, "N/A": np.nan, "null": np.nan, "None": np.nan})
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Trim whitespace and collapse internal extra spaces on text values."""
    return series.astype(str).str.strip().str.replace(r"\s+", " ", regex=True)


def _compute_iqr_bounds(series: pd.Series, multiplier: float = 1.5) -> tuple[float, float]:
    """Return (lower_bound, upper_bound) using Tukey's IQR fence."""
    q1 = float(series.quantile(0.25))
    q3 = float(series.quantile(0.75))
    iqr = q3 - q1
    return q1 - multiplier * iqr, q3 + multiplier * iqr


def clean_claims_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, CleaningAuditSummary]:
    """Clean raw auto insurance claims data and split valid vs quarantined records.

    Guarantees conservation across partitions:
        len(raw_df) == len(cleaned_df) + len(quarantine_df)
    and exact financial tie-out for parseable records.
    """
    df = raw_df.reset_index(drop=True).copy()
    raw_row_count = len(df)

    # Preserve 1-based source row id for full lineage in SQLite reconciliation
    df["raw_row_id"] = np.arange(1, raw_row_count + 1, dtype=int)

    # 1. Standardize column names
    df.columns = [re.sub(r"\s+", "_", col.strip()) for col in df.columns]
    df = df.rename(columns=COLUMN_RENAME_MAP)

    # 2. Trim string columns and normalize placeholders
    for col in df.columns:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            df[col] = _clean_text_series(df[col])

    placeholders_replaced: dict[str, int] = {}
    nulls_imputed: dict[str, int] = {}

    # Standardize ID / ZIP columns as clean strings
    for id_col in STRING_ID_COLS:
        if id_col in df.columns:
            df[id_col] = (
                df[id_col]
                .astype(str)
                .str.strip()
                .str.replace(r"\.0$", "", regex=True)
            )
            if id_col == "insured_zip":
                df[id_col] = df[id_col].str.zfill(5)

    # 3. Coerce numeric types safely (handles currency formatting, commas, whitespace)
    for col in NUMERIC_FLOAT_COLS:
        df[col] = _parse_numeric_series(df[col]).round(2)

    for col in NUMERIC_INT_COLS:
        df[col] = _parse_numeric_series(df[col])

    raw_total_premium = round(float(df["policy_annual_premium"].fillna(0).sum()), 2)
    raw_total_claim = round(float(df["total_claim_amount"].fillna(0).sum()), 2)

    # 4. Parse dates to datetime and normalized ISO strings
    for date_col in DATE_COLS:
        parsed_dt = pd.to_datetime(df[date_col], errors="coerce", format="mixed")
        df[f"{date_col}_dt"] = parsed_dt
        df[date_col] = parsed_dt.dt.strftime("%Y-%m-%d")

    # 5. Handle placeholders and nulls in categorical columns with domain semantics
    # collision_type: '?' on non-collision incidents -> 'Not Applicable', else 'Unknown'
    q_collision = df["collision_type"].str.lower().isin(MISSING_TOKENS)
    placeholders_replaced["collision_type"] = int(q_collision.sum())
    non_collision_mask = df["incident_type"].isin(["Vehicle Theft", "Parked Car"])
    df.loc[q_collision & non_collision_mask, "collision_type"] = "Not Applicable"
    df.loc[q_collision & ~non_collision_mask, "collision_type"] = "Unknown"

    # authorities_contacted: 'None' / empty -> 'No Authority' (avoids NA-token re-parsing)
    auth_missing = df["authorities_contacted"].str.lower().isin(MISSING_TOKENS)
    nulls_imputed["authorities_contacted"] = int(auth_missing.sum())
    df.loc[auth_missing, "authorities_contacted"] = "No Authority"

    # property_damage & police_report_available: '?' -> 'UNKNOWN', normalize YES/NO
    for flag_col in ["property_damage", "police_report_available"]:
        missing_mask = df[flag_col].str.lower().isin(MISSING_TOKENS)
        placeholders_replaced[flag_col] = int(missing_mask.sum())
        df[flag_col] = df[flag_col].str.upper()
        df.loc[missing_mask, flag_col] = "UNKNOWN"

    # Normalize fraud_reported ('Y'/'N') and add integer boolean is_fraud
    df["fraud_reported"] = df["fraud_reported"].str.upper()
    df["is_fraud"] = df["fraud_reported"].map({"Y": 1, "N": 0}).fillna(0).astype(int)

    # Impute remaining non-critical numeric nulls (if any) with median
    critical_numeric_cols = [
        "policy_annual_premium",
        "total_claim_amount",
        "injury_claim",
        "property_claim",
        "vehicle_claim",
    ]
    for col in NUMERIC_INT_COLS:
        if col not in critical_numeric_cols and df[col].isna().any():
            n_null = int(df[col].isna().sum())
            nulls_imputed[col] = n_null
            df[col] = df[col].fillna(df[col].median())

    # 6. Identify Quarantine Rules (so every raw row is accounted for in SQL reconciliation)
    quarantine_reasons: list[list[str]] = [[] for _ in range(len(df))]

    # 6a. Missing critical identifiers or unparseable dates/financials
    invalid_num_mask = df[critical_numeric_cols].isna().any(axis=1)
    invalid_date_mask = df["policy_bind_date_dt"].isna() | df["incident_date_dt"].isna()
    invalid_key_mask = df["policy_number"].isin(["", "nan", "None"])

    # 6b. Exact duplicate rows (excluding raw_row_id)
    feature_cols = [c for c in df.columns if c not in {"raw_row_id", "policy_bind_date_dt", "incident_date_dt"}]
    exact_dup_mask = df.duplicated(subset=feature_cols, keep="first")

    # 6c. Duplicate policy_number (when not already exact duplicate)
    policy_dup_mask = (~exact_dup_mask) & df.duplicated(subset=["policy_number"], keep="first")

    # 6d. Date logic violations: incident before policy bind date, or auto_year > incident_year
    date_order_violation = (~invalid_date_mask) & (df["incident_date_dt"] < df["policy_bind_date_dt"])
    auto_year_violation = (~invalid_date_mask) & (df["auto_year"] > df["incident_date_dt"].dt.year)
    date_logic_mask = date_order_violation | auto_year_violation

    # 6e. Claim math mismatch or negative core financials
    negative_financial_mask = (
        (df["policy_annual_premium"] <= 0)
        | (df["total_claim_amount"] < 0)
        | (df["injury_claim"] < 0)
        | (df["property_claim"] < 0)
        | (df["vehicle_claim"] < 0)
    )
    claim_sum_mismatch = (
        df["total_claim_amount"] != (df["injury_claim"] + df["property_claim"] + df["vehicle_claim"])
    )

    for idx in range(len(df)):
        if invalid_key_mask.iloc[idx]:
            quarantine_reasons[idx].append("MISSING_POLICY_NUMBER")
        if invalid_num_mask.iloc[idx]:
            quarantine_reasons[idx].append("INVALID_FINANCIAL_VALUE")
        if invalid_date_mask.iloc[idx]:
            quarantine_reasons[idx].append("INVALID_DATE_FORMAT")
        if exact_dup_mask.iloc[idx]:
            quarantine_reasons[idx].append("EXACT_DUPLICATE_ROW")
        if policy_dup_mask.iloc[idx]:
            quarantine_reasons[idx].append("DUPLICATE_POLICY_NUMBER")
        if date_order_violation.iloc[idx]:
            quarantine_reasons[idx].append("INCIDENT_BEFORE_BIND_DATE")
        if auto_year_violation.iloc[idx]:
            quarantine_reasons[idx].append("AUTO_YEAR_AFTER_INCIDENT")
        if negative_financial_mask.iloc[idx]:
            quarantine_reasons[idx].append("NEGATIVE_OR_ZERO_FINANCIAL")
        if claim_sum_mismatch.iloc[idx]:
            quarantine_reasons[idx].append("CLAIM_COMPONENT_MISMATCH")

    df["quarantine_reason"] = [";".join(r) for r in quarantine_reasons]
    is_quarantined = df["quarantine_reason"] != ""

    # 7. Outlier handling on valid records (and track corrections)
    # 7a. Negative umbrella_limit is domain-invalid -> clamp to 0 and log correction
    neg_umbrella_mask = (~is_quarantined) & (df["umbrella_limit"] < 0)
    negative_umbrella_corrected = int(neg_umbrella_mask.sum())
    df["umbrella_limit_raw"] = df["umbrella_limit"]
    df.loc[neg_umbrella_mask, "umbrella_limit"] = 0

    # 7b. Statistical IQR outlier detection (flag without altering reconciled dollar amounts)
    iqr_cols = ["policy_annual_premium", "total_claim_amount", "property_claim", "injury_claim", "vehicle_claim"]
    iqr_outlier_counts: dict[str, int] = {}
    outlier_flag_lists: list[list[str]] = [[] for _ in range(len(df))]

    valid_idx = df.index[~is_quarantined]
    for idx in df.index[neg_umbrella_mask]:
        outlier_flag_lists[idx].append("CORRECTED_NEGATIVE_UMBRELLA")

    for col in iqr_cols:
        lo, hi = _compute_iqr_bounds(df.loc[valid_idx, col])
        out_mask = (~is_quarantined) & ((df[col] < lo) | (df[col] > hi))
        iqr_outlier_counts[col] = int(out_mask.sum())
        for idx in df.index[out_mask]:
            outlier_flag_lists[idx].append(f"IQR_OUTLIER_{col.upper()}")

    df["outlier_flags"] = [";".join(flags) if flags else "NONE" for flags in outlier_flag_lists]
    df["is_outlier"] = (df["outlier_flags"] != "NONE").astype(int)

    # Derived tenure / date-diff validation metric (days between bind and incident)
    df["days_bind_to_incident"] = (df["incident_date_dt"] - df["policy_bind_date_dt"]).dt.days

    # Cast integer columns cleanly where non-null
    for col in NUMERIC_INT_COLS + ["umbrella_limit_raw"]:
        if not df[col].isna().any():
            df[col] = df[col].astype(int)

    # Drop temporary datetime helper columns
    df = df.drop(columns=["policy_bind_date_dt", "incident_date_dt"])

    cleaned_df = df.loc[~is_quarantined].drop(columns=["quarantine_reason"]).reset_index(drop=True)
    quarantine_df = df.loc[is_quarantined].reset_index(drop=True)

    cleaned_total_premium = round(float(cleaned_df["policy_annual_premium"].sum()), 2)
    quarantine_total_premium = round(float(quarantine_df["policy_annual_premium"].fillna(0).sum()), 2)
    cleaned_total_claim = round(float(cleaned_df["total_claim_amount"].sum()), 2)
    quarantine_total_claim = round(float(quarantine_df["total_claim_amount"].fillna(0).sum()), 2)

    audit = CleaningAuditSummary(
        raw_row_count=raw_row_count,
        cleaned_row_count=len(cleaned_df),
        quarantine_row_count=len(quarantine_df),
        exact_duplicates_quarantined=int(exact_dup_mask.sum()),
        duplicate_policy_numbers_quarantined=int(policy_dup_mask.sum()),
        date_logic_violations_quarantined=int(date_logic_mask.sum()),
        invalid_numeric_quarantined=int((invalid_num_mask | invalid_date_mask | invalid_key_mask).sum()),
        placeholders_replaced=placeholders_replaced,
        nulls_imputed=nulls_imputed,
        negative_umbrella_corrected=negative_umbrella_corrected,
        iqr_outlier_counts=iqr_outlier_counts,
        raw_total_premium=raw_total_premium,
        cleaned_total_premium=cleaned_total_premium,
        quarantine_total_premium=quarantine_total_premium,
        raw_total_claim=raw_total_claim,
        cleaned_total_claim=cleaned_total_claim,
        quarantine_total_claim=quarantine_total_claim,
    )
    return cleaned_df, quarantine_df, audit


def run_cleaning(
    raw_csv_path: str | Path,
    cleaned_csv_path: str | Path,
    quarantine_csv_path: str | Path,
    audit_json_path: str | Path,
) -> tuple[pd.DataFrame, pd.DataFrame, CleaningAuditSummary]:
    """Load raw CSV, run cleaning pipeline, and persist outputs + audit JSON."""
    raw_csv_path = Path(raw_csv_path)
    cleaned_csv_path = Path(cleaned_csv_path)
    quarantine_csv_path = Path(quarantine_csv_path)
    audit_json_path = Path(audit_json_path)

    cleaned_csv_path.parent.mkdir(parents=True, exist_ok=True)
    quarantine_csv_path.parent.mkdir(parents=True, exist_ok=True)
    audit_json_path.parent.mkdir(parents=True, exist_ok=True)

    # Read with keep_default_na=False so literal 'None' in authorities_contacted is observed explicitly
    raw_df = pd.read_csv(raw_csv_path, keep_default_na=False)
    cleaned_df, quarantine_df, audit = clean_claims_dataframe(raw_df)

    cleaned_df.to_csv(cleaned_csv_path, index=False)
    quarantine_df.to_csv(quarantine_csv_path, index=False)
    audit_json_path.write_text(json.dumps(asdict(audit), indent=2), encoding="utf-8")

    return cleaned_df, quarantine_df, audit


def audit_to_dict(audit: CleaningAuditSummary) -> dict[str, Any]:
    """Convert CleaningAuditSummary dataclass to dictionary."""
    return asdict(audit)
