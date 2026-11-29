from pathlib import Path

import duckdb

database_file = Path(__file__).parent / "data" / "job_market.duckdb"

if not database_file.exists():
    raise FileNotFoundError(f"Database not found: {database_file}")

with duckdb.connect(str(database_file), read_only=True) as con:

    print("=== DAILY SHARE: ALL POSTINGS vs 21222 (top days) ===")
    print(con.execute("""
        WITH daily AS (
            SELECT
                first_posting_date,
                COUNT(*) AS all_postings,
                COUNT(*) FILTER (WHERE noc21_code = '21222')
                    AS it_postings
            FROM clean_job_postings
            GROUP BY 1
        )
        SELECT
            first_posting_date,
            all_postings,
            ROUND(100.0 * all_postings / SUM(all_postings) OVER (), 1)
                AS pct_of_all,
            it_postings,
            ROUND(100.0 * it_postings / SUM(it_postings) OVER (), 1)
                AS pct_of_21222
        FROM daily
        ORDER BY it_postings DESC
        LIMIT 10
    """).df().to_string(index=False))

    print("\n=== 21222 ON OCT 30-31 vs REST OF MONTH ===")
    print(con.execute("""
        SELECT
            CASE WHEN first_posting_date >= DATE '2026-10-30'
                 THEN 'Oct 30-31' ELSE 'Oct 1-29' END AS period,
            external_indicator,
            COALESCE(salary_per, '(missing)') AS salary_per,
            COUNT(*) AS postings
        FROM clean_job_postings
        WHERE noc21_code = '21222'
        GROUP BY ALL
        ORDER BY period, postings DESC
    """).df().to_string(index=False))

    print("\n=== 21222 TOP TITLES AND CITIES ON OCT 30-31 ===")
    print(con.execute("""
        SELECT job_title, city, province, salary_per, COUNT(*) AS postings
        FROM clean_job_postings
        WHERE noc21_code = '21222'
          AND first_posting_date >= DATE '2026-10-30'
        GROUP BY ALL
        ORDER BY postings DESC
        LIMIT 10
    """).df().to_string(index=False))

    print("\n=== 21222 UNROUNDED ANNUAL MEDIAN (clean rows) ===")
    print(con.execute("""
        SELECT
            MEDIAN(salary_minimum) AS exact_median_minimum,
            COUNT(*) FILTER (
                WHERE ROUND(salary_minimum, 0) = 93643
            ) AS rows_rounding_to_93643
        FROM clean_job_postings
        WHERE noc21_code = '21222'
          AND salary_per = 'Year'
          AND salary_quality_flag IS NULL
    """).df().to_string(index=False))