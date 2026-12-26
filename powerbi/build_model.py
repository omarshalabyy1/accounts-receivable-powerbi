"""Write the semantic model files, the Model-view layout, the star-schema diagram and 01-power-query.md from powerbi/spec.py,
and point the report's visuals at the new tables.

    python powerbi/build_model.py [--no-report]

The parameter DataFolder holds the folder with the tables written by analysis/prepare.py (output/), with a closing backslash. The file
keeps a placeholder: set it once in Power BI Desktop (Transform data, Manage parameters) or run with AR_DATA_FOLDER set, and do not
commit expressions.tmdl after that. Files written: tables/*.tmdl (Date, Metric and _Measures keep their existing text and gain
descriptions), relationships.tmdl, expressions.tmdl, model.tmdl, diagramLayout.json, docs/star-schema.drawio.svg.
"""
import html
import json
import os
import re
import sys
import uuid
from pathlib import Path

from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec  # noqa: E402

ROOT = spec.ROOT
NAME = "Power BI Project #3-Accounts Receivable Analysis-restyled"
SEM = ROOT / f"{NAME}.SemanticModel"
DEF = SEM / "definition"
REPORT = ROOT / f"{NAME}.Report" / "definition"


def guid(seed):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "accounts-receivable-powerbi/" + seed))


def q(name):
    return "'" + name.replace("'", "''") + "'" if re.search(r"[^A-Za-z0-9_]", name) else name


def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ TMDL
def tmdl_column(table, col):
    n = col["name"]
    out = [f"\t/// {col['desc']}", f"\tcolumn {q(n)}", f"\t\tdataType: {col['dtype']}"]
    if col.get("isKey"):
        out.append("\t\tisKey")
    if col.get("hidden"):
        out.append("\t\tisHidden")
    if col.get("fmt"):
        out.append(f"\t\tformatString: {col['fmt']}")
    out += [f"\t\tlineageTag: {guid(table + '.' + n)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {n}"]
    if col.get("sort_by"):
        out.append(f"\t\tsortByColumn: {q(col['sort_by'])}")
    out += ["", "\t\tannotation SummarizationSetBy = Automatic"]
    if col["dtype"] == "dateTime":
        out += ["", "\t\tannotation UnderlyingDateTimeDataType = Date"]
    return "\n".join(out) + "\n"


def m_csv(t):
    cols = t["columns"]
    types = ", ".join(f'{{"{c["source"]}", {c["m_type"]}}}' for c in cols)
    renames = ", ".join(f'{{"{c["source"]}", "{c["name"]}"}}' for c in cols)
    return "\n".join([
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{t["file"]}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US"),',
        f"    Renamed = Table.RenameColumns(Typed, {{{renames}}})",
        "in", "    Renamed"])


def tmdl_table(t):
    name = t["name"]
    out = [f"/// {t['desc']}", f"table {q(name)}", f"\tlineageTag: {guid(name)}", ""]
    out += [tmdl_column(name, col) for col in t["columns"]]
    if t.get("hierarchy"):
        h, levels = t["hierarchy"]
        out += [f"\t/// Drill from {levels[0]} to {levels[1]}.", f"\thierarchy {q(h)}", f"\t\tlineageTag: {guid(name + '.h.' + h)}", ""]
        for lv in levels:
            out += [f"\t\tlevel {q(lv)}", f"\t\t\tlineageTag: {guid(name + '.h.' + lv)}", f"\t\t\tcolumn: {q(lv)}", ""]
    out += [f"\tpartition {q(name)} = m", "\t\tmode: import", "\t\tsource ="]
    out += ["\t\t\t\t" + line for line in m_csv(t).split("\n")]
    return "\n".join(out) + "\n"


def tmdl_measures(partition):
    out = ["/// " + spec.MEASURES["desc"], "table _Measures", "\tlineageTag: " + guid("_Measures"), ""]
    for n, folder, fmt, desc, dax in spec.MEASURE_LIST:
        out += [f"\t/// {desc}", f"\tmeasure {q(n)} = {dax}", f"\t\tdisplayFolder: {folder}", f"\t\tformatString: {fmt}",
                f"\t\tlineageTag: {guid('_Measures.m.' + n)}", ""]
    return "\n".join(out) + partition


DATE_DESC = {
    "Date": "Calendar day. Every day from 1 January of the earliest year to 31 December of the latest year in the data. The key of the date table.",
    "Year": "Calendar year.", "MonthNo": "Month number, 1 to 12. Sorts the Month column.", "Month": "Month name.",
    "QuarterNo": "Quarter number, 1 to 4. Sorts the Quarter column.", "Quarter": "Quarter, for example Qtr 1.", "Day": "Day of the month.",
    "Year Month": "Year and month, for example 2024-03. Sorted by Year Month Sort.",
    "Year Month Sort": "Year times 100 plus month. Sorts the Year Month column.", "Date Hierarchy": "Drill from year to quarter, month and day."}
DATE_DAX = """VAR _Dates =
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
    )"""
METRIC_DESC = {"Metric": "The amount shown: Collected Amount or Outstanding Amount. Put it on a slicer to switch the chart.",
               "Metric Fields": "The measure behind each choice (the field parameter itself).", "Metric Order": "Order of the choices."}


