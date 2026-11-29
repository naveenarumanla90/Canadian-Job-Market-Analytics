"""Runs the full pipeline in order: load -> transform -> export."""
import subprocess
import sys
from pathlib import Path

PIPELINE_FOLDER = Path(__file__).resolve().parent

for script in ["01_load.py", "02_transform.py", "03_export.py"]:
    print(f"\n>>> Running {script}")
    subprocess.run([sys.executable, str(PIPELINE_FOLDER / script)], check=True)

print("\nPipeline complete.")
