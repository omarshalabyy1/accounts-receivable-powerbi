# 1. Power Query

Power BI reads the clean CSV files that `analysis/prepare.py` writes to `output/`; Power Query only connects, types and renames. All logic (ageing, keys, the split into facts) is in `analysis/prepare.py`. The parameter `DataFolder` holds the full path of the `output\` folder with a closing backslash; the file keeps a placeholder, so set it once in Transform data, Manage parameters before the first refresh.

## Billing Line

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_billing_line.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"billing_line_key", Int64.Type}, {"client_key", Int64.Type}, {"md_dept_key", Int64.Type}, {"aging_key", Int64.Type}, {"billing_timing_key", Int64.Type}, {"invoice_key", Int64.Type}, {"invoice_number", type text}, {"estimated_bill_date", type date}, {"invoice_date", type date}, {"planned_amount", type number}, {"billed_amount", type number}, {"open_balance", type number}, {"overdue_days", Int64.Type}, {"billing_delay_days", Int64.Type}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"billing_line_key", "Billing Line Key"}, {"client_key", "Client Key"}, {"md_dept_key", "MD Department Key"}, {"aging_key", "Aging Key"}, {"billing_timing_key", "Billing Timing Key"}, {"invoice_key", "Invoice Key"}, {"invoice_number", "Invoice Number"}, {"estimated_bill_date", "Estimated Bill Date"}, {"invoice_date", "Invoice Date"}, {"planned_amount", "Planned Amount"}, {"billed_amount", "Billed Amount"}, {"open_balance", "Open Balance"}, {"overdue_days", "Overdue Days"}, {"billing_delay_days", "Billing Delay Days"}})
in
    Renamed
```

## Receipt

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_receipt.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"receipt_key", Int64.Type}, {"billing_line_key", Int64.Type}, {"client_key", Int64.Type}, {"md_dept_key", Int64.Type}, {"aging_key", Int64.Type}, {"invoice_date", type date}, {"receipt_date", type date}, {"receipt_number", type text}, {"collected_amount", type number}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"receipt_key", "Receipt Key"}, {"billing_line_key", "Billing Line Key"}, {"client_key", "Client Key"}, {"md_dept_key", "MD Department Key"}, {"aging_key", "Aging Key"}, {"invoice_date", "Invoice Date"}, {"receipt_date", "Receipt Date"}, {"receipt_number", "Receipt Number"}, {"collected_amount", "Collected Amount"}})
in
    Renamed
```

## Credit Note

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_credit_note.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"credit_note_key", Int64.Type}, {"billing_line_key", Int64.Type}, {"client_key", Int64.Type}, {"md_dept_key", Int64.Type}, {"aging_key", Int64.Type}, {"invoice_date", type date}, {"credit_note_date", type date}, {"credit_note_number", type text}, {"credit_note_amount", type number}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"credit_note_key", "Credit Note Key"}, {"billing_line_key", "Billing Line Key"}, {"client_key", "Client Key"}, {"md_dept_key", "MD Department Key"}, {"aging_key", "Aging Key"}, {"invoice_date", "Invoice Date"}, {"credit_note_date", "Credit Note Date"}, {"credit_note_number", "Credit Note Number"}, {"credit_note_amount", "Credit Note Amount"}})
in
    Renamed
```

## Client

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_client.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"client_key", Int64.Type}, {"client_name", type text}, {"project_code", type text}, {"payment_days", Int64.Type}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"client_key", "Client Key"}, {"client_name", "Client Name"}, {"project_code", "Project Code"}, {"payment_days", "Payment Days"}})
in
    Renamed
```

## MD Department

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_md_department.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"md_dept_key", Int64.Type}, {"managing_director", type text}, {"department", type text}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"md_dept_key", "MD Department Key"}, {"managing_director", "Managing Director"}, {"department", "Department"}})
in
    Renamed
```

## Aging

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_aging.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"aging_key", Int64.Type}, {"aging_bucket", type text}, {"aging_analysis", type text}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"aging_key", "Aging Key"}, {"aging_bucket", "Aging Bucket"}, {"aging_analysis", "Aging Analysis"}})
in
    Renamed
```

## Billing Timing

```m
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_billing_timing.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"billing_timing_key", Int64.Type}, {"billing_timing", type text}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{"billing_timing_key", "Billing Timing Key"}, {"billing_timing", "Timing"}})
in
    Renamed
```

## Date

Calculated table (DAX), one row per day from 1 January of the first year to 31 December of the last year of the four date columns:

```dax
VAR _Dates =
    UNION (
        SELECTCOLUMNS ( 'Billing Line', "d", 'Billing Line'[Estimated Bill Date] ),
        SELECTCOLUMNS ( 'Billing Line', "d", 'Billing Line'[Invoice Date] ),
        SELECTCOLUMNS ( 'Credit Note', "d", 'Credit Note'[Credit Note Date] ),
        SELECTCOLUMNS ( Receipt, "d", Receipt[Receipt Date] )
    )
RETURN
    CALENDAR (
        DATE ( YEAR ( MINX ( _Dates, [d] ) ), 1, 1 ),
        DATE ( YEAR ( MAXX ( _Dates, [d] ) ), 12, 31 )
    )
```