def add_descriptions(text, descs):
    """Put a /// line above the table line and above each column and hierarchy that has none (idempotent)."""
    lines, out = text.split("\n"), []
    for line in lines:
        m = re.match(r"^(\t?)(table|column|hierarchy) (.+?)( =.*)?$", line)
        if m:
            name = m.group(3).strip("'")
            key = "__table__" if m.group(2) == "table" else name
            if key in descs and not (out and out[-1].lstrip().startswith("///")):
                out.append(f"{m.group(1)}/// {descs[key]}")
        out.append(line)
    return "\n".join(out)


def build_tables():
    existing = {n: (DEF / "tables" / f"{n}.tmdl").read_text(encoding="utf-8") for n in ("Date", "Metric", "_Measures")}
    for t in spec.TABLES:
        if t["kind"] == "csv":
            write(DEF / "tables" / f"{t['name']}.tmdl", tmdl_table(t))
    date = add_descriptions(existing["Date"], {**DATE_DESC, "__table__": spec.DATE_T["desc"]})
    date = re.sub(r"\tpartition Date = calculated.*", "\tpartition Date = calculated\n\t\tmode: import\n\t\tsource =\n"
                  + "\n".join("\t\t\t\t" + x for x in DATE_DAX.split("\n")) + "\n", date, flags=re.S)
    write(DEF / "tables" / "Date.tmdl", date)
    write(DEF / "tables" / "Metric.tmdl", add_descriptions(existing["Metric"], {**METRIC_DESC, "__table__": spec.METRIC["desc"]}))
    partition = existing["_Measures"][existing["_Measures"].index("\tpartition _Measures = m"):]
    write(DEF / "tables" / "_Measures.tmdl", tmdl_measures(partition))


def table_tag(name):
    if name in ("Date", "Metric"):
        m = re.search(r"lineageTag: (\S+)", (DEF / "tables" / f"{name}.tmdl").read_text(encoding="utf-8"))
        return m.group(1)
    if name == "_Measures":
        return guid("_Measures")
    return guid(name)


def build_model_files():
    folder = os.environ.get("AR_DATA_FOLDER", spec.FOLDER_PLACEHOLDER)
    names = [t["name"] for t in spec.TABLES]
    queries = ["DataFolder"] + [t["name"] for t in spec.TABLES if t["kind"] == "csv"] + ["Metric", "_Measures"]
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tdiscourageImplicitMeasures",
             "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
             f"annotation PBI_QueryOrder = {json.dumps([x for x in queries if x not in ('Metric',)])}", "",
             "annotation __PBI_TimeIntelligenceEnabled = 0", "", 'annotation PBI_ProTooling = ["DevMode"]', ""]
    model += [f"ref table {q(n)}" for n in names] + ["ref expression DataFolder", ""]
    write(DEF / "model.tmdl", "\n".join(model))
    write(DEF / "expressions.tmdl", f'expression DataFolder = "{folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
          f"\tlineageTag: {guid('expr/DataFolder')}\n\n\tannotation PBI_ResultType = Text\n")
    rel = []
    for i, (ft, fc, tt, tc, active) in enumerate(spec.RELS):
        rel.append(f"relationship {guid(f'rel/{ft}.{fc}->{tt}.{tc}')}")
        if not active:
            rel.append("\tisActive: false")
        if tc == "Date":
            rel.append("\tjoinOnDateBehavior: datePartOnly")
        rel += [f"\tfromColumn: {q(ft)}.{q(fc)}", f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    write(DEF / "relationships.tmdl", "\n".join(rel))


# ------------------------------------------------------------------ Power Query doc
def write_pq_doc():
    out = ["# 1. Power Query", "",
           "Power BI reads the clean CSV files that `analysis/prepare.py` writes to `output/`; Power Query only connects, types and renames. "
           "All logic (ageing, keys, the split into facts) is in `analysis/prepare.py`. The parameter `DataFolder` holds the full path of the "
           "`output\\` folder with a closing backslash; the file keeps a placeholder, so set it once in Transform data, Manage parameters "
           "before the first refresh.", ""]
    for t in spec.TABLES:
        if t["kind"] == "csv":
            out += [f"## {t['name']}", "", "```m", m_csv(t), "```", ""]
    out += ["## Date", "", "Calculated table (DAX), one row per day from 1 January of the first year to 31 December of the last year of the four date columns:", "",
            "```dax", DATE_DAX, "```", ""]
    write(ROOT / "powerbi" / "01-power-query.md", "\n".join(out))


# ------------------------------------------------------------------ diagram and Model-view layout
W, FACT_W, HEAD, ROW = 250, 380, 36, 20
PAL = {"Fact": ("#DAE8FC", "#6C8EBF"), "Dimension": ("#D5E8D4", "#82B366"), "Parameter": ("#F5F5F5", "#666666"), "Measures": ("#E1D5E7", "#9673A6")}
INK, MUTED, LINE = "#0B1220", "#475569", "#475569"
TYPES = {"int64": "int", "string": "text", "dateTime": "date", "double": "decimal"}
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
BOLD = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)


def row_counts():
    ck, n = spec.checks(), {}
    for t in spec.TABLES:
        if t["kind"] == "csv":
            n[t["name"]] = ck["rows"][t["file"]]
    n["Date"] = date_rows(ck)
    n["Metric"] = 2
    return n


def date_rows(ck):
    from datetime import date
    return (date(int(ck["date_range"][1][:4]), 12, 31) - date(int(ck["date_range"][0][:4]), 1, 1)).days + 1


def width(t):
    return FACT_W if t["name"] in spec.FACTS else W


