from pathlib import Path

import pandas as pd

data_file = Path(__file__).parent / "data" / "job_postings.csv"

# Read as text to preserve identifiers and occupation codes.
df = pd.read_csv(
    data_file,
    encoding="utf-16",
    sep="\t",
    dtype="string",
)

# Treat empty or whitespace-only cells as missing.
df = df.apply(lambda column: column.str.strip())
df = df.replace("", pd.NA)

print("=== RECORD CHECKS ===")
print(f"Rows: {len(df):,}")
print(f"Exact duplicate rows: {df.duplicated().sum():,}")

id_column = "WIC Job Location Snapshot ID"
ids = df[id_column]

print(f"Missing snapshot IDs: {ids.isna().sum():,}")
print(f"Distinct non-missing snapshot IDs: {ids.nunique():,}")
print(
    "Repeated non-missing ID occurrences beyond the first:",
    f"{ids.dropna().duplicated().sum():,}",
)

print("\n=== NUMERIC FIELD CHECKS ===")
numeric_columns = [
    "Vacancy Count",
    "Salary Minimum",
    "Salary Maximum",
]

numeric = {}

for column in numeric_columns:
    values = pd.to_numeric(df[column], errors="coerce")
    numeric[column] = values

    invalid = df[column].notna() & values.isna()

    print(f"\n{column}")
    print(f"Missing source values: {df[column].isna().sum():,}")
    print(f"Non-numeric source values: {invalid.sum():,}")
    print(f"Zero values: {values.eq(0).sum():,}")
    print(f"Negative values: {values.lt(0).sum():,}")
    print(values.describe().to_string())

    if invalid.any():
        print("Examples of non-numeric values:")
        print(df.loc[invalid, column].value_counts().head(10).to_string())

minimum = numeric["Salary Minimum"]
maximum = numeric["Salary Maximum"]

print(
    "\nRows with salary minimum greater than maximum:",
    f"{minimum.gt(maximum).sum():,}",
)

salary_summary = pd.DataFrame({
    "Salary Per": df["Salary Per"].fillna("(missing)"),
    "Minimum": minimum,
    "Maximum": maximum,
})

print("\n=== SALARY SUMMARY BY PAY PERIOD ===")
print(
    salary_summary.groupby("Salary Per").agg(
        rows=("Minimum", "size"),
        median_minimum=("Minimum", "median"),
        median_maximum=("Maximum", "median"),
        lowest_minimum=("Minimum", "min"),
        highest_maximum=("Maximum", "max"),
    ).to_string()
)

print("\n=== FIELD COVERAGE BY EXTERNAL INDICATOR ===")
coverage_fields = [
    "NAICS",
    "Education LOS",
    "Experience Level",
]

coverage = df[coverage_fields].notna()
coverage["External Indicator"] = df["External Indicator"].fillna("(missing)")

print("Rows by indicator:")
print(coverage["External Indicator"].value_counts().to_string())

print("\nPercentage populated within each indicator group:")
print(
    coverage.groupby("External Indicator")[coverage_fields]
    .mean()
    .mul(100)
    .round(1)
    .to_string()
)

print("\n=== CANDIDATE ANALYTICS OCCUPATIONS ===")
# Broad exploratory search, not the final inclusion rule.
# Includes some French terms to reduce English-only search bias.
pattern = (
    r"data|analy|business intelligence|"
    r"donn[ée]es|informatique|statisti|"
    r"intelligence d'affaires|intelligence d’affaires"
)

title_match = df["Job Title"].str.contains(
    pattern, case=False, na=False, regex=True
)
occupation_match = df["NOC21 Code Name"].str.contains(
    pattern, case=False, na=False, regex=True
)
candidates = df.loc[title_match | occupation_match]

print(f"Broad candidate rows: {len(candidates):,}")
print("\nTop 40 candidate occupation groups:")
print(
    candidates.groupby(
        ["NOC21 Code", "NOC21 Code Name"],
        dropna=False,
    )
    .size()
    .sort_values(ascending=False)
    .head(40)
    .to_string()
)