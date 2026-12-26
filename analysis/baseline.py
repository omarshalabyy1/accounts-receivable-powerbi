"""Headline numbers of the receivables model, computed two ways that must agree.

    python analysis/baseline.py --write   # capture the numbers from the raw rows into powerbi/baseline.json
    python analysis/baseline.py           # recompute from the raw rows AND from the clean tables in output/, compare with the file
    python analysis/baseline.py --print   # print the headline numbers only

The raw route reads data/input/ar-data.csv with its own ageing logic. The table route joins output/ back together (receipts and
credit notes onto their billing lines, keys onto the dimensions), as the report's filters do. A redesign that loses or double
counts a row makes the two differ. The ageing is also compared with the Aging Bucket the original .pbix had stored (data/input/
pbix-stored.json). Clients are named by project code and managing directors by number, so the file can be committed.
Standard library only; amounts are summed as floats and rounded to cents.
"""
import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config import load_config  # noqa: E402

CFG = load_config()
OUT, BASELINE = CFG["output_dir"], ROOT / "powerbi" / "baseline.json"
BUCKETS = ["No Due Date", "On Time", "1-30 Days Late", "31-60 Days Late", "61-90 Days Late", "91-180 Days Late", "181-365 Days Late",
           "Above 1 Year Late"]
FIELDS = ("client", "md", "dept", "aging", "timing", "inv_key", "est", "inv_date", "planned", "billed", "cn", "coll", "open",
          "rc_date", "cn_date")


def num(s):
    return float(s) if s != "" else 0.0


def day(s):
    return date.fromisoformat(s) if s else None


def read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def md_label(names):
    return {n: f"MD {i:02d}" for i, n in enumerate(sorted(set(names)), 1)}


def raw_lines():
    """One dict per billing line, straight from the raw rows, ageing worked out here."""
    raw = read(CFG["input_dir"] / CFG["input"])
    as_of, label, inv_ids, out = date.fromisoformat(CFG["as_of_date"]), md_label(r["Project MD"] for r in raw), {}, []
    for r in raw:
        inv, due_days = day(r["Invoice Date"]), int(r["Payment Terms Text"].split(" ")[0])
        rc, cn = day(r["Receipt Date"]), day(r["Credite Note Date"])
        if inv and r["Invoice Number"]:
            late = ((rc or cn or as_of) - (inv + timedelta(days=due_days))).days
            aging = BUCKETS[1 if late <= 0 else 2 if late <= 30 else 3 if late <= 60 else 4 if late <= 90
                            else 5 if late <= 180 else 6 if late <= 365 else 7]
        else:
            aging = BUCKETS[0]
        delay = (inv - day(r["Estimated Bill Date"])).days if inv else None
        timing = "No Invoice" if inv is None else "Early" if delay < 0 else "On Time" if delay == 0 else "Delay"
        key = inv_ids.setdefault((r["Project Code"], r["Invoice Number"]), len(inv_ids)) if r["Invoice Number"] else None
        out.append(dict(client=r["Project Code"], md=label[r["Project MD"]], dept=r["Project Department"], aging=aging, timing=timing,
                        inv_key=key, est=day(r["Estimated Bill Date"]), inv_date=inv, planned=num(r["Planned Billing Amount (RC)"]),
                        billed=num(r["Billed Amount (including VAT/GST)(RC)"]), cn=num(r["Credit Note Amount  (including VAT/GST) (RC)"]),
                        coll=num(r["Total Collected Amount (including VAT/GST) (RC)"]),
                        open=num(r["Total Outstanding Amount (including VAT/GST) (RC)"]), rc_date=rc, cn_date=cn))
    return out


def table_lines():
    """The same dicts, rebuilt by joining the clean tables in output/."""
    client = {r["client_key"]: r["project_code"] for r in read(OUT / "dim_client.csv")}
    md = {r["md_dept_key"]: (r["managing_director"], r["department"]) for r in read(OUT / "dim_md_department.csv")}
    label = md_label(v[0] for v in md.values())
    aging = {r["aging_key"]: r["aging_bucket"] for r in read(OUT / "dim_aging.csv")}
    timing = {r["billing_timing_key"]: r["billing_timing"] for r in read(OUT / "dim_billing_timing.csv")}
    rc = {r["billing_line_key"]: r for r in read(OUT / "fact_receipt.csv")}
    cn = {r["billing_line_key"]: r for r in read(OUT / "fact_credit_note.csv")}
    out = []
    for r in read(OUT / "fact_billing_line.csv"):
        k, a, b = r["billing_line_key"], rc.get(r["billing_line_key"]), cn.get(r["billing_line_key"])
        out.append(dict(client=client[r["client_key"]], md=label[md[r["md_dept_key"]][0]], dept=md[r["md_dept_key"]][1],
                        aging=aging[r["aging_key"]], timing=timing[r["billing_timing_key"]],
                        inv_key=int(r["invoice_key"]) if r["invoice_key"] else None, est=day(r["estimated_bill_date"]),
                        inv_date=day(r["invoice_date"]), planned=num(r["planned_amount"]), billed=num(r["billed_amount"]),
                        cn=num(b["credit_note_amount"]) if b else 0.0, coll=num(a["collected_amount"]) if a else 0.0,
                        open=num(r["open_balance"]), rc_date=day(a["receipt_date"]) if a else None,
                        cn_date=day(b["credit_note_date"]) if b else None))
    return out


