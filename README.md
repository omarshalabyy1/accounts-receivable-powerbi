<p align="center"><img src="docs/header.svg" width="100%" alt="Accounts Receivable Power BI: 4 analysis pages, 14 measures, 10 tables with 3 fact tables"></p>

<p align="center">
<img src="https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black" alt="Power BI">
<img src="https://img.shields.io/badge/DAX-0E1630?style=for-the-badge" alt="DAX">
<img src="https://img.shields.io/badge/Power_Query-2563EB?style=for-the-badge" alt="Power Query">
<img src="https://img.shields.io/badge/TMDL_+_PBIR-1E293B?style=for-the-badge" alt="TMDL and PBIR project">
</p>

### Billed, collected and still owed, by client, project and age, in one report.

## The problem

Invoices, credit notes and receipts sit in one flat sheet. Every week finance asks the same things: who owes us, how late is it, and which managing director or department is responsible.

## 🛠️ The solution

1. **A pipeline** (`analysis/prepare.py`) reads the sheet once, splits every row into what happened to it (billed, credited or collected), works out the ageing as of one fixed date and writes one clean file per table.
2. **A constellation model**: three fact tables (`Billing Line`, `Receipt`, `Credit Note`) sharing five dimensions (Date, Client, MD Department, Aging, Billing Timing). Every table has a description; keys are hidden.
3. **14 DAX measures** in one `_Measures` table, in four folders, each with a description.
4. **4 report pages** with a drawn background, a sidebar of navigation buttons and one question each.

## 📈 The result

| What | Count |
|---|---|
| Report pages (plus a home page) | 4 |
| Visuals, including buttons and text boxes | 85 |
| Tables in the model | 10 (3 facts, 5 dimensions, a field parameter, a measures table) |
| Relationships | 16, one filter direction, 3 of them inactive (extra dates) |
| Measures | 14, every one with a description |
| Source rows | 1,052 billing lines, 844 of them settled by a receipt and 34 by a credit note |
| Model check (`pbip_check.py`) | 0 errors, 0 warnings |
| Not yet confirmed | Opened and refreshed in Power BI Desktop: the numbers in [powerbi/06-checks.md](powerbi/06-checks.md) come from a script, not from Desktop |

| Page | Question it answers | Visuals | Measures used |
|---|---|---|---|
| Home | Where do I go? Four tiles open the four analysis pages. | 4 | none |
| AR Overview | How much is billed, collected and still outstanding? | 22 | 5 |
| Invoice and Payment Analysis | How do invoices turn into cash, and how long do they stay open? | 19 | 5 |
| Client Analysis | How does each client bill, pay and age? | 19 | 5 |
| Project MD&Department | Which MDs and departments bill and collect best? | 21 | 10 |

## 🏗️ For engineers

How the data moves, from the sheet to the pages. The boxes and counts are read from the project files.

![Data flow of the Accounts Receivable Power BI project: the receivables data file is read by one pipeline script; Power Query reads the clean CSV files; the data model has three fact tables, five dimension tables, a Metric field parameter and 14 measures; the measures feed 5 report pages.](docs/data-flow.drawio.svg)

### Data model

![Data model: Billing Line, Receipt and Credit Note in the middle, Date, Client and MD Department above, Aging and Billing Timing below, 16 relationships](docs/star-schema.drawio.svg)

| Table | Role | Grain, in one line | Rows |
|---|---|---|---|
| `Billing Line` | Fact | One row per billing line: one milestone of a project's billing plan, whether planned, invoiced, open, credited or collected (a transaction row that is updated as the line moves along, with one date per milestone). | 1,052 |
| `Receipt` | Fact | One row per receipt applied to a billing line: the cash that settled it. | 844 |
| `Credit Note` | Fact | One row per credit note applied to a billing line. | 34 |
| `Date` | Dimension | One row per calendar day, from 1 January of the first year to 31 December of the last year of the four date columns. | 2,557 |
| `Client` | Dimension | One row per client (a client has exactly one project code). | 101 |
| `MD Department` | Dimension | One row per managing director and department pair. | 29 |
| `Aging` | Dimension | One row per ageing band of days past due. | 8 |
| `Billing Timing` | Dimension | One row per billing timing: Early, On Time, Delay, No Invoice. | 4 |
| `Metric` | Field parameter | One row per choice of the field parameter. | 2 |
| `_Measures` | Measures | No rows: holds the measures only. |  |

