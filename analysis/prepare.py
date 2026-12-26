"""Read the raw receivables rows in data/input/ar-data.csv and write the clean model tables to output/ (not committed).

    python analysis/prepare.py

One source row is one billing line: a milestone of a project's billing plan. A line is planned, then invoiced, then ends in one of
three ways: still open, credited (a credit note for the whole billed amount) or collected (a receipt for the whole billed amount).
This script splits that row into three fact tables (Billing Line, Receipt, Credit Note) and four small dimensions, adds surrogate
integer keys, works out ageing as of one explicit date (config as_of_date, never today), and stops if a rule the model relies on
does not hold. Standard library only. The company name column is never written: it has one value and nothing uses it.
"""
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import load_config  # noqa: E402

CFG = load_config()
AS_OF = date.fromisoformat(CFG["as_of_date"])
SRC = {"client": "Client Name", "code": "Project Code", "est": "Estimated Bill Date", "planned": "Planned Billing Amount (RC)",
       "inv_no": "Invoice Number", "inv_date": "Invoice Date", "terms": "Payment Terms Text",
       "billed": "Billed Amount (including VAT/GST)(RC)", "cn_no": "Credit Note Number", "cn_date": "Credite Note Date",
       "cn_amt": "Credit Note Amount  (including VAT/GST) (RC)", "rc_no": "Receipt Number", "rc_date": "Receipt Date",
       "coll": "Total Collected Amount (including VAT/GST) (RC)", "open": "Total Outstanding Amount (including VAT/GST) (RC)",
       "md": "Project MD", "dept": "Project Department", "entity": "Entity Name"}
# (upper bound in days late, bucket, analysis label); the same cut-offs the original report used
AGING = [("No Due Date", "No Invoice"), ("On Time", "On Time"), ("1-30 Days Late", "Current"), ("31-60 Days Late", "Past Due"),
         ("61-90 Days Late", "Overdue"), ("91-180 Days Late", "High Risk"), ("181-365 Days Late", "Critical"),
         ("Above 1 Year Late", "Bad Debt")]
TIMING = ["Early", "On Time", "Delay", "No Invoice"]


def stop(msg):
    raise SystemExit("STOP: " + msg)


def d(s):
    return date.fromisoformat(s) if s else None


def f(s):
    return float(s) if s != "" else None


def bucket(days):
    if days is None:
        return 0
    for i, limit in enumerate((0, 30, 60, 90, 180, 365), start=1):
        if days <= limit:
            return i
    return 7


