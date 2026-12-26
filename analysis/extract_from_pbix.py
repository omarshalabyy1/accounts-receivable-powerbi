"""Write the raw receivables data out of the original .pbix, read only: python analysis/extract_from_pbix.py "<path to the .pbix>"

The original report loaded an Excel sheet that is not available. The same rows are stored inside the .pbix, so this script reads
them with pbixray (pip install pbixray) and writes two files into data/input/ (gitignored, never committed):

  ar-data.csv       the 18 columns that came from the workbook plus Payment Terms Text, under their workbook names.
  pbix-stored.json  the calculated columns the .pbix had stored (Aging Bucket, Overdue Days), as aggregates, so baseline.py can
                    compare its own ageing with what the report showed.

The 26 columns of the stored table are: 18 workbook columns, 1 made in Power Query (Payment Days after Invoice, the number before
the first space of Payment Terms Text) and 7 calculated in DAX (Billing Delay MD, Actual Billing Amount, Overdue Days, Aging Bucket,
Aging Analysis, MD Billing Delay Group, Aging Bucket Sort). Only the 18 are written; the pipeline rebuilds the rest.
The one company name in the Entity Name column is replaced by the neutral label from config/project.json before it is written.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
from pbixray import PBIXRay

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "project.json").read_text(encoding="utf-8"))
TABLE = "Entity Name (Data)"
CALCULATED = {"Payment Days after Invoice", "Billing Delay MD", "Actual Billing Amount", "Overdue Days", "Aging Bucket",
              "Aging Analysis", "MD Billing Delay Group", "Aging Bucket Sort"}
OUTSTANDING = "Total Outstanding Amount (including VAT/GST) (RC)"


def main(path):
    df = PBIXRay(path).get_table(TABLE)
    assert len(df.columns) == 26, f"expected 26 columns, found {len(df.columns)}"
    raw = df[[c for c in df.columns if c not in CALCULATED]].copy()
    assert len(raw.columns) == 18, list(raw.columns)
    # a text column is read back with <NA> for blanks; the workbook had empty cells there
    raw["Entity Name"] = CFG["entity_label"]
    out = ROOT / "data" / "input"
    out.mkdir(parents=True, exist_ok=True)
    raw.to_csv(out / CFG["input"], index=False, encoding="utf-8", date_format="%Y-%m-%d")

    stored = defaultdict(lambda: {"rows": 0, "outstanding": 0.0})
    for bucket, amount in zip(df["Aging Bucket"], df[OUTSTANDING]):
        s = stored[bucket]
        s["rows"] += 1
        s["outstanding"] = round(s["outstanding"] + float(amount), 2)
    (out / CFG["stored_reference"]).write_text(json.dumps({"rows": len(df), "aging_bucket": dict(sorted(stored.items()))}, indent=1),
                                               encoding="utf-8")
    print(f"{len(raw)} rows, {len(raw.columns)} columns -> data/input/{CFG['input']}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