def height(t):
    return HEAD + ROW * max(len(t["columns"]), 1) + 8 if t["name"] != "_Measures" else HEAD + ROW + 8


def edge(a, b, shift=0):
    (ax, ay), (bx, by) = spec.POS[a["name"]], spec.POS[b["name"]]
    aw, ah, bw, bh = width(a), height(a), width(b), height(b)
    acx, bcx = ax + aw / 2, bx + bw / 2
    ox = min(ax + aw, bx + bw) - max(ax, bx)
    oy = min(ay + ah, by + bh) - max(ay, by)
    if oy >= 20:
        y = max(ay, by) + oy / 2 + shift
        return ((ax, y), (bx + bw, y)) if bx < ax else ((ax + aw, y), (bx, y))
    if ox >= 20:
        x = max(ax, bx) + ox / 2 + shift
        return ((x, ay), (x, by + bh)) if by < ay else ((x, ay + ah), (x, by))
    x1 = min(max(bcx, ax + 30), ax + aw - 30) + shift
    x2 = min(max(acx, bx + 30), bx + bw - 30) + shift
    return ((x1, ay), (x2, by + bh)) if by < ay else ((x1, ay + ah), (x2, by))


def write_diagram(out):
    tables = {t["name"]: t for t in spec.TABLES}
    rows = row_counts()
    fk = {(f, fc) for f, fc, _, _, _ in spec.RELS}
    cells, svg = [], []
    for i, t in enumerate(spec.TABLES):
        x, y = spec.POS[t["name"]]
        w, h = width(t), height(t)
        fill, stroke = PAL[t["role"]]
        dash = "dashed=1;" if t["role"] == "Parameter" else ""
        n = rows.get(t["name"])
        head = html.escape(t["name"]) + (f' <font style="font-size:11px;font-weight:normal">{n:,} rows</font>' if n else "")
        tid = f"t{i}"
        cells.append(f'<mxCell id="{tid}" value="{html.escape(head, quote=True)}" style="swimlane;fontStyle=1;startSize={HEAD};fillColor={fill};strokeColor={stroke};{dash}'
                     f'fontColor={INK};fontFamily=Segoe UI;fontSize=14;html=1;collapsible=0;" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#FFFFFF" stroke="{stroke}" stroke-width="1.5"' + (' stroke-dasharray="6 4"' if dash else "") + "/>"
                   f'<path d="M{x} {y + HEAD}V{y + 6}a6 6 0 0 1 6 -6H{x + w - 6}a6 6 0 0 1 6 6V{y + HEAD}Z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
                   f'<text x="{x + 10}" y="{y + 23}" font-family="Segoe UI" font-size="14" font-weight="bold" fill="{INK}">{html.escape(t["name"])}</text>')
        if n:
            svg.append(f'<text x="{x + 10 + BOLD.getlength(t["name"]) + 8}" y="{y + 23}" font-family="Segoe UI" font-size="11" fill="{MUTED}">{n:,} rows</text>')
        cols = t["columns"] if t["name"] != "_Measures" else [dict(name=f"{len(spec.MEASURE_LIST)} measures", dtype="", hidden=False)]
        for j, col in enumerate(cols):
            kind = "PK" if col.get("isKey") or col.get("key") else "FK" if (t["name"], col["name"]) in fk else ""
            typ = TYPES.get(col["dtype"], "")
            hid = col.get("hidden") and t["name"] != "_Measures"
            colour = MUTED if hid else INK
            assert 36 + FONT.getlength(col["name"]) + FONT.getlength(typ) + 16 < w, (t["name"], col["name"])
            ry = y + HEAD + ROW * j + 4
            svg.append(f'<text x="{x + 8}" y="{ry + 14}" font-family="Segoe UI" font-size="11" font-weight="bold" fill="{stroke}">{kind}</text>'
                       f'<text x="{x + 36}" y="{ry + 14}" font-family="Segoe UI" font-size="13" font-style="{"italic" if hid else "normal"}" fill="{colour}">{html.escape(col["name"])}</text>'
                       f'<text x="{x + w - 8}" y="{ry + 14}" font-family="Segoe UI" font-size="12" text-anchor="end" fill="{MUTED}">{typ}</text>')
            cells.append(f'<mxCell id="{tid}r{j}" value="{html.escape((kind + "  " if kind else "") + col["name"] + ("    " + typ if typ else ""))}" style="text;align=left;verticalAlign=middle;'
                         f'fontFamily=Segoe UI;fontSize=13;fontColor={colour};fontStyle={2 if hid else 0};html=1;spacingLeft=6;" vertex="1" parent="{tid}">'
                         f'<mxGeometry x="0" y="{HEAD + ROW * j + 4}" width="{w}" height="{ROW}" as="geometry"/></mxCell>')
    ids = {t["name"]: f"t{i}" for i, t in enumerate(spec.TABLES)}
    pairs = {}
    for k, (ft, _, tt, _, active) in enumerate(spec.RELS):
        if (ft, tt) in pairs and active:      # one line per pair; the inactive date roles get a dashed line beside the active one
            continue
        pairs.setdefault((ft, tt), 0)
    drawn = set()
    for k, (ft, fc, tt, tc, active) in enumerate(spec.RELS):
        shift = 0 if active else 16
        if (ft, tt, active) in drawn:
            continue
        drawn.add((ft, tt, active))
        (x1, y1), (x2, y2) = edge(tables[ft], tables[tt], shift)
        dashed = "" if active else "dashed=1;"
        cells.append(f'<mxCell id="e{k}" style="edgeStyle=none;rounded=0;html=1;startArrow=ERmany;endArrow=ERmandOne;startFill=0;endFill=0;{dashed}strokeColor={LINE};strokeWidth=1.5;" '
                     f'edge="1" parent="1" source="{ids[ft]}" target="{ids[tt]}"><mxGeometry relative="1" as="geometry"><Array as="points"/>'
                     f'<mxPoint x="{x1}" y="{y1}" as="sourcePoint"/><mxPoint x="{x2}" y="{y2}" as="targetPoint"/></mxGeometry></mxCell>')
        dx, dy = x2 - x1, y2 - y1
        nrm = (dx * dx + dy * dy) ** 0.5
        ux, uy, px, py = dx / nrm, dy / nrm, -dy / nrm, dx / nrm
        a = lambda d, p: f"{x1 + ux * d + px * p:.1f} {y1 + uy * d + py * p:.1f}"
        b = lambda d, p: f"{x2 - ux * d + px * p:.1f} {y2 - uy * d + py * p:.1f}"
        svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{LINE}" stroke-width="1.5"' + ("" if active else ' stroke-dasharray="6 4"') + "/>"
                   f'<path d="M{a(12, 0)}L{a(0, -7)}M{a(12, 0)}L{a(0, 7)}M{a(12, 0)}L{a(0, 0)}" stroke="{LINE}" stroke-width="1.5" fill="none"/>'
                   f'<path d="M{b(10, -7)}L{b(10, 7)}M{b(15, -7)}L{b(15, 7)}" stroke="{LINE}" stroke-width="1.5"/>')
    ww, hh = 2150, 1200
    title = "Accounts receivable: semantic model"
    key = ("Blue = fact, green = dimension, grey dashed = field parameter, purple = measures. Crow's foot = many, bar = one; "
           "dashed line = inactive date role. Italic grey = hidden column.")
    cells.append(f'<mxCell id="title" value="{html.escape(title)}" style="text;fontSize=26;fontStyle=1;fontFamily=Segoe UI;fontColor={INK};html=1;align=left;" vertex="1" parent="1">'
                 f'<mxGeometry x="40" y="14" width="900" height="36" as="geometry"/></mxCell>')
    cells.append(f'<mxCell id="key" value="{html.escape(key)}" style="text;fontSize=13;fontFamily=Segoe UI;fontColor={MUTED};html=1;align=left;" vertex="1" parent="1">'
                 f'<mxGeometry x="40" y="52" width="2000" height="24" as="geometry"/></mxCell>')
    mx = (f'<mxfile host="app.diagrams.net"><diagram name="Star schema" id="star"><mxGraphModel dx="0" dy="0" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" '
          f'arrows="1" fold="1" page="0" pageScale="1" pageWidth="{ww}" pageHeight="{hh}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>{"".join(cells)}</root></mxGraphModel></diagram></mxfile>')
    write(out, (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{ww}" height="{hh}" viewBox="0 0 {ww} {hh}" role="img" '
                f'aria-label="Semantic model of the accounts receivable report: Billing Line, Receipt and Credit Note in the middle, Date, Client and MD Department above, Aging and Billing Timing below" '
                f'content="{html.escape(mx, quote=True)}"><rect width="{ww}" height="{hh}" fill="#FFFFFF"/>'
                f'<text x="40" y="40" font-family="Segoe UI" font-size="26" font-weight="bold" fill="{INK}">{html.escape(title)}</text>'
                f'<text x="40" y="68" font-family="Segoe UI" font-size="13" fill="{MUTED}">{html.escape(key)}</text>{"".join(svg)}</svg>'))