def write(name, header, rows):
    CFG["output_dir"].mkdir(exist_ok=True)
    with open(CFG["output_dir"] / name, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows([["" if v is None else (v.isoformat() if isinstance(v, date) else v) for v in r] for r in rows])
    return len(rows)


def main():
    with open(CFG["input_dir"] / CFG["input"], encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    missing = [c for c in SRC.values() if c not in raw[0]]
    if missing:
        stop(f"input lacks columns {missing}")
    entities = {r[SRC["entity"]] for r in raw}
    checks = {"source_rows": len(raw), "entity_values": len(entities)}

    # dimensions --------------------------------------------------------------------------------------------------------------
    by_code = {}
    for r in raw:
        by_code.setdefault(r[SRC["code"]], set()).add((r[SRC["client"]], r[SRC["terms"]].split(" ")[0]))
    if any(len(v) != 1 for v in by_code.values()):
        stop("a project code has more than one client or payment term; Client cannot carry the terms")
    codes = sorted(by_code, key=lambda c: next(iter(by_code[c]))[0])
    if len({next(iter(by_code[c]))[0] for c in codes}) != len(codes):
        stop("a client has more than one project code")
    client_key = {c: i for i, c in enumerate(codes, 1)}
    pairs = sorted({(r[SRC["dept"]], r[SRC["md"]]) for r in raw})
    md_key = {p: i for i, p in enumerate(pairs, 1)}

    # facts -------------------------------------------------------------------------------------------------------------------
    inv_key, lines, receipts, notes = {}, [], [], []
    for n, r in enumerate(raw, 1):
        code, inv_no = r[SRC["code"]], r[SRC["inv_no"]]
        inv_date, est = d(r[SRC["inv_date"]]), d(r[SRC["est"]])
        rc_date, cn_date = d(r[SRC["rc_date"]]), d(r[SRC["cn_date"]])
        billed, coll, cn_amt, open_ = f(r[SRC["billed"]]), f(r[SRC["coll"]]), f(r[SRC["cn_amt"]]), f(r[SRC["open"]])
        days = int(r[SRC["terms"]].split(" ")[0])
        if rc_date and cn_date:
            stop(f"line {n} has both a receipt and a credit note")
        if bool(rc_date) != (coll is not None) or bool(cn_date) != (cn_amt is not None):
            stop(f"line {n}: a date without an amount, or an amount without a date")
        if (rc_date or cn_date) and not inv_date:
            stop(f"line {n}: receipt or credit note on a line that was never invoiced")
        if abs((billed or 0) - (cn_amt or 0) - (coll or 0) - open_) > 0.005:
            stop(f"line {n}: outstanding is not billed minus credit note minus collected")
        if rc_date and abs(coll - billed) > 0.005 or cn_date and abs(cn_amt - billed) > 0.005:
            stop(f"line {n}: a receipt or credit note that is not the whole billed amount")
        overdue = None
        if inv_date and inv_no:
            end = rc_date or cn_date or AS_OF
            overdue = (end - (inv_date + timedelta(days=days))).days
        delay = (inv_date - est).days if inv_date else None
        timing = 4 if not inv_date else (1 if delay < 0 else 2 if delay == 0 else 3)
        key = None
        if inv_no:
            key = inv_key.setdefault((code, inv_no), len(inv_key) + 1)
        ck, mk, ak = client_key[code], md_key[(r[SRC["dept"]], r[SRC["md"]])], bucket(overdue)
        lines.append([n, ck, mk, ak, timing, key, inv_no, est, inv_date, f(r[SRC["planned"]]), billed, open_, overdue, delay])
        if rc_date:
            receipts.append([len(receipts) + 1, n, ck, mk, ak, inv_date, rc_date, r[SRC["rc_no"]], coll])
        if cn_date:
            notes.append([len(notes) + 1, n, ck, mk, ak, inv_date, cn_date, r[SRC["cn_no"]], cn_amt])

    rows = {
        "fact_billing_line.csv": write("fact_billing_line.csv",
            ["billing_line_key", "client_key", "md_dept_key", "aging_key", "billing_timing_key", "invoice_key", "invoice_number",
             "estimated_bill_date", "invoice_date", "planned_amount", "billed_amount", "open_balance", "overdue_days",
             "billing_delay_days"], lines),
        "fact_receipt.csv": write("fact_receipt.csv",
            ["receipt_key", "billing_line_key", "client_key", "md_dept_key", "aging_key", "invoice_date", "receipt_date",
             "receipt_number", "collected_amount"], receipts),
        "fact_credit_note.csv": write("fact_credit_note.csv",
            ["credit_note_key", "billing_line_key", "client_key", "md_dept_key", "aging_key", "invoice_date", "credit_note_date",
             "credit_note_number", "credit_note_amount"], notes),
        "dim_client.csv": write("dim_client.csv", ["client_key", "client_name", "project_code", "payment_days"],
            [[client_key[c], next(iter(by_code[c]))[0], c, int(next(iter(by_code[c]))[1])] for c in codes]),
        "dim_md_department.csv": write("dim_md_department.csv", ["md_dept_key", "managing_director", "department"],
            [[md_key[p], p[1], p[0]] for p in pairs]),
        "dim_aging.csv": write("dim_aging.csv", ["aging_key", "aging_bucket", "aging_analysis"],
            [[i, b, a] for i, (b, a) in enumerate(AGING)]),
        "dim_billing_timing.csv": write("dim_billing_timing.csv", ["billing_timing_key", "billing_timing"],
            [[i, t] for i, t in enumerate(TIMING, 1)]),
    }
    checks.update({
        "rows": rows, "as_of_date": CFG["as_of_date"], "invoices": len(inv_key),
        "invoice_numbers": len({k[1] for k in inv_key}),
        "invoice_numbers_in_several_projects": sum(1 for c in Counter(k[1] for k in inv_key).values() if c > 1),
        "projects": len(codes), "md_names": len({p[1] for p in pairs}), "departments": len({p[0] for p in pairs}),
        "rows_in_repeat_groups": sum(c for c in Counter(tuple(r.values()) for r in raw).values() if c > 1),
        "extra_copies": sum(c - 1 for c in Counter(tuple(r.values()) for r in raw).values() if c > 1),
        "receipt_numbers": len({r[7] for r in receipts}), "credit_note_numbers": len({r[7] for r in notes}),
        "date_range": [min(x.isoformat() for r in lines for x in (r[7], r[8]) if x),
                       max(x.isoformat() for r in lines + receipts + notes for x in r if isinstance(x, date))],
    })
    CFG["output_dir"].joinpath("checks.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
    for k, v in rows.items():
        print(f"{k}: {v}")
    print("invoices:", checks["invoices"], "| as of", CFG["as_of_date"])


if __name__ == "__main__":
    main()
