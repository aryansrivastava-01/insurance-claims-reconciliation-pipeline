"""SQLite loader and SQL reconciliation / validation checklist runner."""

from __future__ import annotations

from contextlib import closing
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


def parse_named_sql_queries(sql_text: str) -> dict[str, str]:
    """Split a SQL file annotated with `-- @name: <query_name>` into a dict."""
    queries: dict[str, str] = {}
    current_name: str | None = None
    buffer: list[str] = []

    for line in sql_text.splitlines():
        match = re.match(r"^\s*--\s*@name:\s*([A-Za-z0-9_]+)\s*$", line)
        if match:
            if current_name and buffer:
                queries[current_name] = "\n".join(buffer).strip()
                buffer = []
            current_name = match.group(1)
        elif current_name is not None:
            buffer.append(line)

    if current_name and buffer:
        queries[current_name] = "\n".join(buffer).strip()

    return queries


def load_tables_to_sqlite(
    db_path: str | Path,
    schema_sql_path: str | Path,
    raw_csv_path: str | Path,
    cleaned_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
) -> None:
    """Create SQLite schema and load raw, cleaned, and quarantined tables."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_sql = Path(schema_sql_path).read_text(encoding="utf-8")

    raw_df = pd.read_csv(raw_csv_path, keep_default_na=False).reset_index(drop=True)
    raw_df.insert(0, "raw_row_id", np.arange(1, len(raw_df) + 1, dtype=int))
    raw_df.columns = [re.sub(r"\s+", "_", col.strip()) for col in raw_df.columns]

    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.executescript(schema_sql)
            raw_df.to_sql("raw_claims", conn, if_exists="append", index=False)
            cleaned_df.to_sql("cleaned_claims", conn, if_exists="append", index=False)
            if not quarantine_df.empty:
                quarantine_df.to_sql("quarantine_claims", conn, if_exists="append", index=False)


def run_sql_reconciliation(
    db_path: str | Path,
    reconciliation_sql_path: str | Path,
    checklist_sql_path: str | Path,
) -> dict[str, pd.DataFrame]:
    """Execute SQL reconciliation and validation checklist queries against SQLite."""
    recon_queries = parse_named_sql_queries(Path(reconciliation_sql_path).read_text(encoding="utf-8"))
    checklist_queries = parse_named_sql_queries(Path(checklist_sql_path).read_text(encoding="utf-8"))

    results: dict[str, pd.DataFrame] = {}
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            for name, query in recon_queries.items():
                results[name] = pd.read_sql_query(query, conn)
            for name, query in checklist_queries.items():
                results[name] = pd.read_sql_query(query, conn)

            checklist_df = results["validation_checklist"]
            all_passed = bool((checklist_df["status"] == "PASS").all())
            counts = conn.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM raw_claims),
                    (SELECT COUNT(*) FROM cleaned_claims),
                    (SELECT COUNT(*) FROM quarantine_claims)
                """
            ).fetchone()
            conn.execute(
                """
                INSERT INTO reconciliation_runs
                    (run_timestamp, raw_count, cleaned_count, quarantine_count, overall_status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    counts[0],
                    counts[1],
                    counts[2],
                    "PASS" if all_passed else "FAIL",
                ),
            )

    return results