Every relationship runs from a dimension to a fact in one direction. `Date` has two per fact: the invoice date is active, the estimated bill date (`Billing Line`), receipt date (`Receipt`) and credit note date (`Credit Note`) are inactive and used only through `USERELATIONSHIP`. The reasoning, the relationship table and what the data does not support (no bridge, no invoice header, no normalized MD hierarchy) are in [powerbi/02-model.md](powerbi/02-model.md); the numbers the pages must show are in [powerbi/06-checks.md](powerbi/06-checks.md).

### DAX measures

After the model come the measures. All of them sit in `_Measures`, grouped by topic.

#### Billing

**Total Billed Amount**: Invoiced amount including VAT/GST, before credit notes.

```dax
Total Billed Amount =
SUM ( 'Billing Line'[Billed Amount] )
```

**Total Credit Note Amount**: Credit notes issued, including VAT/GST.

```dax
Total Credit Note Amount =
SUM ( 'Credit Note'[Credit Note Amount] )
```

**Total Actual Billing Amount**: Billed amount net of credit notes.

```dax
Total Actual Billing Amount =
[Total Billed Amount] - [Total Credit Note Amount]
```

**Total Planned Billing Amount**: Billing planned for the estimated bill date.

```dax
Total Planned Billing Amount =
SUM ( 'Billing Line'[Planned Amount] )
```

**Invoice Count**: Number of distinct invoices in the current filter context. An invoice is a project and an invoice number, because the same number is used in more than one project.

```dax
Invoice Count =
DISTINCTCOUNTNOBLANK ( 'Billing Line'[Invoice Key] )
```

#### Collections

**Total Collected Amount**: Cash received against invoices.

```dax
Total Collected Amount =
SUM ( Receipt[Collected Amount] )
```

**Total Outstanding Amount**: Amount billed and not yet collected or credited.

```dax
Total Outstanding Amount =
SUM ( 'Billing Line'[Open Balance] )
```

**Collection Efficiency**: Collected amount as a share of actual billing.

```dax
Collection Efficiency =
DIVIDE ( [Total Collected Amount], [Total Actual Billing Amount] )
```

**Collected by Receipt Date**: Cash by the date it was received (uses the inactive Receipt Date relationship); the other measures follow the invoice date.

```dax
Collected by Receipt Date =
CALCULATE ( [Total Collected Amount], USERELATIONSHIP ( Receipt[Receipt Date], 'Date'[Date] ) )
```

**Credit Notes by Credit Note Date**: Credit notes by the date they were issued (uses the inactive Credit Note Date relationship).

```dax
Credit Notes by Credit Note Date =
CALCULATE ( [Total Credit Note Amount], USERELATIONSHIP ( 'Credit Note'[Credit Note Date], 'Date'[Date] ) )
```

#### Ranking

**MD Billing Rank**: Rank of each managing director by billed amount (1 = highest).

```dax
MD Billing Rank =
RANKX ( ALL ( 'MD Department'[Managing Director] ), [Total Billed Amount], , DESC )
```

**MD Outstanding Rank**: Rank of each managing director by outstanding amount (1 = highest).

```dax
MD Outstanding Rank =
RANKX ( ALL ( 'MD Department'[Managing Director] ), [Total Outstanding Amount], , DESC )
```

#### Counts

**Total Projects**: Number of distinct projects (project codes) in the current filter context.

```dax
Total Projects =
COUNTROWS ( SUMMARIZE ( 'Billing Line', Client[Project Code] ) )
```

**Number of MDs**: Number of distinct managing directors in the current filter context.

```dax
Number of MDs =
COUNTROWS ( SUMMARIZE ( 'Billing Line', 'MD Department'[Managing Director] ) )
```

## Open it

1. Put the data in `data/input/` (see [data/input/README.md](data/input/README.md)) and run `python run.py`. It writes the clean tables to `output/`, checks them against the baseline and rewrites the docs.
2. Open `Power BI Project #3-Accounts Receivable Analysis-restyled.pbip` in Power BI Desktop (PBIP with TMDL and PBIR enabled).
3. In **Transform data**, **Manage parameters**, set `DataFolder` to the full path of the `output\` folder, with a closing backslash, then refresh. The file keeps a placeholder so that no personal path is committed.

## Data

One sheet of billing lines: client, project, planned and billed amounts, credit notes and receipts, and their dates (1,052 rows). It is not included. Ageing is worked out as of 2025-03-29 (`config/project.json`), one explicit date, so the numbers do not change with the day the report is refreshed.
