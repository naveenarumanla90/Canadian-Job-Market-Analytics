import pandas as pd
from pathlib import Path

data_file = Path(__file__).parent / "data" / "job_postings.csv"

df = pd.read_csv(data_file, encoding="utf-16", sep="\t", low_memory=False)

cols = ["First Posting Date", "Vacancy Count", "Province/Territory",
        "NOC21 Code Name", "NAICS", "Education LOS", "Experience Level",
        "Employment Type", "Salary Per", "Salary Minimum", "Salary Maximum"]

print("Rows:", f"{len(df):,}")
print("\nMissing values (%):")
print((df[cols].isna().mean() * 100).round(1).to_string())

print("\nFirst Posting Date range:",
      df["First Posting Date"].min(), "to", df["First Posting Date"].max())

print("\nTop 15 occupations (NOC21 Code Name):")
print(df["NOC21 Code Name"].value_counts().head(15).to_string())

print("\nPostings by province:")
print(df["Province/Territory"].value_counts().to_string())

print("\nSalary Per values:")
print(df["Salary Per"].value_counts(dropna=False).to_string())

print("\nSample of data/analytics-related titles:")
mask = df["Job Title"].str.contains("data|analyst|business intelligence|BI ",
                                    case=False, na=False)
print(f"Matching postings: {mask.sum():,}")
print(df.loc[mask, "Job Title"].value_counts().head(20).to_string())