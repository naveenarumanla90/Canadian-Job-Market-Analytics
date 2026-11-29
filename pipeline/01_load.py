"""Stage 1 - Load.

Reads the Job Bank CSV (UTF-16, tab-delimited) and stores it unchanged,
as text, in the DuckDB table `raw_job_postings`.
Rerunning replaces the table, so records are never appended twice.
"""
from pathlib import Path

import duckdb
import pandas as pd

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_FOLDER / "data" / "job_postings.csv"
DATABASE_FILE = PROJECT_FOLDER / "data" / "job_market.duckdb"

if not DATA_FILE.exists():
    raise FileNotFoundError(f"Source CSV not found: {DATA_FILE}")

# Keep every value as text (preserves codes like '0110' and literal 'NA').
df = pd.read_csv(
    DATA_FILE,
    encoding="utf-16",
    sep="\t",
    dtype="string",
    keep_default_na=False,
)

with duckdb.connect(str(DATABASE_FILE)) as con:
    con.register("source_data", df)
    con.execute("""
        CREATE OR REPLACE TABLE raw_job_postings AS
        SELECT * FROM source_data
    """)

    check = con.execute("""
        SELECT
            COUNT(*) AS row_count,
            COUNT(DISTINCT "WIC Job Location Snapshot ID") AS distinct_snapshot_ids,
            SUM(TRY_CAST("Vacancy Count" AS BIGINT)) AS reported_vacancies
        FROM raw_job_postings
    """).df()

print("=== STAGE 1: LOAD ===")
print(check.to_string(index=False))
print("Expected for the October 2026 file: 59130 rows, 59130 IDs, 126074 vacancies")
