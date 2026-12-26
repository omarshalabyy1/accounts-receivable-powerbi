"""Rebuild everything from the raw rows: clean tables, baseline check, checks file, model files and docs.

    python run.py

Needs data/input/ar-data.csv and pbix-stored.json (see data/input/README.md). `python analysis/baseline.py --write` is a separate,
deliberate step: it captures new baseline numbers.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
for script in ("analysis/prepare.py", "analysis/baseline.py", "analysis/write_checks.py", "powerbi/build_model.py"):
    print(f"== {script}")
    subprocess.run([sys.executable, str(ROOT / script)], check=True)
