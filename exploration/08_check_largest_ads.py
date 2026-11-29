from pathlib import Path
import duckdb

DATABASE_FILE = Path(__file__).resolve().parent.parent / "data" / "job_market.duckdb"

with duckdb.connect(str(DATABASE_FILE), read_only=True) as con:
    print("Top 10 largest estimated ads:")
    print(con.execute("""
        SELECT job_title, noc21_code, salary_per, salary_minimum, salary_maximum,
               first_posting_date, location_rows, distinct_cities,
               distinct_provinces, vacancies
        FROM ad_postings
        ORDER BY location_rows DESC
        LIMIT 10
    """).df().to_string(index=False))

    print("\nHow many ads cover more than 20 location rows:")
    print(con.execute("""
        SELECT COUNT(*) AS big_ads,
               SUM(location_rows) AS rows_inside_them,
               SUM(vacancies) AS vacancies_inside_them
        FROM ad_postings
        WHERE location_rows > 20
    """).df().to_string(index=False))