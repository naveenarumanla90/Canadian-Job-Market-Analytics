from pathlib import Path

import duckdb
import pandas as pd

project_folder = Path(__file__).parent
data_file = project_folder / "data" / "job_postings.csv"
database_file = project_folder / "data" / "job_market.duckdb"

# Preserve source values as text, including occupation codes.
# Keep blank fields as text for now; cleaning comes later.
df = pd.read_csv(
    data_file,
    encoding="utf-16",
    sep="\t",
    dtype="string",
    keep_default_na=False,
)

with duckdb.connect(str(database_file)) as connection:
    # Make the DataFrame temporarily available to DuckDB.
    connection.register("source_data", df)

    # Rebuild the raw table so rerunning this script does not
    # append duplicate records.
    connection.execute("""
        CREATE OR REPLACE TABLE raw_job_postings AS
        SELECT *
        FROM source_data
    """)

    print("=== LOAD VALIDATION ===")
    validation = connection.execute("""
        SELECT
            COUNT(*) AS row_count,
            COUNT(
                DISTINCT "WIC Job Location Snapshot ID"
            ) AS distinct_snapshot_ids,
            SUM(
                TRY_CAST("Vacancy Count" AS BIGINT)
            ) AS reported_vacancies
        FROM raw_job_postings
    """).df()
    print(validation.to_string(index=False))

    print("\n=== SALARY COVERAGE BY ORIGINAL PAY PERIOD ===")
    salary_coverage = connection.execute("""
        SELECT
            COALESCE(
                NULLIF(TRIM("Salary Per"), ''),
                '(missing)'
            ) AS pay_period,
            COUNT(*) AS row_count,
            COUNT(
                TRY_CAST(
                    NULLIF(TRIM("Salary Minimum"), '')
                    AS DOUBLE
                )
            ) AS numeric_salary_minimum_count,
            COUNT(
                TRY_CAST(
                    NULLIF(TRIM("Salary Maximum"), '')
                    AS DOUBLE
                )
            ) AS numeric_salary_maximum_count
        FROM raw_job_postings
        GROUP BY 1
        ORDER BY row_count DESC
    """).df()
    print(salary_coverage.to_string(index=False))

print(f"\nDatabase saved: {database_file.name}")