def write_layout():
    nodes = []
    for i, t in enumerate(spec.TABLES):
        x, y = spec.POS[t["name"]]
        nodes.append({"location": {"x": round(x * 0.92, 1), "y": round(y * 1.5, 1)}, "nodeIndex": t["name"], "nodeLineageTag": table_tag(t["name"]),
                      "size": {"height": 64 + 26 * max(len(t["columns"]), 1), "width": 234}, "zIndex": i + 1})
    layout = {"version": "1.1.0", "diagrams": [{"ordinal": 0, "scrollPosition": {"x": 0, "y": 0}, "nodes": nodes, "name": "All tables", "zoomValue": 50,
                                                  "pinKeyFieldsToTop": False, "showExtraHeaderInfo": False, "hideKeyFieldsWhenCollapsed": False, "tablesLocked": False}],
              "selectedDiagram": "All tables", "defaultDiagram": "All tables"}
    write(SEM / "diagramLayout.json", json.dumps(layout, indent=2))


# ------------------------------------------------------------------ report
COLMAP = {("Project", "Project Department"): ("MD Department", "Department"), ("Project", "Project MD"): ("MD Department", "Managing Director"),
          ("Project", "Project Code"): ("Client", "Project Code"), ("Entity Name (Data)", "Invoice Number"): ("Billing Line", "Invoice Number"),
          ("Entity Name (Data)", "Invoice Date"): ("Date", "Date"),
          ("Billing Line", "Invoice Date"): ("Date", "Date")}
OLD_ENTITIES = {"Entity Name (Data)", "Project"}
NATIVE = {"Project Department": "Department", "Project MD": "Managing Director"}
changed = {"fields": 0, "from": 0, "strings": 0}


