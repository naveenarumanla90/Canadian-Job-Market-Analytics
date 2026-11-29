import csv
from pathlib import Path

data_file = Path(__file__).parent / "data" / "job_postings.csv"

if not data_file.exists():
    raise FileNotFoundError(
        f"Could not find {data_file}. "
        "Check that the CSV is in the data folder and is named job_postings.csv."
    )

ENCODING = "utf-16"  # the file is UTF-16; Python reads and removes the BOM automatically

# Detect the delimiter (comma vs tab vs semicolon) from the first lines
with data_file.open("r", encoding=ENCODING, newline="") as file:
    sample = file.read(20000)
try:
    delimiter = csv.Sniffer().sniff(sample, delimiters=",\t;|").delimiter
except csv.Error:
    delimiter = ","

with data_file.open("r", encoding=ENCODING, newline="") as file:
    reader = csv.reader(file, delimiter=delimiter)
    columns = next(reader)
    row_count = sum(1 for _ in reader)

print(f"File: {data_file.name}")
print(f"Delimiter detected: {delimiter!r}")
print(f"Number of columns: {len(columns)}")
print(f"Number of data rows: {row_count:,}")
print("\nColumn names:")
for column in columns:
    print(f"- {column}")