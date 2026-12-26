# Data input

The workbook the report originally read is not available, and the data is not committed. Two ways to fill this folder:

1. From the original `.pbix` (the rows are stored inside it): `python analysis/extract_from_pbix.py "<path to the .pbix>"` writes `ar-data.csv` and `pbix-stored.json` here. Needs `pip install pbixray`.
2. From your own workbook: save its sheet `Data` as `ar-data.csv` (same 19 column names, ISO dates).

`python run.py` then builds the model tables in `output/` (also not committed).
