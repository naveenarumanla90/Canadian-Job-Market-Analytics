from pathlib import Path

import duckdb

database_file = Path(__file__).parent / "data" / "job_market.duckdb"

if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

MIN_POSTINGS = 30  # suppress medians from tiny groups

with duckdb.connect(str(database_file), read_only=True) as con:

    print("=== CHECK: DATE PARSING ===")
    print(con.execute("""
        SELECT
            COUNT(*) AS rows,
            COUNT(first_posting_date) AS parsed_dates,
            MIN(first_posting_date) AS earliest,
            MAX(first_posting_date) AS latest
        FROM clean_job_postings
    """).df().to_string(index=False))

    print("\n=== POSTINGS AND VACANCIES BY PROVINCE ===")
    print(con.execute("""
        SELECT
            province,
            COUNT(*) AS postings,
            SUM(vacancy_count) AS vacancies,
            ROUND(SUM(vacancy_count) * 1.0 / COUNT(*), 2)
                AS vacancies_per_posting
        FROM clean_job_postings
        GROUP BY province
        ORDER BY vacancies DESC
    """).df().to_string(index=False))

    print("\n=== TOP 10 OCCUPATIONS BY VACANCIES ===")
    print(con.execute("""
        SELECT
            COALESCE(noc21_code_name, '(missing)') AS occupation,
            COUNT(*) AS postings,
            SUM(vacancy_count) AS vacancies
        FROM clean_job_postings
        GROUP BY 1
        ORDER BY vacancies DESC
        LIMIT 10
    """).df().to_string(index=False))

    print("\n=== LARGEST SINGLE POSTINGS BY VACANCIES ===")
    print(con.execute("""
        SELECT snapshot_id, job_title, province, vacancy_count
        FROM clean_job_postings
        ORDER BY vacancy_count DESC
        LIMIT 5
    """).df().to_string(index=False))

    print(f"\n=== MEDIAN ADVERTISED HOURLY PAY BY PROVINCE "
          f"(clean rows, >= {MIN_POSTINGS} postings) ===")
    print(con.execute(f"""
        SELECT
            province,
            COUNT(*) AS postings,
            ROUND(MEDIAN((salary_minimum + salary_maximum) / 2), 2)
                AS median_midpoint_hourly
        FROM clean_job_postings
        WHERE salary_per = 'Hour'
          AND salary_quality_flag IS NULL
        GROUP BY province
        HAVING COUNT(*) >= {MIN_POSTINGS}
        ORDER BY median_midpoint_hourly DESC
    """).df().to_string(index=False))