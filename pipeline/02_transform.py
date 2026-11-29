"""Stage 2 - Transform.

Builds three tables from `raw_job_postings` (the raw table is never changed):

  ref_analytics_occupations  the documented definition of "analytics roles"
  clean_job_postings         one row per location row, typed and flagged
  ad_postings                one row per estimated distinct ad

Data-quality rules (all documented in the README):
  * Literal 'NA' and blank text become NULL.
  * Salary flags (screening, not correction; first matching rule wins):
      Hour  minimum < 15          -> hourly_below_min_wage
      Hour  maximum > 10,000      -> hourly_implausibly_high
      Year  minimum < 1,000       -> annual_below_plausible
      Year  maximum > 2,000,000   -> annual_implausibly_high
  * Pay comparisons use only rows with a known pay period and no flag.
  * Estimated distinct ad = same job title, NOC code, pay period,
    salary minimum, salary maximum and first posting date.
    One ad posted to many cities becomes one ad. This is an estimate:
    two employers posting an identical title, salary and date would merge.
"""
from pathlib import Path

import duckdb

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATABASE_FILE = PROJECT_FOLDER / "data" / "job_market.duckdb"

if not DATABASE_FILE.exists():
    raise FileNotFoundError(f"Run 01_load.py first. Missing: {DATABASE_FILE}")

# Single source of truth for the analytics-role definition (NOC 2021).
# 'Mixed' groups also contain non-analytics roles and are reported separately.
ANALYTICS_OCCUPATIONS = [
    ("21211", "Core"),   # Data scientists
    ("21223", "Core"),   # Database analysts and data administrators
    ("21221", "Core"),   # Business systems specialists
    ("11101", "Core"),   # Financial and investment analysts
    ("41401", "Core"),   # Economists and economic policy researchers and analysts
    ("21210", "Core"),   # Mathematicians, statisticians and actuaries
    ("12113", "Core"),   # Statistical officers and related research support
    ("21222", "Mixed"),  # Information systems specialists (incl. general IT analysts)
    ("41402", "Mixed"),  # Business development officers and market researchers/analysts
]

