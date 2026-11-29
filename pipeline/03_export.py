"""Stage 3 - Export.

Writes Power BI-ready CSV files to the `exports/` folder:

  fact_location_rows.csv    one row per location row (59,130)
  fact_ads.csv              one row per estimated distinct ad
  dim_occupation.csv        one row per NOC 2021 code (relationship key)
  pay_sensitivity.csv       analytics annual pay: row-level vs ad-level medians
  data_quality_summary.csv  headline quality metrics for the limitations page

The last two files double as tie-out figures: the numbers in Power BI
must match them.
"""
from pathlib import Path

import duckdb

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATABASE_FILE = PROJECT_FOLDER / "data" / "job_market.duckdb"
EXPORT_FOLDER = PROJECT_FOLDER / "exports"

if not DATABASE_FILE.exists():
    raise FileNotFoundError(f"Run 01_load.py and 02_transform.py first.")

EXPORT_FOLDER.mkdir(exist_ok=True)

EXPORTS = {
    "fact_location_rows": """
        SELECT
            snapshot_id,
            ad_signature,
            first_posting_date,
            province,
            city,
            COALESCE(noc21_code, 'UNKNOWN') AS noc21_key,
            job_title,
            employment_type,
            external_indicator,
            experience_level,
            education_los,
            vacancy_count,
            salary_per,
            salary_minimum,
            salary_maximum,
            salary_midpoint,
            salary_quality_flag,
            salary_usable_for_pay,
            location_rows_in_ad,
            is_multilocation_ad,
            is_large_batch
        FROM clean_job_postings
        ORDER BY snapshot_id
    """,
    "fact_ads": """
        SELECT
            ad_signature,
            COALESCE(noc21_code, 'UNKNOWN') AS noc21_key,
            job_title,
            first_posting_date,
            province_label,
            distinct_provinces,
            distinct_cities,
            location_rows,
            is_large_batch,
            vacancies,
            salary_per,
            salary_minimum,
            salary_maximum,
            salary_midpoint,
            salary_quality_flag,
            salary_usable_for_pay
        FROM ad_postings
        ORDER BY ad_signature
    """,
    "dim_occupation": """
        SELECT
            COALESCE(noc21_code, 'UNKNOWN')                    AS noc21_key,
            COALESCE(ANY_VALUE(noc21_code_name), '(missing)')  AS occupation,
            ANY_VALUE(is_analytics_role)                       AS is_analytics_role,
            ANY_VALUE(analytics_scope)                         AS analytics_scope
        FROM clean_job_postings
        GROUP BY 1
        ORDER BY 1
    """,
    "pay_sensitivity": """
        WITH row_level AS (
            SELECT noc21_code,
                   COUNT(*) AS location_rows,
                   MEDIAN(salary_midpoint) AS median_midpoint_rows
            FROM clean_job_postings
            WHERE is_analytics_role AND salary_per = 'Year'
              AND salary_usable_for_pay
            GROUP BY 1
        ),
        ad_level AS (
            SELECT noc21_code,
                   ANY_VALUE(noc21_code_name) AS occupation,
                   ANY_VALUE(analytics_scope) AS analytics_scope,
                   COUNT(*) AS distinct_ads,
                   MEDIAN(salary_midpoint) AS median_midpoint_ads
            FROM ad_postings
            WHERE is_analytics_role AND salary_per = 'Year'
              AND salary_usable_for_pay
            GROUP BY 1
        )
        SELECT
            a.noc21_code AS noc21_key,
            a.occupation,
            a.analytics_scope,
            r.location_rows,
            ROUND(r.median_midpoint_rows, 0) AS median_midpoint_rows,
            a.distinct_ads,
            ROUND(a.median_midpoint_ads, 0) AS median_midpoint_ads,
            ROUND(a.median_midpoint_ads - r.median_midpoint_rows, 0)
                AS difference,
            a.distinct_ads < 30 AS small_sample
        FROM ad_level AS a
        JOIN row_level AS r USING (noc21_code)
        ORDER BY r.location_rows DESC
    """,
    "data_quality_summary": """
        SELECT 'Location rows' AS metric, COUNT(*)::DOUBLE AS value
        FROM clean_job_postings
        UNION ALL SELECT 'Estimated distinct ads', COUNT(*) FROM ad_postings
        UNION ALL SELECT 'Location rows per ad',
            ROUND((SELECT COUNT(*) FROM clean_job_postings) * 1.0 / COUNT(*), 2)
            FROM ad_postings
        UNION ALL SELECT 'Multi-location ads',
            COUNT(*) FILTER (WHERE location_rows > 1) FROM ad_postings
        UNION ALL SELECT 'Large batch ads (>20 rows)',
            COUNT(*) FILTER (WHERE is_large_batch) FROM ad_postings
        UNION ALL SELECT 'Rows inside large batch ads (%)',
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_large_batch) / COUNT(*), 1)
            FROM clean_job_postings
        UNION ALL SELECT 'Vacancies inside large batch ads (%)',
            ROUND(100.0 * SUM(vacancy_count) FILTER (WHERE is_large_batch)
                  / SUM(vacancy_count), 1)
            FROM clean_job_postings
        UNION ALL SELECT 'Largest ad (location rows)', MAX(location_rows)
            FROM ad_postings
        UNION ALL SELECT 'Total reported vacancies', SUM(vacancy_count)
            FROM clean_job_postings
        UNION ALL SELECT 'Flagged salary rows', COUNT(salary_quality_flag)
            FROM clean_job_postings
        UNION ALL SELECT 'Rows missing pay period',
            COUNT(*) FILTER (WHERE salary_per IS NULL) FROM clean_job_postings
        UNION ALL SELECT 'Rows with education/experience fields (%)',
            ROUND(100.0 * COUNT(experience_level) / COUNT(*), 1)
            FROM clean_job_postings
        UNION ALL SELECT 'Analytics location rows',
            COUNT(*) FILTER (WHERE is_analytics_role) FROM clean_job_postings
        UNION ALL SELECT 'Analytics estimated ads',
            COUNT(*) FILTER (WHERE is_analytics_role) FROM ad_postings
    """,
}

with duckdb.connect(str(DATABASE_FILE), read_only=True) as con:
    print("=== STAGE 3: EXPORT ===")
    for name, query in EXPORTS.items():
        target = (EXPORT_FOLDER / f"{name}.csv").as_posix()
        con.execute(f"COPY ({query}) TO '{target}' (HEADER, DELIMITER ',')")
        rows = con.execute(f"SELECT COUNT(*) FROM ({query})").fetchone()[0]
        print(f"{name}.csv: {rows:,} rows")

    print("\n=== PAY SENSITIVITY (tie-out for Power BI) ===")
    print(con.execute(EXPORTS["pay_sensitivity"]).df().to_string(index=False))

print(f"\nFiles written to: {EXPORT_FOLDER}")