def repoint(o, aliases):
    """Walk one visual's JSON. A column of the old Project or fact table moves to its new table; From entries of the old tables follow."""
    if isinstance(o, list):
        for i, v in enumerate(o):
            if isinstance(v, str):
                for (oe, op), (ne, np) in COLMAP.items():
                    if v == f"{oe}.{op}":
                        o[i] = f"{ne}.{np}"
                        changed["strings"] += 1
            else:
                repoint(v, aliases)
        return
    if not isinstance(o, dict):
        return
    if isinstance(o.get("From"), list):
        aliases = {**aliases, **{f["Name"]: f for f in o["From"] if "Entity" in f}}
    col = o.get("Column")
    if isinstance(col, dict) and isinstance(col.get("Expression", {}).get("SourceRef"), dict):
        ref = col["Expression"]["SourceRef"]
        entry = aliases.get(ref["Source"]) if "Source" in ref else None
        entity = ref.get("Entity") or (entry or {}).get("Entity")
        new = COLMAP.get((entity, col["Property"]))
        if new:
            if "Entity" in ref:
                ref["Entity"] = new[0]
            else:
                entry["Entity"] = new[0]
            col["Property"] = new[1]
            changed["fields"] += 1
    for k, v in list(o.items()):
        if isinstance(v, str):
            for (oe, op), (ne, np) in COLMAP.items():
                if v == f"{oe}.{op}":
                    o[k] = f"{ne}.{np}"
                    changed["strings"] += 1
            if k == "nativeQueryRef" and v == "Invoice Date" and o.get("queryRef") == "Date.Date":
                o["displayName"] = "Invoice Date"
            if k == "nativeQueryRef" and v in NATIVE and str(o.get("queryRef", "")).startswith("MD Department."):
                o[k] = NATIVE[v]
        else:
            repoint(v, aliases)
    if "Entity" in o and "Name" in o and o["Entity"] in OLD_ENTITIES and o.get("Type") == 0:
        # a From entry; the aliases that still point at the old Project table are the managing director one (moved above)
        if o["Entity"] == "Entity Name (Data)":
            o["Entity"] = "Billing Line"
            changed["from"] += 1


def repoint_report():
    for vj in sorted(REPORT.glob("pages/*/visuals/*/visual.json")):
        text = vj.read_text(encoding="utf-8")
        if not re.search(r"Entity Name \(Data\)|Billing Line\.Invoice Date|\"Project\"|Project\.Project|\"nativeQueryRef\": \"Project (MD|Department)\"", text):
            continue
        d = json.loads(text)
        repoint(d, {})
        vj.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    left = [str(p) for p in REPORT.rglob("*.json") if re.search(r"Entity Name \(Data\)|\"Project\"|Project\.Project|\"nativeQueryRef\": \"Project (MD|Department)\"", p.read_text(encoding="utf-8"))]
    print("report repointed:", changed, "| files still naming an old field:", left)


# ------------------------------------------------------------------ powerbi/02-model.md
def usage():
    """Measures and visuals that use each table: measure DAX by table name, visuals by the entities in their JSON."""
    meas = {t["name"]: 0 for t in spec.TABLES}
    for _, _, _, _, dax in spec.MEASURE_LIST:
        for t in meas:
            if re.search(rf"(?<![\w'])'?{re.escape(t)}'?\[", dax):
                meas[t] += 1
    vis = {t["name"]: 0 for t in spec.TABLES}
    for vj in REPORT.glob("pages/*/visuals/*/visual.json"):
        text = vj.read_text(encoding="utf-8")
        for t in vis:
            if re.search(rf'"Entity": "{re.escape(t)}"', text):
                vis[t] += 1
    return meas, vis


GRAIN = {
    "Billing Line": "One row per billing line: one milestone of a project's billing plan, whether planned, invoiced, open, credited or collected (a transaction row that is updated as the line moves along, with one date per milestone).",
    "Receipt": "One row per receipt applied to a billing line: the cash that settled it.",
    "Credit Note": "One row per credit note applied to a billing line.",
    "Date": "One row per calendar day, from 1 January of the first year to 31 December of the last year of the four date columns.",
    "Client": "One row per client (a client has exactly one project code).",
    "MD Department": "One row per managing director and department pair.",
    "Aging": "One row per ageing band of days past due.",
    "Billing Timing": "One row per billing timing: Early, On Time, Delay, No Invoice.",
    "Metric": "One row per choice of the field parameter.",
    "_Measures": "No rows: holds the measures only.",
}