with duckdb.connect(str(DATABASE_FILE)) as con:

    # Helper: trim text, then treat '' and the literal 'NA' as missing.
    con.execute("""
        CREATE OR REPLACE TEMP MACRO clean_text(x) AS
            NULLIF(NULLIF(TRIM(x), ''), 'NA')
    """)

    # 1. Analytics-role reference table
    con.execute("""
        CREATE OR REPLACE TABLE ref_analytics_occupations (
            noc21_code VARCHAR PRIMARY KEY,
            analytics_scope VARCHAR
        )
    """)
    con.executemany(
        "INSERT INTO ref_analytics_occupations VALUES (?, ?)",
        ANALYTICS_OCCUPATIONS,
    )

    # 2. Clean location-row table
    con.execute("""
        CREATE OR REPLACE TABLE clean_job_postings AS
        WITH parsed AS (
            SELECT
                clean_text("WIC Job Location Snapshot ID")   AS snapshot_id,
                clean_text("Job Title")                      AS job_title,
                clean_text("NOC21 Code")                     AS noc21_code,
                clean_text("NOC21 Code Name")                AS noc21_code_name,
                clean_text("Province/Territory")             AS province,
                clean_text("City")                           AS city,
                clean_text("Employment Type")                AS employment_type,
                clean_text("Employment Term")                AS employment_term,
                clean_text("External Indicator")             AS external_indicator,
                clean_text("NAICS")                          AS naics,
                clean_text("Education LOS")                  AS education_los,
                clean_text("Experience Level")               AS experience_level,
                TRY_CAST(clean_text("First Posting Date") AS DATE)
                                                             AS first_posting_date,
                TRY_CAST(clean_text("Vacancy Count") AS INTEGER)
                                                             AS vacancy_count,
                clean_text("Salary Per")                     AS salary_per,
                TRY_CAST(clean_text("Salary Minimum") AS DOUBLE)
                                                             AS salary_minimum,
                TRY_CAST(clean_text("Salary Maximum") AS DOUBLE)
                                                             AS salary_maximum
            FROM raw_job_postings
        ),
        flagged AS (
            SELECT
                *,
                CASE
                    WHEN salary_per = 'Hour' AND salary_minimum < 15
                        THEN 'hourly_below_min_wage'
                    WHEN salary_per = 'Hour' AND salary_maximum > 10000
                        THEN 'hourly_implausibly_high'
                    WHEN salary_per = 'Year' AND salary_minimum < 1000
                        THEN 'annual_below_plausible'
                    WHEN salary_per = 'Year' AND salary_maximum > 2000000
                        THEN 'annual_implausibly_high'
                END AS salary_quality_flag,
                (salary_minimum + salary_maximum) / 2 AS salary_midpoint,
                md5(concat_ws('|',
                    COALESCE(job_title, ''),
                    COALESCE(noc21_code, ''),
                    COALESCE(salary_per, ''),
                    COALESCE(CAST(salary_minimum AS VARCHAR), ''),
                    COALESCE(CAST(salary_maximum AS VARCHAR), ''),
                    COALESCE(CAST(first_posting_date AS VARCHAR), '')
                )) AS ad_signature
            FROM parsed
        )
        SELECT
            f.*,
            (f.salary_per IS NOT NULL
             AND f.salary_minimum IS NOT NULL
             AND f.salary_maximum IS NOT NULL
             AND f.salary_quality_flag IS NULL)          AS salary_usable_for_pay,
            r.noc21_code IS NOT NULL                     AS is_analytics_role,
            COALESCE(r.analytics_scope, 'Not analytics') AS analytics_scope,
            COUNT(*) OVER (PARTITION BY f.ad_signature)  AS location_rows_in_ad,
            COUNT(*) OVER (PARTITION BY f.ad_signature) > 1
                                                         AS is_multilocation_ad,
            -- Large batch = one ad template copied to more than 20 locations
            COUNT(*) OVER (PARTITION BY f.ad_signature) > 20
                                                         AS is_large_batch
        FROM flagged AS f
        LEFT JOIN ref_analytics_occupations AS r
            ON f.noc21_code = r.noc21_code
    """)

    # 3. One row per estimated distinct ad
    con.execute("""
        CREATE OR REPLACE TABLE ad_postings AS
        SELECT
            ad_signature,
            ANY_VALUE(job_title)             AS job_title,
            ANY_VALUE(noc21_code)            AS noc21_code,
            ANY_VALUE(noc21_code_name)       AS noc21_code_name,
            ANY_VALUE(is_analytics_role)     AS is_analytics_role,
            ANY_VALUE(analytics_scope)       AS analytics_scope,
            ANY_VALUE(first_posting_date)    AS first_posting_date,
            ANY_VALUE(salary_per)            AS salary_per,
            ANY_VALUE(salary_minimum)        AS salary_minimum,
            ANY_VALUE(salary_maximum)        AS salary_maximum,
            ANY_VALUE(salary_midpoint)       AS salary_midpoint,
            ANY_VALUE(salary_quality_flag)   AS salary_quality_flag,
            ANY_VALUE(salary_usable_for_pay) AS salary_usable_for_pay,
            COUNT(*)                         AS location_rows,
            COUNT(*) > 20                    AS is_large_batch,
            COUNT(DISTINCT city)             AS distinct_cities,
            COUNT(DISTINCT province)         AS distinct_provinces,
            CASE WHEN COUNT(DISTINCT province) = 1
                 THEN ANY_VALUE(province)
                 ELSE 'Multiple provinces' END AS province_label,
            SUM(vacancy_count)               AS vacancies
        FROM clean_job_postings
        GROUP BY ad_signature
    """)

    # Validation: these should match the figures found during exploration.
    checks = con.execute("""
        SELECT 'Location rows' AS check_name,
               COUNT(*)::VARCHAR AS actual, '59130' AS expected
        FROM clean_job_postings
        UNION ALL
        SELECT 'Flagged salary rows', COUNT(salary_quality_flag)::VARCHAR, '195'
        FROM clean_job_postings
        UNION ALL
        SELECT 'Estimated distinct ads', COUNT(*)::VARCHAR, '42900'
        FROM ad_postings
        UNION ALL
        SELECT 'Analytics location rows',
               COUNT(*) FILTER (WHERE is_analytics_role)::VARCHAR, '786'
        FROM clean_job_postings
        UNION ALL
        SELECT 'Analytics estimated ads',
               COUNT(*) FILTER (WHERE is_analytics_role)::VARCHAR, '497'
        FROM ad_postings
        UNION ALL
        SELECT 'Total vacancies', SUM(vacancy_count)::VARCHAR, '126074'
        FROM clean_job_postings
        UNION ALL
        SELECT 'Large batch ads (>20 rows)',
               COUNT(*) FILTER (WHERE is_large_batch)::VARCHAR, '55'
        FROM ad_postings
        UNION ALL
        SELECT 'Rows inside large batch ads',
               COUNT(*) FILTER (WHERE is_large_batch)::VARCHAR, '7327'
        FROM clean_job_postings
        UNION ALL
        SELECT 'Vacancies inside large batch ads',
               SUM(vacancy_count) FILTER (WHERE is_large_batch)::VARCHAR, '20543'
        FROM clean_job_postings
        UNION ALL
        SELECT 'Largest ad: location rows', MAX(location_rows)::VARCHAR,
               '(review)'
        FROM ad_postings
    """).df()

print("=== STAGE 2: TRANSFORM ===")
print(checks.to_string(index=False))
mismatches = checks[
    (checks["expected"] != "(review)") & (checks["actual"] != checks["expected"])
]
if mismatches.empty:
    print("\nAll checks match the exploration results.")
else:
    print("\nWARNING: some checks differ from exploration. Review before exporting.")
