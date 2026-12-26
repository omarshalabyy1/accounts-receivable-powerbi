# 2. Model

**Process and grain (M1).** One business process: a project is billed in milestones and each billed milestone is then collected or credited. `Billing Line` is one row per billing line. `Receipt` is one row per receipt applied to a line and `Credit Note` one row per credit note applied to a line. The three facts share `Client`, `MD Department`, `Aging` and `Date`.

![Data model: Billing Line, Receipt and Credit Note in the middle; Date, Client and MD Department above them; Aging and Billing Timing below; 16 relationships, 3 of them inactive date roles](../docs/star-schema.drawio.svg)

The diagram is `docs/star-schema.drawio.svg` (editable in app.diagrams.net). `diagramLayout.json` opens Model view in the same arrangement, facts in the middle, dimensions around them. Both are written by `powerbi/build_model.py` from `powerbi/spec.py`, the same list that writes the TMDL.

## Tables and grain

| Table | Kind | Grain | Rows |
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

9 data tables and `_Measures` (14 measures in four display folders: Billing, Collections, Ranking, Counts). Row counts are the ones `analysis/prepare.py` wrote to `output/checks.json` (`Date` is calculated).

## Relationships

16 relationships, 13 active and 3 inactive. All many to one, single direction, filtering from the dimension to the fact. No bridge, no bidirectional filter.

| From (many) | To (one) | Cardinality | Direction | Active |
|---|---|---|---|---|
| `Billing Line`[Client Key] | `Client`[Client Key] | many to one | single, one to many | yes |
| `Billing Line`[MD Department Key] | `MD Department`[MD Department Key] | many to one | single, one to many | yes |
| `Billing Line`[Aging Key] | `Aging`[Aging Key] | many to one | single, one to many | yes |
| `Billing Line`[Invoice Date] | `Date`[Date] | many to one | single, one to many | yes |
| `Billing Line`[Billing Timing Key] | `Billing Timing`[Billing Timing Key] | many to one | single, one to many | yes |
| `Billing Line`[Estimated Bill Date] | `Date`[Date] | many to one | single, one to many | no |
| `Receipt`[Client Key] | `Client`[Client Key] | many to one | single, one to many | yes |
| `Receipt`[MD Department Key] | `MD Department`[MD Department Key] | many to one | single, one to many | yes |
| `Receipt`[Aging Key] | `Aging`[Aging Key] | many to one | single, one to many | yes |
| `Receipt`[Invoice Date] | `Date`[Date] | many to one | single, one to many | yes |
| `Receipt`[Receipt Date] | `Date`[Date] | many to one | single, one to many | no |
| `Credit Note`[Client Key] | `Client`[Client Key] | many to one | single, one to many | yes |
| `Credit Note`[MD Department Key] | `MD Department`[MD Department Key] | many to one | single, one to many | yes |
| `Credit Note`[Aging Key] | `Aging`[Aging Key] | many to one | single, one to many | yes |
| `Credit Note`[Invoice Date] | `Date`[Date] | many to one | single, one to many | yes |
| `Credit Note`[Credit Note Date] | `Date`[Date] | many to one | single, one to many | no |

Filter paths: a filter on `Client`, `MD Department` or `Aging` reaches all three facts directly, and so does `Date` through the invoice date. `Billing Timing` reaches `Billing Line` only. No two tables are joined by two active paths, and no fact reaches another fact.

## Date as a role-playing dimension (M5)

`Date` is one table with four roles. Every fact joins on its **invoice date** (active), so billed, credit note, collected and outstanding amounts all answer the same question: what happened to the invoices raised in this period. That is what the original report did, and it keeps Collection Efficiency at or below 100%. The other milestone dates are inactive roles used by `USERELATIONSHIP`: `Billing Line`[Estimated Bill Date], `Receipt`[Receipt Date] (`Collected by Receipt Date`) and `Credit Note`[Credit Note Date] (`Credit Notes by Credit Note Date`). `Receipt` and `Credit Note` carry the invoice date of their line so that this works without a relationship between facts.

## The many-to-many (M6): none left to model

Receipts and invoices look many-to-many at document level: one receipt number settles up to 12 lines, and a few invoices have more than one receipt. At line level there is nothing left: each of the 1,052 lines has at most one receipt (a receipt covers the whole billed amount on all 844 receipt rows) and at most one credit note (the whole billed amount on all 34 credit note rows), never both. `Receipt` and `Credit Note` are the resolving facts, each row an application of a document to a line, so no bridge table is needed. `analysis/prepare.py` stops if a line ever gets both, or a part payment.

