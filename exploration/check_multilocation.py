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

    print("=== THE 93,642.55 BATCH ===")
    print(con.execute("""
        SELECT
            COUNT(*) AS rows,
            COUNT(DISTINCT city) AS distinct_cities,
            COUNT(DISTINCT province) AS distinct_provinces,
            COUNT(DISTINCT job_title) AS distinct_titles,
            COUNT(DISTINCT first_posting_date) AS distinct_dates,
            MIN(salary_maximum) AS min_salary_max,
            MAX(salary_maximum) AS max_salary_max,
            STRING_AGG(DISTINCT job_title, ' | ') AS titles
        FROM clean_job_postings
        WHERE noc21_code = '21222'
          AND salary_per = 'Year'
          AND ROUND(salary_minimum, 2) = 93642.55
    """).df().to_string(index=False))

    print("\n=== 21222 ANNUAL MEDIAN: SENSITIVITY ===")
    print(con.execute("""
        WITH clean_annual AS (
            SELECT *,
                   ROUND(salary_minimum, 2) = 93642.55 AS in_batch
            FROM clean_job_postings
            WHERE noc21_code = '21222'
              AND salary_per = 'Year'
              AND salary_quality_flag IS NULL
        )
        SELECT 'All location rows' AS version,
               COUNT(*) AS rows,
               ROUND(MEDIAN((salary_minimum + salary_maximum) / 2), 0)
                   AS median_midpoint
        FROM clean_annual
        UNION ALL
        SELECT 'Excluding batch', COUNT(*),
               ROUND(MEDIAN((salary_minimum + salary_maximum) / 2), 0)
        FROM clean_annual WHERE NOT in_batch
        UNION ALL
        SELECT 'Batch counted once',
               COUNT(*),
               ROUND(MEDIAN(midpoint), 0)
        FROM (
            SELECT DISTINCT job_title, salary_minimum, salary_maximum,
                   first_posting_date,
                   (salary_minimum + salary_maximum) / 2 AS midpoint
            FROM clean_annual
        )
    """).df().to_string(index=False))

    print("\n=== LOCATION ROWS vs ESTIMATED DISTINCT ADS ===")
    print(con.execute(f"""
        WITH scoped AS (
            SELECT *,
                   CASE WHEN noc21_code IN ({codes_sql})
                        THEN 'Analytics roles' ELSE 'All other roles'
                   END AS segment
            FROM clean_job_postings
        )
        SELECT
            segment,
            COUNT(*) AS location_rows,
            COUNT(DISTINCT (
                job_title, noc21_code, salary_per,
                salary_minimum, salary_maximum, first_posting_date
            )) AS est_distinct_ads,
            ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT (
                job_title, noc21_code, salary_per,
                salary_minimum, salary_maximum, first_posting_date
            )), 2) AS rows_per_ad
        FROM scoped
        GROUP BY ROLLUP (segment)
        ORDER BY segment NULLS LAST
    """).df().to_string(index=False))

    print("\n=== ANALYTICS OCCUPATIONS: ROWS vs EST. DISTINCT ADS ===")
    print(con.execute(f"""
        SELECT
            noc21_code_name,
            COUNT(*) AS location_rows,
            COUNT(DISTINCT (
                job_title, salary_per, salary_minimum,
                salary_maximum, first_posting_date
            )) AS est_distinct_ads
        FROM clean_job_postings
        WHERE noc21_code IN ({codes_sql})
        GROUP BY 1
        ORDER BY location_rows DESC
    """).df().to_string(index=False))