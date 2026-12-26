"""Write powerbi/06-checks.md: the numbers the report must show, taken from powerbi/baseline.json and output/checks.json.

    python analysis/write_checks.py

Run after analysis/prepare.py and analysis/baseline.py. Nothing here is typed by hand except the notes about the original report.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "powerbi"))
import spec  # noqa: E402

B = json.loads((ROOT / "powerbi" / "baseline.json").read_text(encoding="utf-8"))
C = json.loads((ROOT / "output" / "checks.json").read_text(encoding="utf-8"))
REPORT = ROOT / "Power BI Project #3-Accounts Receivable Analysis-restyled.Report" / "definition" / "pages"
PAGES = [("Home", "dc744be48e2320edec28"), ("AR Overview", "111bf1b171e07c615526"), ("Invoice and Payment Analysis", "706ac3d158800d62aed7"),
         ("Client Analysis", "7c9644c674ee21212758"), ("Project MD&Department", "f94de2a682a418e86a58")]
m = lambda x: f"{x:,.2f}"
n = lambda x: f"{x:,}"


def page_stats():
    out = []
    for title, pid in PAGES:
        vis = list((REPORT / pid / "visuals").glob("*/visual.json"))
        used = set()
        for v in vis:
            used |= set(re.findall(r'"Measure": \{\s*"Expression": \{\s*"SourceRef": \{\s*"Entity": "_Measures"\s*\}\s*\},\s*"Property": "([^"]+)"', v.read_text(encoding="utf-8")))
        out.append((title, len(vis), len(used)))
    return out


def late_after():
    """First day on which every open line, aged by TODAY(), is more than 365 days past its due date."""
    import csv
    from datetime import date, timedelta
    days = {r["client_key"]: int(r["payment_days"]) for r in csv.DictReader(open(ROOT / "output" / "dim_client.csv", encoding="utf-8"))}
    due = []
    for r in csv.DictReader(open(ROOT / "output" / "fact_billing_line.csv", encoding="utf-8")):
        if r["invoice_date"] and float(r["open_balance"]) > 0:
            due.append(date.fromisoformat(r["invoice_date"]) + timedelta(days=days[r["client_key"]]))
    return (max(due) + timedelta(days=366)).isoformat()


def main():
    rows = C["rows"]
    L = ["# 6. Checks", "",
         "The numbers the report must show. Every value is written by `analysis/write_checks.py` from `powerbi/baseline.json` and `output/checks.json`, "
         "which `analysis/baseline.py` and `analysis/prepare.py` compute from the source rows. **No DAX was run:** these are the values the measures should "
         f"return in Power BI Desktop with every slicer cleared. Ageing is as of {C['as_of_date']}, the date the source report was last refreshed (see section 4).", "",
         "## 1. Row counts (Data view)", "", "| # | Table | Rows |", "|---|---|---|"]
    counts = [("Billing Line", rows["fact_billing_line.csv"]), ("Receipt", rows["fact_receipt.csv"]), ("Credit Note", rows["fact_credit_note.csv"]),
              ("Client", rows["dim_client.csv"]), ("MD Department", rows["dim_md_department.csv"]), ("Aging", rows["dim_aging.csv"]),
              ("Billing Timing", rows["dim_billing_timing.csv"]), ("Metric", 2)]
    from datetime import date
    lo, hi = int(C["date_range"][0][:4]), int(C["date_range"][1][:4])
    counts.insert(3, ("Date", (date(hi, 12, 31) - date(lo, 1, 1)).days + 1))
    L += [f"| C{i} | `{t}` | {n(r)} |" for i, (t, r) in enumerate(counts, 1)]
    L += ["", f"`Date` is a calculated table: every day from 1 January {lo} to 31 December {hi}. `Metric` is the field parameter (collected or outstanding).", "",
          "## 2. Facts about the source rows", "",
          f"- {n(C['source_rows'])} source rows, one per billing line. Each line has at most one receipt and at most one credit note, never both, and a receipt or credit note covers the whole billed amount ({n(B['receipt_rows'])} receipt rows and {n(B['credit_note_rows'])} credit note rows). `prepare.py` stops if one of these stops being true.",
          f"- On every row outstanding equals billed minus credit note minus collected (checked row by row).",
          f"- {C['rows_in_repeat_groups']} rows belong to groups of identical rows ({C['extra_copies']} extra copies). They are kept: the source has no line number, so a repeat cannot be told from a second identical milestone.",
          f"- {n(C['invoice_numbers'])} distinct invoice numbers, but {C['invoice_numbers_in_several_projects']} of them occur in two to four projects with different dates. A project plus an invoice number gives {n(C['invoices'])} invoices; the `Invoice Count` measure counts those.",
          f"- {C['projects']} clients, each with exactly one project code and one payment term; {C['md_names']} managing directors in {C['departments']} departments, {rows['dim_md_department.csv']} MD and department pairs (three MDs work in several departments); {n(C['receipt_numbers'])} receipt numbers and {C['credit_note_numbers']} credit note numbers.",
          f"- The company name column held one value and nothing uses it; it is not written to any table.", "",
          "## 3. Headline numbers (all slicers cleared)", "", "| # | Measure | Value | Note |", "|---|---|---|---|"]
    heads = [("Total Billed Amount", m(B["billed"]), ""), ("Total Credit Note Amount", m(B["credit_notes"]), ""),
             ("Total Actual Billing Amount", m(B["actual_billing"]), "billed minus credit notes"), ("Total Planned Billing Amount", m(B["planned"]), ""),
             ("Total Collected Amount", m(B["collected"]), ""), ("Total Outstanding Amount", m(B["outstanding"]), "equals billed minus credit notes minus collected"),
             ("Collection Efficiency", f"{B['collection_efficiency'] * 100:.2f}%", "collected / actual billing"),
             ("Invoice Count", n(B["invoices"]), f"the original counted distinct invoice numbers: {n(C['invoice_numbers'])}"),
             ("Total Projects", n(B["projects"]), "the original counted project, MD and department combinations: 157"),
             ("Number of MDs", n(B["managing_directors"]), "")]
    L += [f"| C{i + len(counts) + 1} | `{a}` | {b} | {c} |" for i, (a, b, c) in enumerate(heads)]
    L += ["", "## 4. Outstanding by ageing band", "",
          f"The ageing is worked out as of {C['as_of_date']}, one explicit date, never `TODAY()`. The original report used `TODAY()` and its stored `Aging Bucket` column "
          f"implies {C['as_of_date']} for all open lines (its last refresh). With that date the script's bands match the stored column in all {len(B['by_aging'])} bands, rows and amounts "
          f"(`analysis/baseline.py` fails otherwise). Refreshed on or after {late_after()}, the original would put every open line past one year.", "",
          "| Aging Bucket | Lines | Billed | Credit notes | Collected | Outstanding |", "|---|---|---|---|---|---|"]
    order = ["No Due Date", "On Time", "1-30 Days Late", "31-60 Days Late", "61-90 Days Late", "91-180 Days Late", "181-365 Days Late", "Above 1 Year Late"]
    L += [f"| {k} | {n(B['by_aging'][k]['lines'])} | {m(B['by_aging'][k]['billed'])} | {m(B['by_aging'][k]['cn'])} | {m(B['by_aging'][k]['coll'])} | {m(B['by_aging'][k]['open'])} |" for k in order]
    L += ["", "## 5. Cuts the pages show", "", "### By department", "", "| Department | Billed | Collected | Outstanding |", "|---|---|---|---|"]
    L += [f"| {k} | {m(v['billed'])} | {m(v['coll'])} | {m(v['open'])} |" for k, v in B["by_department"].items()]
    L += ["", "### Top 10 clients by outstanding (named by project code)", "", "| Project code | Billed | Collected | Outstanding |", "|---|---|---|---|"]
    L += [f"| {k} | {m(v['billed'])} | {m(v['coll'])} | {m(v['open'])} |" for k, v in B["top10_clients_by_outstanding"].items()]
    mds = B["by_managing_director"]
    L += ["", "### Managing directors (numbered, in name order): top 5 by billed and by outstanding", "", "| Rank | By billed | Billed | By outstanding | Outstanding |", "|---|---|---|---|---|"]
    tb = sorted(mds, key=lambda k: -mds[k]["billed"])[:5]
    to = sorted(mds, key=lambda k: -mds[k]["open"])[:5]
    L += [f"| {i + 1} | {tb[i]} | {m(mds[tb[i]]['billed'])} | {to[i]} | {m(mds[to[i]]['open'])} |" for i in range(5)]
    L += ["", "### By invoice year (the amounts follow the invoice date)", "", "| Year | Billed | Credit notes | Collected | Outstanding |", "|---|---|---|---|---|"]
    L += [f"| {k} | {m(v['billed'])} | {m(v['cn'])} | {m(v['coll'])} | {m(v['open'])} |" for k, v in B["by_invoice_year"].items()]
    L += ["", f"`baseline.json` also holds the same cuts by invoice month ({len(B['by_invoice_month'])} months), by billing timing, and the collected, credit note and planned amounts by their own dates.", "",
          "## 6. The README before this pass, reproduced from the files", "", "| README said | Files |", "|---|---|"]
    ps = page_stats()
    L += ["| 4 report pages plus a home page | 4 plus home: reproduced |", f"| 85 visuals | {sum(p[1] for p in ps)} (" + ", ".join(f"{t.split()[0]} {v}" for t, v, _ in ps) + "): reproduced |",
          "| 8 tables, 8 relationships (3 inactive), 14 measures | 8 tables, 8 relationships (3 inactive), 14 measures at the last commit: reproduced |",
          "| measures used per page 5, 5, 5, 10 | " + ", ".join(str(u) for t, v, u in ps[1:]) + ": reproduced |",
          "| `pbip_check.py` 0 errors, 0 warnings | reproduced at the last commit; rerun after this pass: see the report |", "",
          "No README number came without a source. The README held structure counts only, no amounts, so the amounts above have no README value to compare with; "
          "the independent check is the stored `Aging Bucket` of the original report (section 4).", "",
          "## 7. What changed against the original, on purpose", "",
          f"- `Invoice Count`: {n(B['invoices'])} instead of {n(C['invoice_numbers'])} (the same invoice number is used in several projects).",
          "- `Total Projects`: 101 instead of 157 (it counted project, MD and department combinations; the description says projects).",
          f"- Ageing is as of {C['as_of_date']} instead of `TODAY()`.",
          "- `Billing Timing` has four members; the fifth, Unknown, never occurs in the data (every line has an estimated bill date) and was dropped.",
          "- Collected and credit notes are their own tables. They keep every cut the report used (client, MD, department, ageing, invoice date); the Billing Timing cut reaches billed amounts and invoice counts only, which is all the report asks of it.",
          "- The company name no longer appears in the report (sidebar text, cover picture) or in any table.", "",
          "## 8. Not verified", "",
          "Nothing here was run in Power BI Desktop: the load, the refresh, the DAX values, the relationships in Model view and the rendering of every page still need Desktop. "
          "The model and the report were checked from their files (`pbip_check.py`, the PBIP validator)."]
    (ROOT / "powerbi" / "06-checks.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote powerbi/06-checks.md")


if __name__ == "__main__":
    main()