def write_model_doc():
    ck, rows = spec.checks(), row_counts()
    base = json.loads((ROOT / "powerbi" / "baseline.json").read_text(encoding="utf-8"))
    B_RECEIPTS, B_NOTES = base["receipt_rows"], base["credit_note_rows"]
    meas, vis = usage()
    pk = {t["name"] for t in spec.TABLES}
    L = ["# 2. Model", "",
         "**Process and grain (M1).** One business process: a project is billed in milestones and each billed milestone is then collected or credited. "
         "`Billing Line` is one row per billing line. `Receipt` is one row per receipt applied to a line and `Credit Note` one row per credit note applied to a line. "
         "The three facts share `Client`, `MD Department`, `Aging` and `Date`.", "",
         "![Data model: Billing Line, Receipt and Credit Note in the middle; Date, Client and MD Department above them; Aging and Billing Timing below; "
         "16 relationships, 3 of them inactive date roles](../docs/star-schema.drawio.svg)", "",
         "The diagram is `docs/star-schema.drawio.svg` (editable in app.diagrams.net). `diagramLayout.json` opens Model view in the same arrangement, facts in the middle, dimensions around them. "
         "Both are written by `powerbi/build_model.py` from `powerbi/spec.py`, the same list that writes the TMDL.", "",
         "## Tables and grain", "", "| Table | Kind | Grain | Rows |", "|---|---|---|---|"]
    kinds = {"Fact": "Fact", "Dimension": "Dimension", "Parameter": "Field parameter", "Measures": "Measures"}
    for t in spec.TABLES:
        r = rows.get(t["name"])
        L.append(f"| `{t['name']}` | {kinds[t['role']]} | {GRAIN[t['name']]} | {f'{r:,}' if r else ''} |")
    L += ["", f"{len(spec.TABLES) - 1} data tables and `_Measures` ({len(spec.MEASURE_LIST)} measures in four display folders: Billing, Collections, Ranking, Counts). "
          "Row counts are the ones `analysis/prepare.py` wrote to `output/checks.json` (`Date` is calculated).", "",
          "## Relationships", "",
          f"{len(spec.RELS)} relationships, {sum(r[4] for r in spec.RELS)} active and {sum(not r[4] for r in spec.RELS)} inactive. All many to one, single direction, filtering from the dimension to the fact. "
          "No bridge, no bidirectional filter.", "",
          "| From (many) | To (one) | Cardinality | Direction | Active |", "|---|---|---|---|---|"]
    for ft, fc, tt, tc, act in spec.RELS:
        L.append(f"| `{ft}`[{fc}] | `{tt}`[{tc}] | many to one | single, one to many | {'yes' if act else 'no'} |")
    L += ["", "Filter paths: a filter on `Client`, `MD Department` or `Aging` reaches all three facts directly, and so does `Date` through the invoice date. "
          "`Billing Timing` reaches `Billing Line` only. No two tables are joined by two active paths, and no fact reaches another fact.", "",
          "## Date as a role-playing dimension (M5)", "",
          "`Date` is one table with four roles. Every fact joins on its **invoice date** (active), so billed, credit note, collected and outstanding amounts all answer the same question: "
          "what happened to the invoices raised in this period. That is what the original report did, and it keeps Collection Efficiency at or below 100%. "
          "The other milestone dates are inactive roles used by `USERELATIONSHIP`: `Billing Line`[Estimated Bill Date], `Receipt`[Receipt Date] (`Collected by Receipt Date`) and `Credit Note`[Credit Note Date] "
          "(`Credit Notes by Credit Note Date`). `Receipt` and `Credit Note` carry the invoice date of their line so that this works without a relationship between facts.", "",
          "## The many-to-many (M6): none left to model", "",
          f"Receipts and invoices look many-to-many at document level: one receipt number settles up to 12 lines, and a few invoices have more than one receipt. At line level there is nothing left: "
          f"each of the {ck['source_rows']:,} lines has at most one receipt (a receipt covers the whole billed amount on all {B_RECEIPTS} receipt rows) and at most one credit note (the whole billed amount on all {B_NOTES} credit note rows), never both. "
          "`Receipt` and `Credit Note` are the resolving facts, each row an application of a document to a line, so no bridge table is needed. `analysis/prepare.py` stops if a line ever gets both, or a part payment.", "",
          "## What the data supports, and what I left out", "",
          f"- **Header and line (M3): not split.** The natural header is the invoice, but an invoice number is not a key: {ck['invoice_numbers']} numbers, {ck['invoice_numbers_in_several_projects']} of them used in two to four projects with different dates; "
          f"a project and a number give {ck['invoices']} invoices, and 8 of those have lines with different invoice dates. A header table would hold nothing but the number (payment terms belong to the client, and every attribute that varies is on the line). "
          "So the invoice stays a column on the line (`Invoice Number`, degenerate) plus a hidden `Invoice Key` for counting; the grain of the fact is the line.",
          "- **Hierarchy (M4): not normalized.** Department > MD > project is not a tree in this data. 30 of the 101 projects are billed under more than one MD and department, and 3 of the 22 MDs work in 2 to 5 departments. "
          f"A chain of Department, MD and Project tables would drop or double rows. `MD Department` holds one row per MD and department pair ({rows['MD Department']}) and has a Department > Managing Director hierarchy. "
          "`Client` and project are the same table: each client has one project code.",
          "- **Small repeating attributes (M7):** `Aging` and `Billing Timing` are their own tables with integer keys. Payment terms stay a column of `Client`: nothing slices by them and they are the same for every line of a client.",
          "- **Unknown member (M8): not added.** Every line has a client, an MD and department, an ageing band and a billing timing, so no key is empty. `Invoice Key` and the invoice date are empty on the 106 lines not yet invoiced, which is true (they have no invoice), and the report counts them as `No Due Date` and `No Invoice`. An Unknown row would only add an empty entry to every slicer.",
          "- **Billing Timing: Unknown dropped.** The original table had a fifth member that never occurs (every line has an estimated bill date).",
          "- **Dropped from the original:** `Entity Name (Data)` as a flat table (now three facts), the calculated `Project` and `Client` tables (now loaded dimensions), the composite `Project Key` text key, the `Project Hierarchy`, the company name column (one value, used by nothing), and the calculated columns for ageing and billing timing (the pipeline computes them once, with one explicit as-of date).",
          "- **Not added:** a payment terms table, an invoice table, a status table, a customer-versus-project split: the data has no second attribute to put in them.", "",
          "## Why each table stays (M10)", "", "| Table | Measures that use it | Visuals that use it |", "|---|---|---|"]
    for t in spec.TABLES:
        L.append(f"| `{t['name']}` | {meas[t['name']]} | {vis[t['name']]} |")
    L += ["", "`_Measures` is used by every card and chart (its visual count is the number of visuals with a measure). `Date` is used by the date hierarchy visuals and by the relationships of all three facts. "
          "`Billing Timing` feeds one chart. A table with 0 and 0 would have to go; none is.", "",
          "## Trade-off", "",
          "The original had one hop from the fact to every attribute. This model has one hop from each of the three facts to every dimension, but the report asks more of it: three fact tables instead of one, and sixteen relationships instead of eight. "
          "Collected and credit note amounts now live where the events live, so a receipt or a credit note can be counted, dated and sliced without a half-empty column on every other row. "
          "No speed claim is made: nothing was timed, and the data is small (1,052 lines).", "",
          "## Audit before this pass (S2)", "",
          "The restyled project had 8 tables and 8 relationships (3 inactive). Gaps against M1 to M13, all closed above or explained: one flat fact with four date roles (M2, M3); invoice, credit note and receipt mixed in one row; "
          "no surrogate keys, composite text key for the project, ageing and timing as calculated columns on the fact (M8); calculated dimensions (`Client`, `Project`) instead of loaded tables; columns and tables without descriptions (M11); "
          "an absolute path to a workbook on another machine; `TODAY()` in the ageing.", "",
          "## Tables", ""]
    for t in spec.TABLES:
        if not t["columns"]:
            continue
        L += [f"### {t['name']}", "", t["desc"], "", "| Column | Type | Hidden | Description |", "|---|---|---|---|"]
        for c_ in t["columns"]:
            d = c_["desc"] or DATE_DESC.get(c_["name"]) or METRIC_DESC.get(c_["name"], "")
            L.append(f"| {c_['name']} | {c_['dtype']} | {'yes' if c_.get('hidden') else ''} | {d} |")
        L.append("")
    L += ["### _Measures", "", "| Measure | Folder | Description |", "|---|---|---|"]
    L += [f"| {n_} | {f_} | {d_} |" for n_, f_, _, d_, _ in spec.MEASURE_LIST]
    write(ROOT / "powerbi" / "02-model.md", "\n".join(L) + "\n")



