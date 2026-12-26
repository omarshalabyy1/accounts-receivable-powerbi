"""The model, as data: tables, columns, measures, relationships. build_model.py writes the TMDL, the diagram and the docs from it."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER_PLACEHOLDER = "C:\\Path\\To\\accounts-receivable-powerbi\\output\\"


def c(name, dtype, desc, **kw):
    return dict(name=name, dtype=dtype, desc=desc, **kw)


def key(name, desc, suffix=None, **kw):
    if suffix is None:
        suffix = " Hidden: only joins and sorts." if kw.get("isKey") else " Hidden: use the columns of the table it points to."
    return c(name, "int64", desc + suffix, hidden=True, m_type="Int64.Type", **kw)


MONEY = "\\$#,0.00;(\\$#,0.00);\\$#,0.00"
DATE = "dd mmm yyyy"

BILLING_LINE = dict(
    name="Billing Line", role="Fact", kind="csv", file="fact_billing_line.csv",
    desc="One row per billing line: one milestone of a project's billing plan. A line is planned, then invoiced, then ends open, credited "
         "or collected. Holds the planned and billed amounts, the open balance and the ageing. Receipts and credit notes sit in their own tables.",
    columns=[
        key("Billing Line Key", "Surrogate key of the billing line, numbered in source row order (the source has no line number, and some rows repeat another row exactly, so the order is the only key).", source="billing_line_key", isKey=True),
        key("Client Key", "Key of the client this line belongs to.", source="client_key"),
        key("MD Department Key", "Key of the managing director and department responsible for this line.", source="md_dept_key"),
        key("Aging Key", "Key of the ageing band the line falls in as of the report date.", source="aging_key"),
        key("Billing Timing Key", "Key of the billing timing of the line.", source="billing_timing_key"),
        key("Invoice Key", "Identifies the invoice (project plus invoice number) the line belongs to; empty until the line is invoiced. The Invoice Count measure counts it.", source="invoice_key", suffix=" Hidden: use the Invoice Count measure."),
        c("Invoice Number", "string", "Invoice number as issued; empty until the line is invoiced. The same number is used in more than one project, so count invoices with Invoice Count, not by number.", source="invoice_number", m_type="type text"),
        c("Estimated Bill Date", "dateTime", "Day the line was planned to be billed. Joins to Date as an inactive relationship. Hidden: use Date.", source="estimated_bill_date", m_type="type date", hidden=True, fmt=DATE),
        c("Invoice Date", "dateTime", "Day the line was invoiced; empty until invoiced. Joins to Date (active), so every amount follows the invoice date. Hidden: use Date.", source="invoice_date", m_type="type date", hidden=True, fmt=DATE),
        c("Planned Amount", "double", "Billing planned for the line, including VAT/GST. Hidden: use the Total Planned Billing Amount measure.", source="planned_amount", m_type="type number", hidden=True),
        c("Billed Amount", "double", "Invoiced amount including VAT/GST, before credit notes; empty until invoiced. Hidden: use the Total Billed Amount measure.", source="billed_amount", m_type="type number", hidden=True),
        c("Open Balance", "double", "Billed amount not yet collected or credited, as stored in the source. Equals billed minus credit note minus collected on every line. Hidden: use the Total Outstanding Amount measure.", source="open_balance", m_type="type number", hidden=True),
        c("Overdue Days", "int64", "Days from the due date (invoice date plus the client's payment days) to the day the line was settled by a receipt or credit note, or to the report date while it is open. Negative means paid early; empty until invoiced.", source="overdue_days", m_type="Int64.Type", hidden=True, fmt="0"),
        c("Billing Delay Days", "int64", "Days from the planned bill date to the invoice date; negative means billed early; empty until invoiced.", source="billing_delay_days", m_type="Int64.Type", hidden=True, fmt="0"),
    ])

RECEIPT = dict(
    name="Receipt", role="Fact", kind="csv", file="fact_receipt.csv",
    desc="One row per receipt applied to a billing line: the cash that settled it. A line has at most one receipt and it covers the whole billed "
         "amount; one receipt number can settle several lines, so a row is a receipt applied to a line.",
    columns=[
        key("Receipt Key", "Surrogate key of the receipt row.", source="receipt_key", isKey=True),
        key("Billing Line Key", "The billing line this receipt settled. Not a relationship: the facts share dimensions instead. Hidden: kept to trace the row back to its line.", source="billing_line_key", suffix=""),
        key("Client Key", "Key of the client of the line.", source="client_key"),
        key("MD Department Key", "Key of the managing director and department of the line.", source="md_dept_key"),
        key("Aging Key", "Key of the ageing band of the line.", source="aging_key"),
        c("Invoice Date", "dateTime", "Invoice date of the line the receipt settled. Joins to Date (active), so collections follow the invoice date like every other amount. Hidden: use Date.", source="invoice_date", m_type="type date", hidden=True, fmt=DATE),
        c("Receipt Date", "dateTime", "Day the cash was received. Joins to Date as an inactive relationship, used by Collected by Receipt Date. Hidden: use Date.", source="receipt_date", m_type="type date", hidden=True, fmt=DATE),
        c("Receipt Number", "string", "Receipt (transfer) reference as recorded. One number can appear on several rows.", source="receipt_number", m_type="type text"),
        c("Collected Amount", "double", "Cash received for the line, including VAT/GST. Hidden: use the Total Collected Amount measure.", source="collected_amount", m_type="type number", hidden=True),
    ])

CREDIT_NOTE = dict(
    name="Credit Note", role="Fact", kind="csv", file="fact_credit_note.csv",
    desc="One row per credit note applied to a billing line. A credited line is credited for its whole billed amount and has no receipt; one credit "
         "note number can cover several lines.",
    columns=[
        key("Credit Note Key", "Surrogate key of the credit note row.", source="credit_note_key", isKey=True),
        key("Billing Line Key", "The billing line this credit note reversed. Not a relationship: the facts share dimensions instead. Hidden: kept to trace the row back to its line.", source="billing_line_key", suffix=""),
        key("Client Key", "Key of the client of the line.", source="client_key"),
        key("MD Department Key", "Key of the managing director and department of the line.", source="md_dept_key"),
        key("Aging Key", "Key of the ageing band of the line.", source="aging_key"),
        c("Invoice Date", "dateTime", "Invoice date of the credited line. Joins to Date (active), so credit notes follow the invoice date like every other amount. Hidden: use Date.", source="invoice_date", m_type="type date", hidden=True, fmt=DATE),
        c("Credit Note Date", "dateTime", "Day the credit note was issued. Joins to Date as an inactive relationship, used by Credit Notes by Credit Note Date. Hidden: use Date.", source="credit_note_date", m_type="type date", hidden=True, fmt=DATE),
        c("Credit Note Number", "string", "Credit note reference as issued. One number can appear on several rows.", source="credit_note_number", m_type="type text"),
        c("Credit Note Amount", "double", "Amount credited, including VAT/GST. Hidden: use the Total Credit Note Amount measure.", source="credit_note_amount", m_type="type number", hidden=True),
    ])

CLIENT = dict(
    name="Client", role="Dimension", kind="csv", file="dim_client.csv",
    desc="One row per client. A client has exactly one project code, so Client and Project are one table. Filters the three facts.",
    columns=[
        key("Client Key", "Surrogate key of the client.", source="client_key", isKey=True),
        c("Client Name", "string", "Name of the client.", source="client_name", m_type="type text"),
        c("Project Code", "string", "Code of the client's project. One code per client.", source="project_code", m_type="type text"),
        c("Payment Days", "int64", "Payment terms agreed with the client, in days from invoice submission. The same for every line of the client.", source="payment_days", m_type="Int64.Type", fmt="0"),
    ])

MD_DEPARTMENT = dict(
    name="MD Department", role="Dimension", kind="csv", file="dim_md_department.csv",
    desc="One row per managing director and department. It is not a hierarchy with the MD below the department: three MDs work in several "
         "departments, so each MD and department pair is a row. Filters the three facts.",
    hierarchy=("Department Hierarchy", ["Department", "Managing Director"]),
    columns=[
        key("MD Department Key", "Surrogate key of the pair.", source="md_dept_key", isKey=True),
        c("Managing Director", "string", "Managing director responsible for the billing line. The same name repeats once for each department the MD works in.", source="managing_director", m_type="type text"),
        c("Department", "string", "Department the managing director bills under.", source="department", m_type="type text"),
    ])

AGING = dict(
    name="Aging", role="Dimension", kind="csv", file="dim_aging.csv",
    desc="Ageing bands for days past due, from No Due Date (not invoiced) to Above 1 Year Late, with a risk label for each; sorted by band.",
    columns=[
        key("Aging Key", "Surrogate key of the band, also the sort order.", source="aging_key", isKey=True),
        c("Aging Bucket", "string", "Band of days past due, for example 31-60 Days Late.", source="aging_bucket", m_type="type text", sort_by="Aging Key"),
        c("Aging Analysis", "string", "Risk label of the band: Current, Past Due, Overdue, High Risk, Critical or Bad Debt.", source="aging_analysis", m_type="type text", sort_by="Aging Key"),
    ])

TIMING = dict(
    name="Billing Timing", role="Dimension", kind="csv", file="dim_billing_timing.csv",
    desc="How an invoice compared with its planned bill date: Early, On Time, Delay, or No Invoice for a line not yet invoiced.",
    columns=[
        key("Billing Timing Key", "Surrogate key of the timing, also the sort order.", source="billing_timing_key", isKey=True),
        c("Timing", "string", "Early, On Time, Delay or No Invoice.", source="billing_timing", m_type="type text", sort_by="Billing Timing Key"),
    ])

DATE_T = dict(name="Date", role="Dimension", kind="calculated", desc="Calendar, one row per day, marked as the date table. One table plays four roles: invoice date (active) and estimated bill date, receipt date and credit note date (inactive).",
              columns=[c("Date", "dateTime", "", isKey=True), c("Year", "int64", ""), c("MonthNo", "int64", ""), c("Month", "string", ""),
                       c("QuarterNo", "int64", ""), c("Quarter", "string", ""), c("Day", "int64", ""), c("Year Month", "string", ""),
                       c("Year Month Sort", "int64", "", hidden=True)])
METRIC = dict(name="Metric", role="Parameter", kind="existing", desc="Field parameter that switches the charts between collected and outstanding amounts.",
              columns=[c("Metric", "string", ""), c("Metric Fields", "string", "", hidden=True), c("Metric Order", "int64", "", hidden=True)])
MEASURES = dict(name="_Measures", role="Measures", kind="existing", desc="Holds the measures of the report. It has no data.",
                columns=[])

TABLES = [BILLING_LINE, RECEIPT, CREDIT_NOTE, DATE_T, CLIENT, MD_DEPARTMENT, AGING, TIMING, METRIC, MEASURES]

# (from table, from column, to table, to column, active)
RELS = []
for f in ("Billing Line", "Receipt", "Credit Note"):
    RELS += [(f, "Client Key", "Client", "Client Key", True), (f, "MD Department Key", "MD Department", "MD Department Key", True),
             (f, "Aging Key", "Aging", "Aging Key", True), (f, "Invoice Date", "Date", "Date", True)]
    if f == "Billing Line":
        RELS += [(f, "Billing Timing Key", "Billing Timing", "Billing Timing Key", True), (f, "Estimated Bill Date", "Date", "Date", False)]
    elif f == "Receipt":
        RELS += [(f, "Receipt Date", "Date", "Date", False)]
    else:
        RELS += [(f, "Credit Note Date", "Date", "Date", False)]

EXPR = "'Billing Line'"
MEASURE_LIST = [
    # name, folder, format, description, DAX
    ("Total Billed Amount", "Billing", MONEY, "Invoiced amount including VAT/GST, before credit notes.", "SUM ( 'Billing Line'[Billed Amount] )"),
    ("Total Credit Note Amount", "Billing", MONEY, "Credit notes issued, including VAT/GST.", "SUM ( 'Credit Note'[Credit Note Amount] )"),
    ("Total Actual Billing Amount", "Billing", MONEY, "Billed amount net of credit notes.", "[Total Billed Amount] - [Total Credit Note Amount]"),
    ("Total Planned Billing Amount", "Billing", MONEY, "Billing planned for the estimated bill date.", "SUM ( 'Billing Line'[Planned Amount] )"),
    ("Invoice Count", "Billing", "0", "Number of distinct invoices in the current filter context. An invoice is a project and an invoice number, because the same number is used in more than one project.", "DISTINCTCOUNTNOBLANK ( 'Billing Line'[Invoice Key] )"),
    ("Total Collected Amount", "Collections", MONEY, "Cash received against invoices.", "SUM ( Receipt[Collected Amount] )"),
    ("Total Outstanding Amount", "Collections", MONEY, "Amount billed and not yet collected or credited.", "SUM ( 'Billing Line'[Open Balance] )"),
    ("Collection Efficiency", "Collections", "0.00%;-0.00%;0.00%", "Collected amount as a share of actual billing.", "DIVIDE ( [Total Collected Amount], [Total Actual Billing Amount] )"),
    ("Collected by Receipt Date", "Collections", MONEY, "Cash by the date it was received (uses the inactive Receipt Date relationship); the other measures follow the invoice date.", "CALCULATE ( [Total Collected Amount], USERELATIONSHIP ( Receipt[Receipt Date], 'Date'[Date] ) )"),
    ("Credit Notes by Credit Note Date", "Collections", MONEY, "Credit notes by the date they were issued (uses the inactive Credit Note Date relationship).", "CALCULATE ( [Total Credit Note Amount], USERELATIONSHIP ( 'Credit Note'[Credit Note Date], 'Date'[Date] ) )"),
    ("MD Billing Rank", "Ranking", "0", "Rank of each managing director by billed amount (1 = highest).", "RANKX ( ALL ( 'MD Department'[Managing Director] ), [Total Billed Amount], , DESC )"),
    ("MD Outstanding Rank", "Ranking", "0", "Rank of each managing director by outstanding amount (1 = highest).", "RANKX ( ALL ( 'MD Department'[Managing Director] ), [Total Outstanding Amount], , DESC )"),
    ("Total Projects", "Counts", "0", "Number of distinct projects (project codes) in the current filter context.", "COUNTROWS ( SUMMARIZE ( 'Billing Line', Client[Project Code] ) )"),
    ("Number of MDs", "Counts", "0", "Number of distinct managing directors in the current filter context.", "COUNTROWS ( SUMMARIZE ( 'Billing Line', 'MD Department'[Managing Director] ) )"),
]

# top-left corner of every table in the diagram: facts in the middle, dimensions around them
POS = {"Credit Note": (60, 560), "Billing Line": (610, 520), "Receipt": (1200, 560),
       "Client": (140, 100), "Date": (780, 100), "MD Department": (1400, 100),
       "Aging": (700, 990), "Billing Timing": (1030, 990), "Metric": (1560, 990), "_Measures": (1860, 990)}
FACTS = ("Billing Line", "Receipt", "Credit Note")


def checks():
    return json.loads((ROOT / "output" / "checks.json").read_text(encoding="utf-8"))