## What the data supports, and what I left out

- **Header and line (M3): not split.** The natural header is the invoice, but an invoice number is not a key: 597 numbers, 98 of them used in two to four projects with different dates; a project and a number give 705 invoices, and 8 of those have lines with different invoice dates. A header table would hold nothing but the number (payment terms belong to the client, and every attribute that varies is on the line). So the invoice stays a column on the line (`Invoice Number`, degenerate) plus a hidden `Invoice Key` for counting; the grain of the fact is the line.
- **Hierarchy (M4): not normalized.** Department > MD > project is not a tree in this data. 30 of the 101 projects are billed under more than one MD and department, and 3 of the 22 MDs work in 2 to 5 departments. A chain of Department, MD and Project tables would drop or double rows. `MD Department` holds one row per MD and department pair (29) and has a Department > Managing Director hierarchy. `Client` and project are the same table: each client has one project code.
- **Small repeating attributes (M7):** `Aging` and `Billing Timing` are their own tables with integer keys. Payment terms stay a column of `Client`: nothing slices by them and they are the same for every line of a client.
- **Unknown member (M8): not added.** Every line has a client, an MD and department, an ageing band and a billing timing, so no key is empty. `Invoice Key` and the invoice date are empty on the 106 lines not yet invoiced, which is true (they have no invoice), and the report counts them as `No Due Date` and `No Invoice`. An Unknown row would only add an empty entry to every slicer.
- **Billing Timing: Unknown dropped.** The original table had a fifth member that never occurs (every line has an estimated bill date).
- **Dropped from the original:** `Entity Name (Data)` as a flat table (now three facts), the calculated `Project` and `Client` tables (now loaded dimensions), the composite `Project Key` text key, the `Project Hierarchy`, the company name column (one value, used by nothing), and the calculated columns for ageing and billing timing (the pipeline computes them once, with one explicit as-of date).
- **Not added:** a payment terms table, an invoice table, a status table, a customer-versus-project split: the data has no second attribute to put in them.

## Why each table stays (M10)

| Table | Measures that use it | Visuals that use it |
|---|---|---|
| `Billing Line` | 4 | 4 |
| `Receipt` | 2 | 0 |
| `Credit Note` | 2 | 0 |
| `Date` | 2 | 5 |
| `Client` | 1 | 6 |
| `MD Department` | 3 | 10 |
| `Aging` | 0 | 6 |
| `Billing Timing` | 0 | 1 |
| `Metric` | 0 | 3 |
| `_Measures` | 0 | 35 |

`_Measures` is used by every card and chart (its visual count is the number of visuals with a measure). `Date` is used by the date hierarchy visuals and by the relationships of all three facts. `Billing Timing` feeds one chart. A table with 0 and 0 would have to go; none is.

## Trade-off

The original had one hop from the fact to every attribute. This model has one hop from each of the three facts to every dimension, but the report asks more of it: three fact tables instead of one, and sixteen relationships instead of eight. Collected and credit note amounts now live where the events live, so a receipt or a credit note can be counted, dated and sliced without a half-empty column on every other row. No speed claim is made: nothing was timed, and the data is small (1,052 lines).

## Audit before this pass (S2)

The restyled project had 8 tables and 8 relationships (3 inactive). Gaps against M1 to M13, all closed above or explained: one flat fact with four date roles (M2, M3); invoice, credit note and receipt mixed in one row; no surrogate keys, composite text key for the project, ageing and timing as calculated columns on the fact (M8); calculated dimensions (`Client`, `Project`) instead of loaded tables; columns and tables without descriptions (M11); an absolute path to a workbook on another machine; `TODAY()` in the ageing.

## Tables

### Billing Line