# ------------------------------------------------------------------ README.md and header
PAGE_ROWS = [("Home", "Where do I go? Four tiles open the four analysis pages."),
             ("AR Overview", "How much is billed, collected and still outstanding?"),
             ("Invoice and Payment Analysis", "How do invoices turn into cash, and how long do they stay open?"),
             ("Client Analysis", "How does each client bill, pay and age?"),
             ("Project MD&Department", "Which MDs and departments bill and collect best?")]


def write_readme():
    ck, rows = spec.checks(), row_counts()
    base = json.loads((ROOT / "powerbi" / "baseline.json").read_text(encoding="utf-8"))
    nvis = {pid: len(list((REPORT / "pages" / pid / "visuals").glob("*/visual.json"))) for pid in
            ("dc744be48e2320edec28", "111bf1b171e07c615526", "706ac3d158800d62aed7", "7c9644c674ee21212758", "f94de2a682a418e86a58")}
    used = {}
    for vj in REPORT.glob("pages/*/visuals/*/visual.json"):
        used.setdefault(vj.parts[-4], set()).update(re.findall(
            r'"Measure": \{\s*"Expression": \{\s*"SourceRef": \{\s*"Entity": "_Measures"\s*\}\s*\},\s*"Property": "([^"]+)"', vj.read_text(encoding="utf-8")))
    pids = list(nvis)
    ntab, nrel = len(spec.TABLES), len(spec.RELS)
    inactive = sum(not r[4] for r in spec.RELS)
    L = [f'<p align="center"><img src="docs/header.svg" width="100%" alt="Accounts Receivable Power BI: 4 analysis pages, {len(spec.MEASURE_LIST)} measures, {ntab} tables with 3 fact tables"></p>', "",
         '<p align="center">',
         '<img src="https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black" alt="Power BI">',
         '<img src="https://img.shields.io/badge/DAX-0E1630?style=for-the-badge" alt="DAX">',
         '<img src="https://img.shields.io/badge/Power_Query-2563EB?style=for-the-badge" alt="Power Query">',
         '<img src="https://img.shields.io/badge/TMDL_+_PBIR-1E293B?style=for-the-badge" alt="TMDL and PBIR project">', "</p>", "",
         "### Billed, collected and still owed, by client, project and age, in one report.", "", "## The problem", "",
         "Invoices, credit notes and receipts sit in one flat sheet. Every week finance asks the same things: who owes us, how late is it, and which managing director or department is responsible.", "",
         "## 🛠️ The solution", "",
         "1. **A pipeline** (`analysis/prepare.py`) reads the sheet once, splits every row into what happened to it (billed, credited or collected), works out the ageing as of one fixed date and writes one clean file per table.",
         f"2. **A constellation model**: three fact tables (`Billing Line`, `Receipt`, `Credit Note`) sharing five dimensions (Date, Client, MD Department, Aging, Billing Timing). Every table has a description; keys are hidden.",
         f"3. **{len(spec.MEASURE_LIST)} DAX measures** in one `_Measures` table, in four folders, each with a description.",
         "4. **4 report pages** with a drawn background, a sidebar of navigation buttons and one question each.", "",
         "## 📈 The result", "", "| What | Count |", "|---|---|",
         "| Report pages (plus a home page) | 4 |", f"| Visuals, including buttons and text boxes | {sum(nvis.values())} |",
         f"| Tables in the model | {ntab} (3 facts, 5 dimensions, a field parameter, a measures table) |",
         f"| Relationships | {nrel}, one filter direction, {inactive} of them inactive (extra dates) |", f"| Measures | {len(spec.MEASURE_LIST)}, every one with a description |",
         f"| Source rows | {ck['source_rows']:,} billing lines, {rows['Receipt']:,} of them settled by a receipt and {rows['Credit Note']:,} by a credit note |",
         "| Model check (`pbip_check.py`) | 0 errors, 0 warnings |",
         "| Not yet confirmed | Opened and refreshed in Power BI Desktop: the numbers in [powerbi/06-checks.md](powerbi/06-checks.md) come from a script, not from Desktop |", "",
         "| Page | Question it answers | Visuals | Measures used |", "|---|---|---|---|"]
    for (title, q_), pid in zip(PAGE_ROWS, pids):
        L.append(f"| {title} | {q_} | {nvis[pid]} | {len(used.get(pid, set())) or 'none'} |")
    L += ["", "## 🏗️ For engineers", "",
          "How the data moves, from the sheet to the pages. The boxes and counts are read from the project files.", "",
          "![Data flow of the Accounts Receivable Power BI project: the receivables data file is read by one pipeline script; Power Query reads the clean CSV files; the data model has three fact tables, five dimension tables, a Metric field parameter and 14 measures; the measures feed 5 report pages.](docs/data-flow.drawio.svg)", "",
          "### Data model", "",
          f"![Data model: Billing Line, Receipt and Credit Note in the middle, Date, Client and MD Department above, Aging and Billing Timing below, {nrel} relationships](docs/star-schema.drawio.svg)", "",
          "| Table | Role | Grain, in one line | Rows |", "|---|---|---|---|"]
    for t in spec.TABLES:
        r = rows.get(t["name"])
        L.append(f"| `{t['name']}` | {t['role'] if t['role'] != 'Parameter' else 'Field parameter'} | {GRAIN[t['name']]} | {f'{r:,}' if r else ''} |")
    L += ["", f"Every relationship runs from a dimension to a fact in one direction. `Date` has two per fact: the invoice date is active, the estimated bill date (`Billing Line`), receipt date (`Receipt`) and credit note date (`Credit Note`) are inactive and used only through `USERELATIONSHIP`. "
          "The reasoning, the relationship table and what the data does not support (no bridge, no invoice header, no normalized MD hierarchy) are in [powerbi/02-model.md](powerbi/02-model.md); the numbers the pages must show are in [powerbi/06-checks.md](powerbi/06-checks.md).", "",
          "### DAX measures", "", "After the model come the measures. All of them sit in `_Measures`, grouped by topic.", ""]
    folder = None
    for n_, f_, _, d_, dax in spec.MEASURE_LIST:
        if f_ != folder:
            L += [f"#### {f_}", ""]
            folder = f_
        L += [f"**{n_}**: {d_}", "", "```dax", f"{n_} =", dax, "```", ""]
    L += ["## Open it", "",
          "1. Put the data in `data/input/` (see [data/input/README.md](data/input/README.md)) and run `python run.py`. It writes the clean tables to `output/`, checks them against the baseline and rewrites the docs.",
          "2. Open `Power BI Project #3-Accounts Receivable Analysis-restyled.pbip` in Power BI Desktop (PBIP with TMDL and PBIR enabled).",
          "3. In **Transform data**, **Manage parameters**, set `DataFolder` to the full path of the `output\\` folder, with a closing backslash, then refresh. The file keeps a placeholder so that no personal path is committed.", "",
          "## Data", "",
          f"One sheet of billing lines: client, project, planned and billed amounts, credit notes and receipts, and their dates ({ck['source_rows']:,} rows). It is not included. "
          f"Ageing is worked out as of {ck['as_of_date']} (`config/project.json`), one explicit date, so the numbers do not change with the day the report is refreshed."]
    write(ROOT / "README.md", "\n".join(L) + "\n")
    hdr = (ROOT / "docs" / "header.svg").read_text(encoding="utf-8")
    hdr = re.sub(r"4 analysis pages, \d+ measures, [^<\"]*", f"4 analysis pages, {len(spec.MEASURE_LIST)} measures, {ntab} tables with 3 fact tables", hdr)
    write(ROOT / "docs" / "header.svg", hdr)


def neutral_brand():
    """The sidebar brand text shows a neutral label, not the company name the source report used."""
    for name, text in (("brandName", "Receivables"), ("brandSub", "Finance analytics")):
        for vj in REPORT.glob(f"pages/*/visuals/{name}/visual.json"):
            d = json.loads(vj.read_text(encoding="utf-8"))
            d["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"][0]["value"] = text
            vj.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    build_tables()
    build_model_files()
    write_pq_doc()
    write_layout()
    write_model_doc()
    write_readme()
    write_diagram(ROOT / "docs" / "star-schema.drawio.svg")
    if "--no-report" not in sys.argv:
        repoint_report()
        neutral_brand()
    print("model written:", len(spec.TABLES), "tables,", len(spec.RELS), "relationships")
