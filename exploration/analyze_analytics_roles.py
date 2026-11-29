from pathlib import Path

import duckdb

database_file = Path(__file__).parent / "data" / "job_market.duckdb"

if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

ANALYTICS_NOC_CODES = (
    "21211", "21223", "21222", "21221", "11101",
    "41402", "41401", "21210", "12113",
)
codes_sql = ", ".join(f"'{c}'" for c in ANALYTICS_NOC_CODES)

with duckdb.connect(str(database_file), read_only=True) as con:

    print("=== ANALYTICS ROLES: VOLUME BY OCCUPATION ===")
    print(con.execute(f"""
        SELECT
            noc21_code,
            noc21_code_name,
            COUNT(*) AS postings,
            SUM(vacancy_count) AS vacancies,
            COUNT(*) FILTER (WHERE salary_per = 'Year') AS annual_pay_rows,
            COUNT(*) FILTER (WHERE salary_per = 'Hour') AS hourly_pay_rows
        FROM clean_job_postings
        WHERE noc21_code IN ({codes_sql})
        GROUP BY 1, 2
        ORDER BY postings DESC
    """).df().to_string(index=False))

    print("\n=== ANALYTICS ROLES: POSTINGS BY PROVINCE ===")
    print(con.execute(f"""
        SELECT
            province,
            COUNT(*) AS postings,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)
                AS pct_of_analytics_postings
        FROM clean_job_postings
        WHERE noc21_code IN ({codes_sql})
        GROUP BY province
        ORDER BY postings DESC
    """).df().to_string(index=False))

    print("\n=== ANALYTICS ROLES: ADVERTISED ANNUAL PAY (clean rows) ===")
    print(con.execute(f"""
        SELECT
            noc21_code_name,
            COUNT(*) AS postings,
            ROUND(MEDIAN(salary_minimum), 0) AS median_minimum,
            ROUND(MEDIAN(salary_maximum), 0) AS median_maximum,
            ROUND(MEDIAN((salary_minimum + salary_maximum) / 2), 0)
                AS median_midpoint
        FROM clean_job_postings
        WHERE noc21_code IN ({codes_sql})
          AND salary_per = 'Year'
          AND salary_quality_flag IS NULL
        GROUP BY 1
        ORDER BY postings DESC
    """).df().to_string(index=False))

    print("\n=== ANALYTICS ROLES: EDUCATION / EXPERIENCE "
          "(External Indicator = 0 only) ===")
    print(con.execute(f"""
        SELECT
            experience_level,
            COUNT(*) AS postings
        FROM clean_job_postings
        WHERE noc21_code IN ({codes_sql})
          AND external_indicator = '0'
        GROUP BY 1
        ORDER BY postings DESC
    """).df().to_string(index=False))