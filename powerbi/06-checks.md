# 6. Checks

The numbers the report must show. Every value is written by `analysis/write_checks.py` from `powerbi/baseline.json` and `output/checks.json`, which `analysis/baseline.py` and `analysis/prepare.py` compute from the source rows. **No DAX was run:** these are the values the measures should return in Power BI Desktop with every slicer cleared. Ageing is as of 2025-03-29, the date the source report was last refreshed (see section 4).

## 1. Row counts (Data view)

| # | Table | Rows |
|---|---|---|
| C1 | `Billing Line` | 1,052 |
| C2 | `Receipt` | 844 |
| C3 | `Credit Note` | 34 |
| C4 | `Date` | 2,557 |
| C5 | `Client` | 101 |
| C6 | `MD Department` | 29 |
| C7 | `Aging` | 8 |
| C8 | `Billing Timing` | 4 |
| C9 | `Metric` | 2 |

`Date` is a calculated table: every day from 1 January 2019 to 31 December 2025. `Metric` is the field parameter (collected or outstanding).

## 2. Facts about the source rows

- 1,052 source rows, one per billing line. Each line has at most one receipt and at most one credit note, never both, and a receipt or credit note covers the whole billed amount (844 receipt rows and 34 credit note rows). `prepare.py` stops if one of these stops being true.
- On every row outstanding equals billed minus credit note minus collected (checked row by row).
- 30 rows belong to groups of identical rows (16 extra copies). They are kept: the source has no line number, so a repeat cannot be told from a second identical milestone.
- 597 distinct invoice numbers, but 98 of them occur in two to four projects with different dates. A project plus an invoice number gives 705 invoices; the `Invoice Count` measure counts those.
- 101 clients, each with exactly one project code and one payment term; 22 managing directors in 6 departments, 29 MD and department pairs (three MDs work in several departments); 601 receipt numbers and 25 credit note numbers.
- The company name column held one value and nothing uses it; it is not written to any table.

## 3. Headline numbers (all slicers cleared)

| # | Measure | Value | Note |
|---|---|---|---|
| C10 | `Total Billed Amount` | 17,838,418.01 |  |
| C11 | `Total Credit Note Amount` | 1,420,286.89 |  |
| C12 | `Total Actual Billing Amount` | 16,418,131.11 | billed minus credit notes |
| C13 | `Total Planned Billing Amount` | 19,112,742.21 |  |
| C14 | `Total Collected Amount` | 13,308,539.42 |  |
| C15 | `Total Outstanding Amount` | 3,109,591.70 | equals billed minus credit notes minus collected |
| C16 | `Collection Efficiency` | 81.06% | collected / actual billing |
| C17 | `Invoice Count` | 705 | the original counted distinct invoice numbers: 597 |
| C18 | `Total Projects` | 101 | the original counted project, MD and department combinations: 157 |
| C19 | `Number of MDs` | 22 |  |

## 4. Outstanding by ageing band

The ageing is worked out as of 2025-03-29, one explicit date, never `TODAY()`. The original report used `TODAY()` and its stored `Aging Bucket` column implies 2025-03-29 for all open lines (its last refresh). With that date the script's bands match the stored column in all 8 bands, rows and amounts (`analysis/baseline.py` fails otherwise). Refreshed on or after 2026-03-08, the original would put every open line past one year.

| Aging Bucket | Lines | Billed | Credit notes | Collected | Outstanding |
|---|---|---|---|---|---|
| No Due Date | 106 | 0.00 | 0.00 | 0.00 | 0.00 |
| On Time | 328 | 3,806,798.27 | 535,420.24 | 3,271,378.03 | 0.00 |
| 1-30 Days Late | 112 | 2,744,067.39 | 123,376.50 | 2,579,693.52 | 40,997.36 |
| 31-60 Days Late | 79 | 2,380,088.53 | 98,701.20 | 1,288,170.14 | 993,217.19 |
| 61-90 Days Late | 52 | 1,517,611.47 | 49,350.60 | 868,632.90 | 599,627.97 |
| 91-180 Days Late | 135 | 4,485,764.35 | 475,646.28 | 2,722,205.07 | 1,287,913.00 |
| 181-365 Days Late | 206 | 2,319,582.10 | 137,792.07 | 2,129,668.00 | 52,122.03 |
| Above 1 Year Late | 34 | 584,505.91 | 0.00 | 448,791.76 | 135,714.15 |

## 5. Cuts the pages show

### By department

