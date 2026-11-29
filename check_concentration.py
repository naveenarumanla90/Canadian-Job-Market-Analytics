from pathlib import Path

import duckdb

database_file = Path(__file__).parent / "data" / "job_market.duckdb"

if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

with duckdb.connect(str(database_file), read_only=True) as con:

    print("=== 21222 ANNUAL SALARY PATTERN (clean rows) ===")
    print(con.execute("""
        SELECT
            COUNT(*) AS annual_postings,
            COUNT(*) FILTER (
                WHERE salary_minimum = salary_maximum
            ) AS single_value_salary,
            COUNT(*) FILTER (
                WHERE salary_minimum = 93643
            ) AS exactly_93643,
            COUNT(DISTINCT salary_minimum) AS distinct_minimums
        FROM clean_job_postings
        WHERE noc21_code = '21222'
          AND salary_per = 'Year'
          AND salary_quality_flag IS NULL
    """).df().to_string(index=False))

    print("\n=== 21222 MOST REPEATED POSTING PATTERNS ===")
    print(con.execute("""
        SELECT
            job_title,
            city,
            province,
            salary_per,
            salary_minimum,
            salary_maximum,
            external_indicator,
            COUNT(*) AS postings
        FROM clean_job_postings
        WHERE noc21_code = '21222'
        GROUP BY ALL
        HAVING COUNT(*) >= 5
        ORDER BY postings DESC
        LIMIT 15
    """).df().to_string(index=False))

    print("\n=== 21222 POSTINGS BY DAY (top 10 days) ===")
    print(con.execute("""
        SELECT
            first_posting_date,
            COUNT(*) AS postings
        FROM clean_job_postings
        WHERE noc21_code = '21222'
        GROUP BY 1
        ORDER BY postings DESC
        LIMIT 10
    """).df().to_string(index=False))