def cents(x):
    return round(x + 0.0, 2)


def cut(lines, key, fields=("billed", "cn", "coll", "open")):
    t = defaultdict(lambda: defaultdict(float))
    for r in lines:
        k = key(r)
        if k is None:
            continue
        t[k]["lines"] += 1
        for f in fields:
            t[k][f] += r[f]
    return {str(k): {f: (int(v) if f == "lines" else cents(v)) for f, v in t[k].items()} for k in sorted(t, key=str)}


def headline(lines):
    s = lambda f: cents(sum(r[f] for r in lines))
    inv = {r["inv_key"] for r in lines if r["inv_key"] is not None}
    codes = {r["client"] for r in lines}
    top = sorted(cut(lines, lambda r: r["client"]).items(), key=lambda kv: -kv[1]["open"])[:10]
    return {
        "lines": len(lines), "invoices": len(inv), "projects": len(codes), "managing_directors": len({r["md"] for r in lines}),
        "billed": s("billed"), "credit_notes": s("cn"), "actual_billing": cents(sum(r["billed"] - r["cn"] for r in lines)),
        "planned": s("planned"), "collected": s("coll"), "outstanding": s("open"),
        "collection_efficiency": round(sum(r["coll"] for r in lines) / sum(r["billed"] - r["cn"] for r in lines), 6),
        "receipt_rows": sum(1 for r in lines if r["rc_date"]), "credit_note_rows": sum(1 for r in lines if r["cn_date"]),
        "by_aging": cut(lines, lambda r: r["aging"]),
        "by_billing_timing": cut(lines, lambda r: r["timing"], ("billed",)),
        "by_department": cut(lines, lambda r: r["dept"]), "by_managing_director": cut(lines, lambda r: r["md"]),
        "top10_clients_by_outstanding": {k: v for k, v in top},
        "by_invoice_year": cut(lines, lambda r: r["inv_date"].year if r["inv_date"] else None),
        "by_invoice_month": cut(lines, lambda r: r["inv_date"].strftime("%Y-%m") if r["inv_date"] else None),
        "planned_by_estimated_year": cut(lines, lambda r: r["est"].year, ("planned",)),
        "collected_by_receipt_year": cut(lines, lambda r: r["rc_date"].year if r["rc_date"] else None, ("coll",)),
        "credit_notes_by_credit_note_year": cut(lines, lambda r: r["cn_date"].year if r["cn_date"] else None, ("cn",)),
    }


def differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += differences(a.get(k), b.get(k), f"{path}/{k}") if k in a and k in b else [f"{path}/{k}: only on one side"]
        return out
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if abs(a - b) <= 0.011 else [f"{path}: {a} vs {b}"]
    return [] if a == b else [f"{path}: {a} vs {b}"]


def stored_comparison(lines):
    ref = json.loads((CFG["input_dir"] / CFG["stored_reference"]).read_text(encoding="utf-8"))["aging_bucket"]
    mine = cut(lines, lambda r: r["aging"], ("open",))
    return {b: {"rows": mine[b]["lines"], "outstanding": mine[b]["open"]} for b in BUCKETS}, ref


def main():
    raw = headline(raw_lines())
    if "--print" in sys.argv:
        print(json.dumps({k: v for k, v in raw.items() if not isinstance(v, dict)}, indent=1))
        return
    if "--write" in sys.argv:
        BASELINE.write_text(json.dumps(raw, indent=1), encoding="utf-8")
        print("wrote", BASELINE.relative_to(ROOT))
        return
    bad = []
    bad += ["raw vs file " + x for x in differences(json.loads(BASELINE.read_text(encoding="utf-8")), raw)]
    tables = headline(table_lines())
    bad += ["raw vs tables " + x for x in differences(raw, tables)]
    mine, ref = stored_comparison(raw_lines())
    bad += ["ageing vs stored .pbix " + x for x in differences(mine, ref)]
    print(f"{len(raw['by_aging'])} ageing buckets, {len(raw['by_managing_director'])} MDs, {len(raw['by_invoice_month'])} invoice months compared")
    if bad:
        print(f"{len(bad)} DIFFER")
        print("\n".join(bad[:25]))
        raise SystemExit(1)
    print("baseline: raw rows, clean tables and the stored .pbix ageing agree")


if __name__ == "__main__":
    main()
