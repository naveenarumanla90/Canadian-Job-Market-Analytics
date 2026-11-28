from pathlib import Path

import duckdb

database_file = (
    Path(__file__).parent / "data" / "job_market.duckdb"
)

# Fail clearly rather than accidentally creating an empty database.
if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

with duckdb.connect(str(database_file), read_only=True) as connection:

    print("=== SOURCE SALARY MISSING-VALUE MARKERS ===")

    markers = connection.execute("""
        SELECT
            "Salary Per",
            "Salary Minimum",
            "Salary Maximum",
            COUNT(*) AS row_count
        FROM raw_job_postings
        WHERE
            UPPER(TRIM("Salary Per")) IN ('', 'NA')
            OR UPPER(TRIM("Salary Minimum")) IN ('', 'NA')
            OR UPPER(TRIM("Salary Maximum")) IN ('', 'NA')
        GROUP BY 1, 2, 3
        ORDER BY row_count DESC
        LIMIT 15
    """).df()

    print(markers.to_string(index=False))

    print("\n=== HOURLY AND ANNUAL SALARY EXTREMES ===")

    extremes = connection.execute("""
        WITH parsed AS (
            SELECT
                "WIC Job Location Snapshot ID" AS snapshot_id,
                "Job Title" AS job_title,
                "Province/Territory" AS province,
                TRIM("Salary Per") AS pay_period,
                TRY_CAST(
                    TRIM("Salary Minimum") AS DOUBLE
                ) AS salary_minimum,
                TRY_CAST(
                    TRIM("Salary Maximum") AS DOUBLE
                ) AS salary_maximum,
                "External Indicator" AS external_indicator
            FROM raw_job_postings
            WHERE TRIM("Salary Per") IN ('Hour', 'Year')
        ),
        ranked AS (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY pay_period
                    ORDER BY
                        salary_minimum ASC NULLS LAST,
                        snapshot_id
                ) AS lowest_minimum_rank,
                ROW_NUMBER() OVER (
                    PARTITION BY pay_period
                    ORDER BY
                        salary_maximum DESC NULLS LAST,
                        snapshot_id
                ) AS highest_maximum_rank
            FROM parsed
        )
        SELECT
            snapshot_id,
            job_title,
            province,
            pay_period,
            salary_minimum,
            salary_maximum,
            external_indicator
        FROM ranked
        WHERE
            lowest_minimum_rank <= 3
            OR highest_maximum_rank <= 3
        ORDER BY pay_period, salary_minimum
    """).df()

    print(extremes.to_string(index=False))