One row per billing line: one milestone of a project's billing plan. A line is planned, then invoiced, then ends open, credited or collected. Holds the planned and billed amounts, the open balance and the ageing. Receipts and credit notes sit in their own tables.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Billing Line Key | int64 | yes | Surrogate key of the billing line, numbered in source row order (the source has no line number, and some rows repeat another row exactly, so the order is the only key). Hidden: only joins and sorts. |
| Client Key | int64 | yes | Key of the client this line belongs to. Hidden: use the columns of the table it points to. |
| MD Department Key | int64 | yes | Key of the managing director and department responsible for this line. Hidden: use the columns of the table it points to. |
| Aging Key | int64 | yes | Key of the ageing band the line falls in as of the report date. Hidden: use the columns of the table it points to. |
| Billing Timing Key | int64 | yes | Key of the billing timing of the line. Hidden: use the columns of the table it points to. |
| Invoice Key | int64 | yes | Identifies the invoice (project plus invoice number) the line belongs to; empty until the line is invoiced. The Invoice Count measure counts it. Hidden: use the Invoice Count measure. |
| Invoice Number | string |  | Invoice number as issued; empty until the line is invoiced. The same number is used in more than one project, so count invoices with Invoice Count, not by number. |
| Estimated Bill Date | dateTime | yes | Day the line was planned to be billed. Joins to Date as an inactive relationship. Hidden: use Date. |
| Invoice Date | dateTime | yes | Day the line was invoiced; empty until invoiced. Joins to Date (active), so every amount follows the invoice date. Hidden: use Date. |
| Planned Amount | double | yes | Billing planned for the line, including VAT/GST. Hidden: use the Total Planned Billing Amount measure. |
| Billed Amount | double | yes | Invoiced amount including VAT/GST, before credit notes; empty until invoiced. Hidden: use the Total Billed Amount measure. |
| Open Balance | double | yes | Billed amount not yet collected or credited, as stored in the source. Equals billed minus credit note minus collected on every line. Hidden: use the Total Outstanding Amount measure. |
| Overdue Days | int64 | yes | Days from the due date (invoice date plus the client's payment days) to the day the line was settled by a receipt or credit note, or to the report date while it is open. Negative means paid early; empty until invoiced. |
| Billing Delay Days | int64 | yes | Days from the planned bill date to the invoice date; negative means billed early; empty until invoiced. |

### Receipt

One row per receipt applied to a billing line: the cash that settled it. A line has at most one receipt and it covers the whole billed amount; one receipt number can settle several lines, so a row is a receipt applied to a line.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Receipt Key | int64 | yes | Surrogate key of the receipt row. Hidden: only joins and sorts. |
| Billing Line Key | int64 | yes | The billing line this receipt settled. Not a relationship: the facts share dimensions instead. Hidden: kept to trace the row back to its line. |
| Client Key | int64 | yes | Key of the client of the line. Hidden: use the columns of the table it points to. |
| MD Department Key | int64 | yes | Key of the managing director and department of the line. Hidden: use the columns of the table it points to. |
| Aging Key | int64 | yes | Key of the ageing band of the line. Hidden: use the columns of the table it points to. |
| Invoice Date | dateTime | yes | Invoice date of the line the receipt settled. Joins to Date (active), so collections follow the invoice date like every other amount. Hidden: use Date. |
| Receipt Date | dateTime | yes | Day the cash was received. Joins to Date as an inactive relationship, used by Collected by Receipt Date. Hidden: use Date. |
| Receipt Number | string |  | Receipt (transfer) reference as recorded. One number can appear on several rows. |
| Collected Amount | double | yes | Cash received for the line, including VAT/GST. Hidden: use the Total Collected Amount measure. |

### Credit Note

One row per credit note applied to a billing line. A credited line is credited for its whole billed amount and has no receipt; one credit note number can cover several lines.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Credit Note Key | int64 | yes | Surrogate key of the credit note row. Hidden: only joins and sorts. |
| Billing Line Key | int64 | yes | The billing line this credit note reversed. Not a relationship: the facts share dimensions instead. Hidden: kept to trace the row back to its line. |
| Client Key | int64 | yes | Key of the client of the line. Hidden: use the columns of the table it points to. |
| MD Department Key | int64 | yes | Key of the managing director and department of the line. Hidden: use the columns of the table it points to. |
| Aging Key | int64 | yes | Key of the ageing band of the line. Hidden: use the columns of the table it points to. |
| Invoice Date | dateTime | yes | Invoice date of the credited line. Joins to Date (active), so credit notes follow the invoice date like every other amount. Hidden: use Date. |
| Credit Note Date | dateTime | yes | Day the credit note was issued. Joins to Date as an inactive relationship, used by Credit Notes by Credit Note Date. Hidden: use Date. |
| Credit Note Number | string |  | Credit note reference as issued. One number can appear on several rows. |
| Credit Note Amount | double | yes | Amount credited, including VAT/GST. Hidden: use the Total Credit Note Amount measure. |

### Date

Calendar, one row per day, marked as the date table. One table plays four roles: invoice date (active) and estimated bill date, receipt date and credit note date (inactive).

| Column | Type | Hidden | Description |
|---|---|---|---|
| Date | dateTime |  | Calendar day. Every day from 1 January of the earliest year to 31 December of the latest year in the data. The key of the date table. |
| Year | int64 |  | Calendar year. |
| MonthNo | int64 |  | Month number, 1 to 12. Sorts the Month column. |
| Month | string |  | Month name. |
| QuarterNo | int64 |  | Quarter number, 1 to 4. Sorts the Quarter column. |
| Quarter | string |  | Quarter, for example Qtr 1. |
| Day | int64 |  | Day of the month. |
| Year Month | string |  | Year and month, for example 2024-03. Sorted by Year Month Sort. |
| Year Month Sort | int64 | yes | Year times 100 plus month. Sorts the Year Month column. |

### Client

One row per client. A client has exactly one project code, so Client and Project are one table. Filters the three facts.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Client Key | int64 | yes | Surrogate key of the client. Hidden: only joins and sorts. |
| Client Name | string |  | Name of the client. |
| Project Code | string |  | Code of the client's project. One code per client. |
| Payment Days | int64 |  | Payment terms agreed with the client, in days from invoice submission. The same for every line of the client. |

### MD Department

One row per managing director and department. It is not a hierarchy with the MD below the department: three MDs work in several departments, so each MD and department pair is a row. Filters the three facts.

| Column | Type | Hidden | Description |
|---|---|---|---|
| MD Department Key | int64 | yes | Surrogate key of the pair. Hidden: only joins and sorts. |
| Managing Director | string |  | Managing director responsible for the billing line. The same name repeats once for each department the MD works in. |
| Department | string |  | Department the managing director bills under. |

### Aging

Ageing bands for days past due, from No Due Date (not invoiced) to Above 1 Year Late, with a risk label for each; sorted by band.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Aging Key | int64 | yes | Surrogate key of the band, also the sort order. Hidden: only joins and sorts. |
| Aging Bucket | string |  | Band of days past due, for example 31-60 Days Late. |
| Aging Analysis | string |  | Risk label of the band: Current, Past Due, Overdue, High Risk, Critical or Bad Debt. |

### Billing Timing

How an invoice compared with its planned bill date: Early, On Time, Delay, or No Invoice for a line not yet invoiced.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Billing Timing Key | int64 | yes | Surrogate key of the timing, also the sort order. Hidden: only joins and sorts. |
| Timing | string |  | Early, On Time, Delay or No Invoice. |

### Metric

Field parameter that switches the charts between collected and outstanding amounts.

| Column | Type | Hidden | Description |
|---|---|---|---|
| Metric | string |  | The amount shown: Collected Amount or Outstanding Amount. Put it on a slicer to switch the chart. |
| Metric Fields | string | yes | The measure behind each choice (the field parameter itself). |
| Metric Order | int64 | yes | Order of the choices. |

### _Measures

| Measure | Folder | Description |
|---|---|---|
| Total Billed Amount | Billing | Invoiced amount including VAT/GST, before credit notes. |
| Total Credit Note Amount | Billing | Credit notes issued, including VAT/GST. |
| Total Actual Billing Amount | Billing | Billed amount net of credit notes. |
| Total Planned Billing Amount | Billing | Billing planned for the estimated bill date. |
| Invoice Count | Billing | Number of distinct invoices in the current filter context. An invoice is a project and an invoice number, because the same number is used in more than one project. |
| Total Collected Amount | Collections | Cash received against invoices. |
| Total Outstanding Amount | Collections | Amount billed and not yet collected or credited. |
| Collection Efficiency | Collections | Collected amount as a share of actual billing. |
| Collected by Receipt Date | Collections | Cash by the date it was received (uses the inactive Receipt Date relationship); the other measures follow the invoice date. |
| Credit Notes by Credit Note Date | Collections | Credit notes by the date they were issued (uses the inactive Credit Note Date relationship). |
| MD Billing Rank | Ranking | Rank of each managing director by billed amount (1 = highest). |
| MD Outstanding Rank | Ranking | Rank of each managing director by outstanding amount (1 = highest). |
| Total Projects | Counts | Number of distinct projects (project codes) in the current filter context. |
| Number of MDs | Counts | Number of distinct managing directors in the current filter context. |
