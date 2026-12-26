# Handoff: accounts-receivable-powerbi (written when paused; do not commit)

State: all files on disk are consistent. The last `python run.py` finished clean; nothing is half written. Nothing is committed. Never run in Power BI Desktop.

## What the repo contained
Restyled PBIP (5 pages, 85 visuals), 8 tables, 8 relationships (3 inactive), 14 measures, one flat fact `Entity Name (Data)` with four date roles. Its Power Query read an Excel workbook that is not on this machine (absolute path on another user's desktop). README held structure counts only, no amounts.

## Extraction
`analysis/extract_from_pbix.py "<path to .pbix>"` (pbixray, read only). Library copy: powerbi-kit\library\accounts-receivable\Power BI Project #3-Accounts Receivable Analysis.pbix. Table: 1,052 rows x 26 columns = 18 workbook columns + 1 Power Query (Payment Days after Invoice) + 7 DAX calculated (Billing Delay MD, Actual Billing Amount, Overdue Days, Aging Bucket, Aging Analysis, MD Billing Delay Group, Aging Bucket Sort). Written to gitignored `data/input/ar-data.csv` (18 raw columns, entity masked) and `data/input/pbix-stored.json` (stored ageing aggregates).
Distinct: 1 entity, 101 clients (1:1 with 101 project codes), 22 MDs, 6 departments, 29 MD+department pairs, 597 invoice numbers (705 project+number), 601 receipt numbers, 25 credit note numbers.

## Anonymization decision
Entity name looks real: masked to "Entity" at extraction, column dropped from the model (one value, unused). Client and MD names look fictional; kept in the data (screenshots will show them; Omar decides). Baseline files name clients by project code and MDs by number. The old report leaked a company brand in 4 sidebar text boxes and drawn into `bg_home.png`: text boxes now "Receivables / Finance analytics", `bg_home.png` re-rendered neutral. Grep (aeon|benze|C:\Users|DELL) over committable files: 0.

## Done (files)
- Pipeline `analysis/prepare.py` -> `output/*.csv` (gitignored): 3 facts, 4 dims, surrogate keys, ageing as of config `as_of_date` 2025-03-29 (never TODAY()); stops if a model rule breaks.
- `analysis/baseline.py`: raw route vs joined-tables route vs stored .pbix Aging Bucket; `powerbi/baseline.json`; `analysis/write_checks.py` -> `powerbi/06-checks.md`.
- Model from `powerbi/spec.py` via `powerbi/build_model.py`: 10 tables, 16 relationships (13 active, 3 inactive), 14 measures, descriptions everywhere, keys hidden, `DataFolder` parameter (placeholder path), `diagramLayout.json`, `docs/star-schema.drawio.svg`, `powerbi/02-model.md`, `01-power-query.md`, README, header and data-flow svg.
- Report patched in place: 12 visuals repointed (Project -> MD Department / Client, Entity Name (Data) -> Billing Line / Date), aliases, queryRef strings, expansionStates included. Old `Project.tmdl` and `Entity Name (Data).tmdl` deleted.

## Applied but not validated
- `pbip_check.py`: 0 errors, 0 warnings. `pbip-validator` agent: 0 errors; warnings only: DataFolder placeholder, Metric columns without dataType (same as the original), PBI_QueryOrder omits calculated tables.
- Not checked by any tool: DAX syntax and values, model load, relationship cardinality against the data, rendering, the re-rendered `bg_home.png` look, the Model-view layout.

## KPI changes to approve
- Invoice Count 597 -> 705 (98 invoice numbers recur in 2-4 projects, different dates). Revert = one measure: `DISTINCTCOUNTNOBLANK('Billing Line'[Invoice Number])`.
- Total Projects 157 -> 101 (original counted project|MD|dept keys).
- Ageing fixed as of 2025-03-29 (original TODAY(); stored values imply that date).
- Billing Timing 'Unknown' dropped (never occurs).

## Baseline (script, all slicers cleared)
Billed 17,838,418.01; credit notes 1,420,286.89; actual billing 16,418,131.11; planned 19,112,742.21; collected 13,308,539.42; outstanding 3,109,591.70; efficiency 81.06%; 1,052 lines, 844 receipt rows, 34 credit-note rows.

## Open items, in order
1. Omar decides: commit (nothing is committed), and the KPI changes above.
2. In Desktop: open the .pbip, Transform data > Manage parameters, set `DataFolder` to the full path of `output\` with a closing backslash; Refresh. (Run `python run.py` first if `output/` is missing.)
3. Confirm: load is clean; Date and Metric evaluate; 14 measures match `powerbi/06-checks.md` (watch Total Projects and Number of MDs via SUMMARIZE, Invoice Count 705, the two USERELATIONSHIP measures, Collected/Outstanding by Aging on the pivot and Metric slicer); the invoice table on the Invoice page (Billing Line + Aging + Date) lists rows sensibly.
4. Model view: diagramLayout.json arrangement (facts middle, dims around); fix by hand if it differs, then take `model-view.png`.
5. Look at every page and `bg_home.png`; Omar takes screenshots into `docs/screenshots/` (`0-home.png`, `1-...`, `model-view.png`); then the agent checks them against `06-checks.md` and `state.md`.
6. If anything fails in Desktop, fix in `powerbi/spec.py` / `build_model.py` and rerun; do not hand-edit the generated TMDL.

## Commands (repo root)
```powershell
python analysis/extract_from_pbix.py "<path to the .pbix>"   # only if data/input is empty; needs pip install pbixray pillow
python run.py                                               # prepare -> baseline compare -> checks doc -> model files, docs, report repoint
python analysis/baseline.py                                 # compare only; --write recaptures baseline.json (deliberate)
python "C:/Users/DELL/.claude/plugins/cache/omar-powerbi/powerbi-kit/0.1.16/skills/powerbi-restyle/scripts/pbip_check.py" . --name "Power BI Project #3-Accounts Receivable Analysis-restyled"
```
Validator: run the `pbip:pbip-validator` agent on the repo folder, read only.

## Gotchas
- `run.py` rewrites `expressions.tmdl`; with env `AR_DATA_FOLDER` set it writes a real path into it: never commit that.
- `build_model.py` regenerates all CSV-backed tables and the docs, and re-patches the report (idempotent); Date, Metric and `_Measures` keep their existing text and only gain descriptions.
- `bg_home.png` was re-rendered with a scratch script from the plugin's `ar-example/build_pages.py` (not in the repo); other `bg_*.png` have no text.
- Receipt and Credit Note carry the invoice date and ageing key of their line so all three facts slice alike; Billing Timing reaches Billing Line only.
- 16 source rows repeat exactly; kept. Surrogate line key = source row order.
- `data/input/` and `output/` are gitignored; `*.pbix` too. No .pbix is in the repo.
- Table visual on the Invoice page now uses Date[Date] (display name Invoice Date) because Billing Line[Invoice Date] is hidden.
