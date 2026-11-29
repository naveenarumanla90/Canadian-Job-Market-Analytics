from pathlib import Path
import duckdb

database_file = Path(__file__).parent / "data" / "job_market.duckdb"

if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

with duckdb.connect(str(database_file)) as connection:

    connection.execute("""
        CREATE OR REPLACE TABLE clean_job_postings AS

        WITH parsed AS (
            SELECT
                "WIC Job Location Snapshot ID"   AS snapshot_id,
                TRIM("Job Title")                AS job_title,
                TRIM("NOC21 Code")               AS noc21_code,
                TRIM("NOC21 Code Name")          AS noc21_code_name,
                TRIM("Province/Territory")       AS province,
                TRIM("City")                     AS city,
                TRIM("Employment Type")          AS employment_type,
                TRIM("Employment Term")          AS employment_term,
                TRIM("External Indicator")       AS external_indicator,
                TRIM("NAICS")                    AS naics,
                TRIM("Education LOS")            AS education_los,
                TRIM("Experience Level")         AS experience_level,

                -- Parse posting date
                TRY_CAST(
                    TRIM("First Posting Date") AS DATE
                )                                AS first_posting_date,

                -- Parse vacancies
                TRY_CAST(
                    TRIM("Vacancy Count") AS INTEGER
                )                                AS vacancy_count,

                -- Salary fields: convert NA marker to NULL
                NULLIF(TRIM("Salary Per"), 'NA') AS salary_per,

                TRY_CAST(
                    NULLIF(TRIM("Salary Minimum"), 'NA') AS DOUBLE
                )                                AS salary_minimum,

                TRY_CAST(
                    NULLIF(TRIM("Salary Maximum"), 'NA') AS DOUBLE
                )                                AS salary_maximum

            FROM raw_job_postings
        ),

        flagged AS (
            SELECT
                *,

                -- Hourly salary quality flag
                CASE
                    WHEN salary_per = 'Hour' AND salary_minimum < 15.0
                        THEN 'hourly_below_min_wage'
                    WHEN salary_per = 'Hour' AND salary_maximum > 10000.0
                        THEN 'hourly_implausibly_high'
                    WHEN salary_per = 'Year' AND salary_minimum < 1000.0
                        THEN 'annual_below_plausible'
                    WHEN salary_per = 'Year' AND salary_maximum > 2000000.0
                        THEN 'annual_implausibly_high'
                    ELSE NULL
                END AS salary_quality_flag

            FROM parsed
        )

        SELECT * FROM flagged
    """)

    print("=== CLEAN LAYER SUMMARY ===")
    summary = connection.execute("""
        SELECT
            COUNT(*)                                          AS total_rows,
            COUNT(salary_quality_flag)                        AS flagged_salary_rows,
            COUNT(*) FILTER (WHERE salary_per = 'Hour'
                AND salary_quality_flag IS NULL)             AS clean_hourly_rows,
            COUNT(*) FILTER (WHERE salary_per = 'Year'
                AND salary_quality_flag IS NULL)             AS clean_annual_rows,
            COUNT(*) FILTER (WHERE salary_per IS NULL)       AS missing_pay_period_rows
        FROM clean_job_postings
    """).df()
    print(summary.to_string(index=False))

    print("\n=== FLAGGED RECORDS BREAKDOWN ===")
    flags = connection.execute("""
        SELECT
            salary_quality_flag,
            salary_per,
            COUNT(*)           AS row_count,
            MIN(salary_minimum) AS min_of_minimum,
            MAX(salary_maximum) AS max_of_maximum
        FROM clean_job_postings
        WHERE salary_quality_flag IS NOT NULL
        GROUP BY 1, 2
        ORDER BY row_count DESC
    """).df()
    print(flags.to_string(index=False))

print("Clean layer built successfully.")