| Department | Billed | Collected | Outstanding |
|---|---|---|---|
| Advisory Services | 1,860,107.23 | 1,439,653.11 | 215,168.62 |
| Audit and Financial Advisory | 6,444,055.89 | 3,399,266.73 | 2,404,685.91 |
| Business Improvement | 4,660,683.13 | 4,136,984.95 | 368,251.58 |
| Consulting Services | 2,688,246.66 | 2,481,976.74 | 19,740.24 |
| Data Analytics | 510,820.27 | 391,737.27 | 101,745.35 |
| Risk Advisory | 1,674,504.82 | 1,458,920.62 | 0.00 |

### Top 10 clients by outstanding (named by project code)

| Project code | Billed | Collected | Outstanding |
|---|---|---|---|
| F6047281953 | 5,828,679.89 | 2,737,124.54 | 2,474,672.85 |
| L5074218369 | 270,690.64 | 158,932.31 | 111,758.33 |
| D9527386140 | 137,212.85 | 0.00 | 109,277.81 |
| S5723098461 | 1,590,839.97 | 1,410,393.39 | 101,745.35 |
| H2786039154 | 120,347.93 | 51,579.17 | 68,768.76 |
| H6021845397 | 449,207.34 | 410,012.58 | 39,194.77 |
| K5720493168 | 74,025.90 | 37,012.95 | 37,012.95 |
| D8520476913 | 102,545.35 | 71,220.71 | 31,324.64 |
| I7039648215 | 58,103.84 | 31,955.81 | 26,148.03 |
| H7628351049 | 114,314.17 | 89,898.61 | 24,415.56 |

### Managing directors (numbered, in name order): top 5 by billed and by outstanding

| Rank | By billed | Billed | By outstanding | Outstanding |
|---|---|---|---|---|
| 1 | MD 12 | 4,739,808.25 | MD 12 | 2,319,478.20 |
| 2 | MD 18 | 4,633,181.86 | MD 18 | 429,771.00 |
| 3 | MD 10 | 1,545,972.48 | MD 07 | 155,194.65 |
| 4 | MD 19 | 1,363,284.35 | MD 20 | 101,745.35 |
| 5 | MD 07 | 1,267,744.19 | MD 22 | 52,337.61 |

### By invoice year (the amounts follow the invoice date)

| Year | Billed | Credit notes | Collected | Outstanding |
|---|---|---|---|---|
| 2019 | 74,960.96 | 0.00 | 74,960.96 | 0.00 |
| 2020 | 272,623.10 | 88,618.09 | 184,005.01 | 0.00 |
| 2021 | 511,152.74 | 0.00 | 511,152.74 | 0.00 |
| 2022 | 2,703,890.28 | 24,649.33 | 2,679,240.96 | 0.00 |
| 2023 | 6,339,993.66 | 788,734.28 | 5,551,259.38 | 0.00 |
| 2024 | 6,935,720.34 | 518,285.20 | 4,307,920.37 | 2,109,514.77 |
| 2025 | 1,000,076.92 | 0.00 | 0.00 | 1,000,076.92 |

`baseline.json` also holds the same cuts by invoice month (52 months), by billing timing, and the collected, credit note and planned amounts by their own dates.

## 6. The README before this pass, reproduced from the files

| README said | Files |
|---|---|
| 4 report pages plus a home page | 4 plus home: reproduced |
| 85 visuals | 85 (Home 4, AR 22, Invoice 19, Client 19, Project 21): reproduced |
| 8 tables, 8 relationships (3 inactive), 14 measures | 8 tables, 8 relationships (3 inactive), 14 measures at the last commit: reproduced |
| measures used per page 5, 5, 5, 10 | 5, 5, 5, 10: reproduced |
| `pbip_check.py` 0 errors, 0 warnings | reproduced at the last commit; rerun after this pass: see the report |

No README number came without a source. The README held structure counts only, no amounts, so the amounts above have no README value to compare with; the independent check is the stored `Aging Bucket` of the original report (section 4).

## 7. What changed against the original, on purpose

- `Invoice Count`: 705 instead of 597 (the same invoice number is used in several projects).
- `Total Projects`: 101 instead of 157 (it counted project, MD and department combinations; the description says projects).
- Ageing is as of 2025-03-29 instead of `TODAY()`.
- `Billing Timing` has four members; the fifth, Unknown, never occurs in the data (every line has an estimated bill date) and was dropped.
- Collected and credit notes are their own tables. They keep every cut the report used (client, MD, department, ageing, invoice date); the Billing Timing cut reaches billed amounts and invoice counts only, which is all the report asks of it.
- The company name no longer appears in the report (sidebar text, cover picture) or in any table.

## 8. Not verified

Nothing here was run in Power BI Desktop: the load, the refresh, the DAX values, the relationships in Model view and the rendering of every page still need Desktop. The model and the report were checked from their files (`pbip_check.py`, the PBIP validator).
