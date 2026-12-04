"""
Generates the Power BI project (PBIP) model + report for the PhonePe Pulse dashboard.

  PhonePe_Pulse_Dashboard.SemanticModel/definition/   TMDL: tables, relationships, measures
  PhonePe_Pulse_Dashboard.Report/definition/          PBIR: pages and visuals

Run with Power BI CLOSED:   python src/build_pbip.py
Then open PhonePe_Pulse_Dashboard.pbip and click Refresh.
"""
from pathlib import Path
import json
import shutil
import uuid
import hashlib

import os
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("PBIP_OUT", ROOT))
NAME = "PhonePe_Pulse_Dashboard"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
DATA_DIR = ROOT / "powerbi" / "data"

T = "\t"


def q(name: str) -> str:
    """Quote a TMDL object name when needed."""
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def rid(*parts) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:20]


# =====================================================================
#  SEMANTIC MODEL
# =====================================================================
PQ_TYPE = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date"}

# table -> [(column, dataType, props)]
CSV_TABLES = {
    "dim_state": [("state", "string", {"dataCategory": "StateOrProvince"}), ("region", "string", {}),
                  ("country", "string", {"dataCategory": "Country", "isHidden": True}),
                  ("map_location", "string", {"isHidden": True})],
    "dim_period": [("year", "int64", {"summarizeBy": "none"}), ("quarter", "int64", {"summarizeBy": "none"}),
                   ("period", "string", {"sortByColumn": "period_index"}),
                   ("period_date", "dateTime", {"formatString": "yyyy-mm-dd", "isHidden": True}),
                   ("period_index", "int64", {"summarizeBy": "none", "isHidden": True}),
                   ("year_quarter_label", "string", {"sortByColumn": "period_index"})],
    "dim_district": [("state", "string", {"isHidden": True}), ("district", "string", {}),
                     ("district_key", "string", {"isHidden": True}), ("district_label", "string", {})],
    "fact_txn_category": [("state", "string", {"isHidden": True}), ("period", "string", {"isHidden": True}),
                          ("category", "string", {}), ("txn_count", "int64", {"isHidden": True}),
                          ("txn_amount", "double", {"isHidden": True})],
    "fact_txn_district": [("district_key", "string", {"isHidden": True}), ("state", "string", {"isHidden": True}),
                          ("period", "string", {"isHidden": True}), ("txn_count", "int64", {"isHidden": True}),
                          ("txn_amount", "double", {"isHidden": True})],
    "fact_user_district": [("district_key", "string", {"isHidden": True}), ("state", "string", {"isHidden": True}),
                           ("period", "string", {"isHidden": True}),
                           ("registered_users", "int64", {"isHidden": True})],
    "fact_user_brand": [("state", "string", {"isHidden": True}), ("period", "string", {"isHidden": True}),
                        ("brand", "string", {}), ("brand_users", "int64", {"isHidden": True}),
                        ("brand_share", "double", {"isHidden": True})],
    "fact_top_transaction": [("state", "string", {"isHidden": True}), ("period", "string", {"isHidden": True}),
                             ("district", "string", {}), ("txn_count", "int64", {"isHidden": True}),
                             ("txn_amount", "double", {"isHidden": True})],
    "fact_top_user": [("state", "string", {"isHidden": True}), ("period", "string", {"isHidden": True}),
                      ("district", "string", {}), ("registered_users", "int64", {"isHidden": True})],
    "kpi_state_cagr": [("state", "string", {"isHidden": True}),
                       ("txn_count_cagr_pct", "double", {"isHidden": True}),
                       ("txn_amount_cagr_pct", "double", {"isHidden": True}),
                       ("users_cagr_pct", "double", {"isHidden": True}),
                       ("txn_count_2022", "int64", {"isHidden": True}),
                       ("txn_amount_2022", "double", {"isHidden": True})],
}

# Disconnected helper tables that drive dropdowns:  name -> (DAX, [(col, type, props)])
CALC_TABLES = {
    "Map Metric": ('DATATABLE( "Metric", STRING, "Order", INTEGER, { { "Transaction Count", 1 }, '
                   '{ "Payment Value (Rs Cr)", 2 }, { "Avg Transaction Value", 3 }, { "Registered Users", 4 }, '
                   '{ "Transactions per User", 5 }, { "Transactions YoY %", 6 }, { "Payment Value YoY %", 7 } } )',
                   [("Metric", "string", {"sortByColumn": "Order"}), ("Order", "int64", {"isHidden": True})]),
    "Top Metric": ('DATATABLE( "Rank By", STRING, "Order", INTEGER, { { "Transactions", 1 }, '
                   '{ "Payment Value (Rs Cr)", 2 }, { "Registered Users", 3 } } )',
                   [("Rank By", "string", {"sortByColumn": "Order"}), ("Order", "int64", {"isHidden": True})]),
    "Top Level": ('DATATABLE( "Level", STRING, "Order", INTEGER, { { "States", 1 }, { "Districts", 2 } } )',
                  [("Level", "string", {"sortByColumn": "Order"}), ("Order", "int64", {"isHidden": True})]),
    "Top N": ('SELECTCOLUMNS( GENERATESERIES( 5, 20, 5 ), "Top N", [Value] )',
              [("Top N", "int64", {"summarizeBy": "none"})]),
    "Growth Type": ('DATATABLE( "Growth", STRING, "Order", INTEGER, { { "YoY", 1 }, { "QoQ", 2 } } )',
                    [("Growth", "string", {"sortByColumn": "Order"}), ("Order", "int64", {"isHidden": True})]),
    "Trend Metric": ('DATATABLE( "Trend Metric", STRING, "Order", INTEGER, { { "Transactions", 1 }, '
                     '{ "Payment Value (Rs Cr)", 2 }, { "Avg Transaction Value", 3 }, { "Registered Users", 4 }, '
                     '{ "Transactions per User", 5 } } )',
                     [("Trend Metric", "string", {"sortByColumn": "Order"}), ("Order", "int64", {"isHidden": True})]),
    # list of states + districts used by the Top N chart
    "Top List": ('UNION( '
                 'SELECTCOLUMNS( dim_state, "Level", "States", "Name", dim_state[state], "Key", dim_state[state] ), '
                 'SELECTCOLUMNS( dim_district, "Level", "Districts", "Name", dim_district[district_label], '
                 '"Key", dim_district[district_key] ) )',
                 [("Level", "string", {"isHidden": True}), ("Name", "string", {}), ("Key", "string", {"isHidden": True})]),
    "_Measures": ('ROW( "x", 1 )', [("x", "int64", {"isHidden": True})]),
}

RELATIONSHIPS = [
    ("fact_txn_category", "state", "dim_state", "state"),
    ("fact_user_brand", "state", "dim_state", "state"),
    ("fact_top_transaction", "state", "dim_state", "state"),
    ("fact_top_user", "state", "dim_state", "state"),
    ("kpi_state_cagr", "state", "dim_state", "state"),
    ("dim_district", "state", "dim_state", "state"),          # state -> district -> district facts
    ("fact_txn_district", "district_key", "dim_district", "district_key"),
    ("fact_user_district", "district_key", "dim_district", "district_key"),
] + [(f, "period", "dim_period", "period") for f in
     ["fact_txn_category", "fact_txn_district", "fact_user_district", "fact_user_brand",
      "fact_top_transaction", "fact_top_user"]]

INT, PCT, DEC1, DEC2, RS = "#,0", "0.0%", "#,0.0", "#,0.00", "₹#,0.00"

# (name, folder, format, DAX)
MEASURES = [
    # ---- transactions
    ("Total Transactions", "1 Transactions", INT, "SUM( fact_txn_category[txn_count] )"),
    ("Total Payment Value", "1 Transactions", "₹#,0", "SUM( fact_txn_category[txn_amount] )"),
    ("Payment Value (Rs Cr)", "1 Transactions", DEC2, "DIVIDE( [Total Payment Value], 1e7 )"),
    ("Avg Transaction Value", "1 Transactions", RS, "DIVIDE( [Total Payment Value], [Total Transactions] )"),
    ("District Transactions", "1 Transactions", INT, "SUM( fact_txn_district[txn_count] )"),
    ("District Payment Value (Rs Cr)", "1 Transactions", DEC2, "DIVIDE( SUM( fact_txn_district[txn_amount] ), 1e7 )"),
    ("Category Share % (Count)", "1 Transactions", PCT,
     "DIVIDE( [Total Transactions], CALCULATE( [Total Transactions], REMOVEFILTERS( fact_txn_category[category] ) ) )"),
    ("Category Share % (Value)", "1 Transactions", PCT,
     "DIVIDE( [Total Payment Value], CALCULATE( [Total Payment Value], REMOVEFILTERS( fact_txn_category[category] ) ) )"),
    ("Share of India % (Value)", "1 Transactions", PCT,
     "DIVIDE( [Total Payment Value], CALCULATE( [Total Payment Value], REMOVEFILTERS( dim_state ) ) )"),
    # ---- users (cumulative -> last selected quarter)
    ("Registered Users", "2 Users", INT, """
VAR lastP = MAX( dim_period[period_index] )
RETURN
    CALCULATE( SUM( fact_user_district[registered_users] ), REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP )"""),
    ("Users Added", "2 Users", INT, """
VAR firstP = MIN( dim_period[period_index] )
VAR startUsers =
    CALCULATE( SUM( fact_user_district[registered_users] ), REMOVEFILTERS( dim_period ), dim_period[period_index] = firstP - 1 )
RETURN
    IF( firstP > 1, [Registered Users] - startUsers, [Registered Users] )"""),
    ("Transactions per User", "2 Users", DEC1, """
VAR lastP = MAX( dim_period[period_index] )
RETURN
    DIVIDE( CALCULATE( [District Transactions], REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP ), [Registered Users] )"""),
    ("Brand Users", "2 Users", INT, """
VAR lastP = MIN( MAX( dim_period[period_index] ), 17 )
RETURN
    CALCULATE( SUM( fact_user_brand[brand_users] ), REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP )"""),
    ("Brand Share %", "2 Users", PCT,
     "DIVIDE( [Brand Users], CALCULATE( [Brand Users], REMOVEFILTERS( fact_user_brand[brand] ) ) )"),
]


def shifted(measure_expr, offset, guard):
    return f"""
VAR minP = MIN( dim_period[period_index] )
VAR shifted = SELECTCOLUMNS( VALUES( dim_period[period_index] ), "p", dim_period[period_index] - {offset} )
RETURN
    IF( minP > {guard}, CALCULATE( {measure_expr}, REMOVEFILTERS( dim_period ), TREATAS( shifted, dim_period[period_index] ) ) )"""


def users_at(offset):
    return f"""
VAR lastP = MAX( dim_period[period_index] )
RETURN
    IF( lastP > {offset}, CALCULATE( SUM( fact_user_district[registered_users] ), REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP - {offset} ) )"""


def yoy(cur, py):
    """Same quarters last year; if the selection starts in 2018 (no prior year), compare latest year vs previous year."""
    return f"""
VAR minP = MIN( dim_period[period_index] )
VAR y = MAX( dim_period[year] )
VAR curY = CALCULATE( {cur}, dim_period[year] = y )
VAR prevY = CALCULATE( {cur}, dim_period[year] = y - 1 )
RETURN
    IF( minP > 4, DIVIDE( {cur} - {py}, {py} ), DIVIDE( curY - prevY, prevY ) )"""


MEASURES += [
    ("Transactions PY", "3 Growth", INT, shifted("[Total Transactions]", 4, 4)),
    ("Transactions PQ", "3 Growth", INT, shifted("[Total Transactions]", 1, 1)),
    ("Payment Value PY", "3 Growth", INT, shifted("[Total Payment Value]", 4, 4)),
    ("Payment Value PQ", "3 Growth", INT, shifted("[Total Payment Value]", 1, 1)),
    ("Registered Users PY", "3 Growth", INT, users_at(4)),
    ("Registered Users PQ", "3 Growth", INT, users_at(1)),
    ("Transactions YoY %", "3 Growth", PCT, yoy("[Total Transactions]", "[Transactions PY]")),
    ("Transactions QoQ %", "3 Growth", PCT, "DIVIDE( [Total Transactions] - [Transactions PQ], [Transactions PQ] )"),
    ("Payment Value YoY %", "3 Growth", PCT, yoy("[Total Payment Value]", "[Payment Value PY]")),
    ("Payment Value QoQ %", "3 Growth", PCT, "DIVIDE( [Total Payment Value] - [Payment Value PQ], [Payment Value PQ] )"),
    ("Registered Users YoY %", "3 Growth", PCT, "DIVIDE( [Registered Users] - [Registered Users PY], [Registered Users PY] )"),
    ("Registered Users QoQ %", "3 Growth", PCT, "DIVIDE( [Registered Users] - [Registered Users PQ], [Registered Users PQ] )"),
    ("Transactions Growth %", "3 Growth", PCT,
     'IF( SELECTEDVALUE( \'Growth Type\'[Growth], "YoY" ) = "YoY", [Transactions YoY %], [Transactions QoQ %] )'),
    ("Payment Value Growth %", "3 Growth", PCT,
     'IF( SELECTEDVALUE( \'Growth Type\'[Growth], "YoY" ) = "YoY", [Payment Value YoY %], [Payment Value QoQ %] )'),
    ("Registered Users Growth %", "3 Growth", PCT,
     'IF( SELECTEDVALUE( \'Growth Type\'[Growth], "YoY" ) = "YoY", [Registered Users YoY %], [Registered Users QoQ %] )'),
    ("Growth Title", "3 Growth", None,
     '"Transactions growth % (" & SELECTEDVALUE( \'Growth Type\'[Growth], "YoY" ) & ")"'),
]


def cagr(expr, users=False):
    q4 = ", dim_period[quarter] = 4" if users else ""
    return f"""
VAR y0 = MIN( dim_period[year] )
VAR y1 = MAX( dim_period[year] )
VAR v0 = CALCULATE( {expr}, REMOVEFILTERS( dim_period ), dim_period[year] = y0{q4} )
VAR v1 = CALCULATE( {expr}, REMOVEFILTERS( dim_period ), dim_period[year] = y1{q4} )
RETURN
    IF( y1 > y0, ( v1 / v0 ) ^ ( 1 / ( y1 - y0 ) ) - 1 )"""


MEASURES += [
    ("Transactions CAGR %", "3 Growth", PCT, cagr("[Total Transactions]")),
    ("Payment Value CAGR %", "3 Growth", PCT, cagr("[Total Payment Value]")),
    ("Registered Users CAGR %", "3 Growth", PCT, cagr("SUM( fact_user_district[registered_users] )", users=True)),
    ("State Value CAGR % (2018-22)", "3 Growth", PCT, "DIVIDE( SUM( kpi_state_cagr[txn_amount_cagr_pct] ), 100 )"),
    # ---- dropdown driven
    ("Selected Map Metric", "4 Dropdown driven", None, """
SWITCH(
    SELECTEDVALUE( 'Map Metric'[Metric], "Transaction Count" ),
    "Transaction Count", [Total Transactions],
    "Payment Value (Rs Cr)", [Payment Value (Rs Cr)],
    "Avg Transaction Value", [Avg Transaction Value],
    "Registered Users", [Registered Users],
    "Transactions per User", [Transactions per User],
    "Transactions YoY %", [Transactions YoY %],
    "Payment Value YoY %", [Payment Value YoY %]
)"""),
    ("Map Title", "4 Dropdown driven", None,
     '"India - " & SELECTEDVALUE( \'Map Metric\'[Metric], "Transaction Count" ) & " by state"'),
    ("Trend Value", "4 Dropdown driven", None, """
SWITCH(
    SELECTEDVALUE( 'Trend Metric'[Trend Metric], "Transactions" ),
    "Transactions", [Total Transactions],
    "Payment Value (Rs Cr)", [Payment Value (Rs Cr)],
    "Avg Transaction Value", [Avg Transaction Value],
    "Registered Users", [Registered Users],
    "Transactions per User", [Transactions per User]
)"""),
    ("Trend Title", "4 Dropdown driven", None,
     'SELECTEDVALUE( \'Trend Metric\'[Trend Metric], "Transactions" ) & " by quarter"'),
    ("Selected Top N", "4 Dropdown driven", "0", "SELECTEDVALUE( 'Top N'[Top N], 10 )"),
    ("Top Metric Base", "4 Dropdown driven", DEC2, """
SWITCH(
    SELECTEDVALUE( 'Top Metric'[Rank By], "Transactions" ),
    "Transactions", [District Transactions],
    "Payment Value (Rs Cr)", [District Payment Value (Rs Cr)],
    "Registered Users", [Registered Users]
)"""),
    ("Top Metric Value", "4 Dropdown driven", None, """
VAR wanted = SELECTEDVALUE( 'Top Level'[Level], "States" )
VAR lvl = SELECTEDVALUE( 'Top List'[Level] )
VAR k = SELECTEDVALUE( 'Top List'[Key] )
RETURN
    IF(
        lvl = wanted && NOT ISBLANK( k ),
        IF(
            lvl = "States",
            CALCULATE( [Top Metric Base], KEEPFILTERS( TREATAS( { k }, dim_state[state] ) ) ),
            CALCULATE( [Top Metric Base], KEEPFILTERS( TREATAS( { k }, dim_district[district_key] ) ) )
        )
    )"""),
    ("Top Rank", "4 Dropdown driven", "0",
     "IF( ISINSCOPE( 'Top List'[Name] ), RANKX( ALLSELECTED( 'Top List'[Name] ), [Top Metric Value], , DESC, DENSE ) )"),
    ("Top N Flag", "4 Dropdown driven", "0",
     "IF( NOT ISBLANK( [Top Metric Value] ) && [Top Rank] <= [Selected Top N], 1, 0 )"),
    ("Top Title", "4 Dropdown driven", None,
     '"Top " & [Selected Top N] & " " & LOWER( SELECTEDVALUE( \'Top Level\'[Level], "States" ) ) & " by " '
     '& SELECTEDVALUE( \'Top Metric\'[Rank By], "Transactions" )'),
    ("District Has Data", "4 Dropdown driven", INT, "[District Transactions]"),
    ("Selection Label", "4 Dropdown driven", None, """
VAR st = IF( ISFILTERED( dim_state[state] ), SELECTEDVALUE( dim_state[state], "Multiple states" ), "All India" )
VAR yr = IF( ISFILTERED( dim_period[year] ), SELECTEDVALUE( dim_period[year], "Multiple years" ) & "", "2018-2022" )
VAR qt = IF( ISFILTERED( dim_period[quarter] ), " Q" & SELECTEDVALUE( dim_period[quarter], "*" ), "" )
RETURN
    st & "  |  " & yr & qt"""),
    # ---- top_* files and top-state flags (Top Performers page)
    ("Top File Transactions", "5 Top performers", INT, "SUM( fact_top_transaction[txn_count] )"),
    ("Top File Users", "5 Top performers", INT, """
VAR lastP = MAX( dim_period[period_index] )
RETURN
    CALCULATE( SUM( fact_top_user[registered_users] ), REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP )"""),
    ("Top File Txn Flag", "5 Top performers", "0",
     "IF( RANKX( ALLSELECTED( fact_top_transaction[district] ), [Top File Transactions], , DESC, DENSE ) <= [Selected Top N], 1, 0 )"),
    ("Top File Users Flag", "5 Top performers", "0",
     "IF( RANKX( ALLSELECTED( fact_top_user[district] ), [Top File Users], , DESC, DENSE ) <= [Selected Top N], 1, 0 )"),
    ("Top State Txn Flag", "5 Top performers", "0",
     "IF( RANKX( ALLSELECTED( dim_state[state] ), [Total Transactions], , DESC, DENSE ) <= [Selected Top N], 1, 0 )"),
    ("Top State Users Flag", "5 Top performers", "0",
     "IF( RANKX( ALLSELECTED( dim_state[state] ), [Registered Users], , DESC, DENSE ) <= [Selected Top N], 1, 0 )"),
]

DYNAMIC_FORMATS = {
    "Selected Map Metric": 'SWITCH( SELECTEDVALUE( \'Map Metric\'[Metric], "Transaction Count" ), '
                           '"Avg Transaction Value", "₹#,0.00", "Transactions per User", "#,0.0", '
                           '"Transactions YoY %", "0.0%", "Payment Value YoY %", "0.0%", '
                           '"Payment Value (Rs Cr)", "#,0.00", "#,0" )',
    "Trend Value": 'SWITCH( SELECTEDVALUE( \'Trend Metric\'[Trend Metric], "Transactions" ), '
                   '"Avg Transaction Value", "₹#,0.00", "Transactions per User", "#,0.0", '
                   '"Payment Value (Rs Cr)", "#,0.00", "#,0" )',
    "Top Metric Value": 'IF( SELECTEDVALUE( \'Top Metric\'[Rank By], "Transactions" ) = "Payment Value (Rs Cr)", '
                        '"#,0.00", "#,0" )',
}


def col_tmdl(name, dtype, props, calculated=False):
    lines = [f"{T}column {q(name)}", f"{T*2}dataType: {dtype}"]
    if props.get("isHidden"):
        lines.append(f"{T*2}isHidden")
    fmt = props.get("formatString") or ({"int64": "0"}.get(dtype))
    if fmt:
        lines.append(f"{T*2}formatString: {fmt}")
    summ = props.get("summarizeBy") or ("sum" if dtype in ("int64", "double") else "none")
    lines.append(f"{T*2}summarizeBy: {summ}")
    if calculated:
        lines.append(f"{T*2}isNameInferred")
        lines.append(f"{T*2}sourceColumn: [{name}]")
    else:
        lines.append(f"{T*2}sourceColumn: {name}")
    if props.get("sortByColumn"):
        lines.append(f"{T*2}sortByColumn: {q(props['sortByColumn'])}")
    if props.get("dataCategory"):
        lines.append(f"{T*2}dataCategory: {props['dataCategory']}")
    lines.append("")
    return "\n".join(lines)


def csv_table_tmdl(name, cols):
    path = str(DATA_DIR / f"{name}.csv")
    types = ", ".join('{"%s", %s}' % (c, PQ_TYPE[t]) for c, t, _ in cols)
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents("{path}"),[Delimiter=",", Columns={len(cols)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
        f'    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{{types}}})',
        "in",
        '    #"Changed Type"',
    ]
    out = [f"table {q(name)}", ""]
    out += [col_tmdl(c, t, p) for c, t, p in cols]
    out.append(f"{T}partition {q(name)} = m")
    out.append(f"{T*2}mode: import")
    out.append(f"{T*2}source =")
    out += [f"{T*4}{line}" for line in m]
    out += ["", f"{T}annotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def measure_tmdl(name, folder, fmt, expr):
    expr = expr.strip("\n")
    if "\n" in expr:
        head = f"{T}measure {q(name)} ="
        body = [f"{T*3}{line}" for line in expr.split("\n")]
        lines = [head] + body
    else:
        lines = [f"{T}measure {q(name)} = {expr}"]
    if fmt:
        lines.append(f"{T*2}formatString: {fmt}")
    lines.append(f"{T*2}displayFolder: {folder}")
    if name in DYNAMIC_FORMATS:   # child object -> must come after the properties
        lines.append(f"{T*2}formatStringDefinition = {DYNAMIC_FORMATS[name]}")
    lines.append("")
    return "\n".join(lines)


def calc_table_tmdl(name, dax, cols):
    out = [f"table {q(name)}", ""]
    if name == "_Measures":
        out += [measure_tmdl(*m) for m in MEASURES]
    out += [col_tmdl(c, t, p, calculated=True) for c, t, p in cols]
    out += [f"{T}partition {q(name)} = calculated", f"{T*2}mode: import", f"{T*2}source = {dax}", "",
            f"{T}annotation PBI_Id = {rid('tbl', name)}", ""]
    return "\n".join(out)


def build_model():
    d = SM / "definition"
    tables_dir = d / "tables"
    if tables_dir.exists():
        shutil.rmtree(tables_dir)
    tables_dir.mkdir(parents=True)
    for n, cols in CSV_TABLES.items():
        (tables_dir / f"{n}.tmdl").write_text(csv_table_tmdl(n, cols), encoding="utf-8")
    for n, (dax, cols) in CALC_TABLES.items():
        (tables_dir / f"{n}.tmdl").write_text(calc_table_tmdl(n, dax, cols), encoding="utf-8")

    rel = []
    for f, fc, t, tc in RELATIONSHIPS:
        rel += [f"relationship {uuid.uuid5(uuid.NAMESPACE_URL, f'{f}.{fc}->{t}.{tc}')}",
                f"{T}fromColumn: {q(f)}.{q(fc)}", f"{T}toColumn: {q(t)}.{q(tc)}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")

    order = json.dumps(list(CSV_TABLES))
    refs = "\n".join(f"ref table {q(n)}" for n in list(CSV_TABLES) + list(CALC_TABLES))
    (d / "model.tmdl").write_text(f"""model Model
{T}culture: en-US
{T}defaultPowerBIDataSourceVersion: powerBI_V3
{T}sourceQueryCulture: en-IN
{T}dataAccessOptions
{T*2}legacyRedirects
{T*2}returnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

annotation PBI_QueryOrder = {order}

annotation PBI_ProTooling = ["DevMode"]

{refs}

ref cultureInfo en-US

""", encoding="utf-8")

    # stale cache / layout from the first (broken) import -> let Power BI rebuild them
    for p in [SM / ".pbi" / "cache.abf", SM / "diagramLayout.json"]:
        if p.exists():
            p.unlink()
    es = SM / ".pbi" / "editorSettings.json"
    if es.exists():
        s = json.loads(es.read_text())
        s["autodetectRelationships"] = False
        s["parallelQueryLoading"] = False   # parallel loads hit a "cyclic reference" error in testing
        es.write_text(json.dumps(s, indent=2))


# =====================================================================
#  REPORT (PBIR)
# =====================================================================
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
W, H = 1280, 720
DARK, PURPLE, INK, WHITE = "#2B1157", "#6739B7", "#1E1438", "#FFFFFF"


def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, int):
        s = f"{v}D"
    elif isinstance(v, float):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def col(table, column):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}}


def mea(name, table="_Measures"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def proj(field, display=None):
    kind = "Column" if "Column" in field else "Measure"
    ent = field[kind]["Expression"]["SourceRef"]["Entity"]
    prop = field[kind]["Property"]
    p = {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": display or prop}
    if display:
        p["displayName"] = display
    return p


def title_objs(text=None, measure=None, show=True, size=11):
    props = {"show": lit(show)}
    if measure:
        props["text"] = {"expr": mea(measure)}
    elif text is not None:
        props["text"] = lit(text)
    props["fontSize"] = lit(size)
    props["fontColor"] = {"solid": {"color": lit(INK)}}
    props["bold"] = lit(True)
    return {"title": [{"properties": props}]}


class Page:
    def __init__(self, key, display, drillthrough_field=None):
        self.key = key
        self.name = rid("page", key)
        self.display = display
        self.visuals = []
        self.z = 0
        self.drill = drillthrough_field

    def add(self, vtype, x, y, w, h, roles=None, title=None, title_measure=None, objects=None,
            container_objects=None, filters=None, sort=None, name=None):
        self.z += 1
        v = {"visualType": vtype}
        if roles is not None:
            qs = {r: {"projections": [proj(*f) if isinstance(f, tuple) else proj(f) for f in fs]}
                  for r, fs in roles.items()}
            v["query"] = {"queryState": qs}
            if sort:
                field, direction = sort
                v["query"]["sortDefinition"] = {"sort": [{"field": field, "direction": direction}],
                                                "isDefaultSort": True}
        if vtype == "clusteredBarChart":
            # compact bars so a Top-N list fits without a scrollbar
            objects = dict(objects or {})
            objects.setdefault("categoryAxis", [{"properties": {
                "preferredCategoryWidth": lit(10), "innerPadding": lit(25), "maxMarginFactor": lit(25),
                "fontSize": lit(8)}}])
            objects.setdefault("valueAxis", [{"properties": {"show": lit(False)}}])
            objects.setdefault("labels", [{"properties": {"show": lit(True), "fontSize": lit(8)}}])
        if objects:
            v["objects"] = objects
        vco = {} if vtype == "textbox" else {"subTitle": [{"properties": {"show": lit(False)}}]}
        if title or title_measure:
            vco.update(title_objs(title, title_measure))
        if container_objects:
            vco.update(container_objects)
        if vco:
            v["visualContainerObjects"] = vco
        if vtype not in ("textbox", "slicer"):
            v["drillFilterOtherVisuals"] = True
        vis = {"$schema": SCHEMA + "visualContainer/2.15.0/schema.json",
               "name": name or rid(self.key, vtype, str(self.z)),
               "position": {"x": x, "y": y, "z": self.z * 1000, "height": h, "width": w, "tabOrder": self.z * 1000},
               "visual": v}
        if filters:
            vis["filterConfig"] = {"filters": filters}
        self.visuals.append(vis)
        return vis

    # ---------- building blocks
    def header(self, subtitle):
        paragraphs = [{"textRuns": [
            {"value": "PhonePe Pulse", "textStyle": {"fontWeight": "bold", "fontSize": "20pt", "color": WHITE}},
            {"value": "   |   " + subtitle, "textStyle": {"fontSize": "14pt", "color": "#D9C9F5"}}]}]
        self.add("textbox", 0, 0, W, 52,
                 objects={"general": [{"properties": {"paragraphs": paragraphs}}]},
                 container_objects={"background": [{"properties": {"show": lit(True),
                                                                   "color": {"solid": {"color": lit(DARK)}},
                                                                   "transparency": lit(0)}}],
                                    "border": [{"properties": {"show": lit(False)}}]})

    def slicer(self, field, label, x, y, w=150, h=52, single=False, extra_filters=None):
        objs = {"data": [{"properties": {"mode": lit("Dropdown")}}],
                "header": [{"properties": {"show": lit(True), "fontColor": {"solid": {"color": lit(PURPLE)}},
                                           "bold": lit(True), "textSize": lit(9)}}],
                "items": [{"properties": {"textSize": lit(9)}}]}
        if single:
            objs["selection"] = [{"properties": {"strictSingleSelect": lit(True)}}]
        self.add("slicer", x, y, w, h, roles={"Values": [(field, label)]}, objects=objs, filters=extra_filters)

    def card(self, measure, label, x, y, w, h, size=14, show_label=True):
        pad = {"padding": [{"properties": {"top": lit(0), "bottom": lit(0), "left": lit(4), "right": lit(4)}}]}
        self.add("card", x, y, w, h, roles={"Values": [(mea(measure), label)]}, container_objects=pad,
                 objects={"labels": [{"properties": {"fontSize": lit(size), "color": {"solid": {"color": lit("#391C70")}}}}],
                          "categoryLabels": [{"properties": {"show": lit(show_label), "fontSize": lit(9)}}]})

    def text(self, x, y, w, h, paragraphs):
        self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paragraphs}}]})


def flag_filter(measure, name):
    return {"name": name, "field": mea(measure), "type": "Advanced",
            "filter": {"Version": 2, "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
                       "Where": [{"Condition": {"Comparison": {"ComparisonKind": 0,
                                                               "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}},
                                                                                    "Property": measure}},
                                                               "Right": {"Literal": {"Value": "1L"}}}}}]},
            "howCreated": "User"}


def not_blank_filter(measure, name):
    return {"name": name, "field": mea(measure), "type": "Advanced",
            "filter": {"Version": 2, "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
                       "Where": [{"Condition": {"Not": {"Expression": {"Comparison": {
                           "ComparisonKind": 0,
                           "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": measure}},
                           "Right": {"Literal": {"Value": "null"}}}}}}}]},
            "howCreated": "User"}


YEAR, QTR = col("dim_period", "year"), col("dim_period", "quarter")
REGION, STATE = col("dim_state", "region"), col("dim_state", "state")
DISTRICT = col("dim_district", "district_label")
CATEGORY, BRAND = col("fact_txn_category", "category"), col("fact_user_brand", "brand")
PERIOD_LBL = col("dim_period", "year_quarter_label")


def common_slicers(p, extras):
    """Year, Quarter, Region, State, District + page-specific dropdowns, in one row under the header."""
    items = [(YEAR, "Year", False), (QTR, "Quarter", False), (REGION, "Region", False),
             (STATE, "State (blank = All India)", False), (DISTRICT, "District", False)] + extras
    w = (W - 24 - 8 * (len(items) - 1)) // len(items)
    for i, (f, label, single) in enumerate(items):
        flt = [not_blank_filter("District Has Data", "f_dist")] if f is DISTRICT else None
        p.slicer(f, label, 12 + i * (w + 8), 60, w=w, single=single, extra_filters=flt)


TOP_CONTROLS = [(col("Top Metric", "Rank By"), "Rank by", True), (col("Top N", "Top N"), "Top N", True),
                (col("Top Level", "Level"), "States / Districts", True)]


def top_n_block(p, x, y, w, h):
    p.add("clusteredBarChart", x, y, w, h,
          roles={"Category": [(col("Top List", "Name"), "Name")], "Y": [(mea("Top Metric Value"), "Value")]},
          title_measure="Top Title", filters=[flag_filter("Top N Flag", "f_topn")],
          sort=(mea("Top Metric Value"), "Descending"))


MAP_ITEM = "india_states.topojson"      # stored in StaticResources/RegisteredResources


def shape_map(p, x, y, w, h, measure, title=None, title_measure=None):
    shape = {"shape": [{"properties": {
        "datasourceType": lit("file_upload"),
        "map": {"geoJson": {"type": lit("packaged"), "name": lit(MAP_ITEM),
                            "content": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                                                         "PackageType": 1, "ItemName": MAP_ITEM}}}}},
        "projectionEnum": lit("mercator")}}],
        # explicit sequential gradient (one purple hue, light = low, dark = high)
        "dataPoint": [{"properties": {"fillRule": {"linearGradient2": {
            "min": {"color": lit("#E4DAF7")}, "max": {"color": lit("#2B1157")},
            "nullColoringStrategy": {"strategy": lit("asZero")}}}}}]}
    p.add("shapeMap", x, y, w, h, objects=shape,
          roles={"Category": [(STATE, "State")], "Value": [(mea(measure), measure)],   # shapeMap roles: Category/Series/Value/Tooltips
                 "Tooltips": [(mea("Total Transactions"), None), (mea("Payment Value (Rs Cr)"), None),
                              (mea("Avg Transaction Value"), None), (mea("Registered Users"), None),
                              (mea("Transactions YoY %"), None)]},
          title=title, title_measure=title_measure)


def build_pages():
    pages = []
    RX, RW = 784, W - 784 - 12          # right panel

    # ---------- 1 Transactions (Pulse-style home)
    p = Page("transactions", "Transactions")
    p.header("Transactions  ·  2018-2022")
    common_slicers(p, [(CATEGORY, "Category", False), (col("Map Metric", "Metric"), "Map shows", True)] + TOP_CONTROLS)
    shape_map(p, 12, 120, 760, 588, "Selected Map Metric", title_measure="Map Title")
    p.card("Selection Label", "Selection", RX, 120, RW, 38, size=10, show_label=False)
    cw = (RW - 24) // 4
    kx = [RX + i * (cw + 8) for i in range(4)]
    p.card("Total Transactions", "Transactions", kx[0], 164, cw, 64, size=13)
    p.card("Payment Value (Rs Cr)", "Value (Rs Cr)", kx[1], 164, cw, 64, size=13)
    p.card("Avg Transaction Value", "Avg txn value", kx[2], 164, cw, 64, size=13)
    p.card("Transactions YoY %", "YoY (latest yr)", kx[3], 164, cw, 64, size=13)
    p.add("clusteredBarChart", RX, 236, RW, 232,
          roles={"Category": [(CATEGORY, "Category")], "Y": [(mea("Total Transactions"), "Transactions")],
                 "Tooltips": [(mea("Category Share % (Count)"), None), (mea("Category Share % (Value)"), None),
                              (mea("Avg Transaction Value"), None)]},
          title="Categories", sort=(mea("Total Transactions"), "Descending"))
    top_n_block(p, RX, 474, RW, 234)
    pages.append(p)

    # ---------- 2 Users
    p = Page("users", "Users")
    p.header("Users  ·  registered users, engagement, devices")
    common_slicers(p, [(BRAND, "Device brand", False)] + TOP_CONTROLS)
    shape_map(p, 12, 120, 760, 588, "Registered Users", title="India - registered users by state")
    p.card("Selection Label", "Selection", RX, 120, RW, 38, size=10, show_label=False)
    p.card("Registered Users", "Registered users", kx[0], 164, cw, 64, size=13)
    p.card("Users Added", "Users added", kx[1], 164, cw, 64, size=13)
    p.card("Registered Users YoY %", "Users YoY", kx[2], 164, cw, 64, size=13)
    p.card("Transactions per User", "Txn per user (qtr)", kx[3], 164, cw, 64, size=13)
    p.add("clusteredBarChart", RX, 236, RW, 232,
          roles={"Category": [(BRAND, "Brand")], "Y": [(mea("Brand Share %"), "Share of users")]},
          title="Device brands (data up to 2022 Q1)", sort=(mea("Brand Share %"), "Descending"))
    top_n_block(p, RX, 474, RW, 234)
    pages.append(p)

    # ---------- 3 Growth & Trends
    p = Page("growth", "Growth & Trends")
    p.header("Growth & Trends  ·  YoY, QoQ, CAGR")
    common_slicers(p, [(CATEGORY, "Transaction category", False),
                       (col("Trend Metric", "Trend Metric"), "Trend metric", True),
                       (col("Growth Type", "Growth"), "Growth type", True)])
    half = (W - 24 - 8) // 2
    p.add("lineChart", 12, 120, half, 290,
          roles={"Category": [(PERIOD_LBL, "Quarter")], "Y": [(mea("Trend Value"), "Value")]},
          title_measure="Trend Title")
    p.add("clusteredColumnChart", 12 + half + 8, 120, half, 290,
          roles={"Category": [(PERIOD_LBL, "Quarter")], "Y": [(mea("Transactions Growth %"), "Growth %")]},
          title_measure="Growth Title")
    c3 = (half - 16) // 3
    p.card("Transactions CAGR %", "Transactions CAGR", 12, 418, c3, 84)
    p.card("Payment Value CAGR %", "Payment value CAGR", 12 + c3 + 8, 418, c3, 84)
    p.card("Registered Users CAGR %", "Users CAGR", 12 + 2 * (c3 + 8), 418, c3, 84)
    p.add("hundredPercentStackedColumnChart", 12, 510, half, 198,
          roles={"Category": [(YEAR, "Year")], "Series": [(CATEGORY, "Category")],
                 "Y": [(mea("Total Transactions"), "Transactions")]},
          title="Category mix by year (share of transactions)")
    qx = 12 + half + 8
    p.add("clusteredBarChart", qx, 418, 250, 290,
          roles={"Category": [(STATE, "State")], "Y": [(mea("State Value CAGR % (2018-22)"), "Value CAGR")]},
          title="Payment value CAGR 2018-22 by state", sort=(mea("State Value CAGR % (2018-22)"), "Descending"))
    p.add("tableEx", qx + 258, 418, W - 12 - (qx + 258), 290,
          roles={"Values": [(STATE, "State"), (mea("Transactions YoY %"), "Txn YoY"),
                            (mea("Payment Value YoY %"), "Value YoY"), (mea("Registered Users YoY %"), "Users YoY")]},
          title="State YoY growth", sort=(mea("Transactions YoY %"), "Descending"),
          objects={"values": [{"properties": {"fontSize": lit(8)}}], "columnHeaders": [{"properties": {"fontSize": lit(8)}}]})
    pages.append(p)

    # ---------- 4 Top Performers (top_* files)
    p = Page("top", "Top Performers")
    p.header("Top Performers  ·  top districts and states")
    common_slicers(p, [(col("Top N", "Top N"), "Top N", True)])
    for i, (cat, m, flag, t, srt) in enumerate([
        (col("fact_top_transaction", "district"), "Top File Transactions", "Top File Txn Flag",
         "Top districts by transactions", "Top File Transactions"),
        (col("fact_top_user", "district"), "Top File Users", "Top File Users Flag",
         "Top districts by registered users", "Top File Users"),
        (STATE, "Total Transactions", "Top State Txn Flag", "Top states by transactions", "Total Transactions"),
        (STATE, "Registered Users", "Top State Users Flag", "Top states by registered users", "Registered Users"),
    ]):
        x = 12 + (i % 2) * (half + 8)
        y = 120 + (i // 2) * 298
        p.add("clusteredBarChart", x, y, half, 290,
              roles={"Category": [(cat, "Name")], "Y": [(mea(m), m)]},
              title=t, filters=[flag_filter(flag, f"f_{i}")], sort=(mea(srt), "Descending"))
    pages.append(p)

    # ---------- 5 State Detail (drill-through)
    p = Page("state", "State Detail", drillthrough_field=STATE)
    p.header("State Detail  ·  right-click a state > Drill through")
    p.card("Selection Label", "Selection", 12, 60, 400, 52, size=13, show_label=False)
    c4 = (W - 24 - 24) // 4
    for i, (m, lbl) in enumerate([("Total Transactions", "Transactions"), ("Payment Value (Rs Cr)", "Payment value (Rs Cr)"),
                                  ("Registered Users", "Registered users"), ("Transactions YoY %", "Transactions YoY")]):
        p.card(m, lbl, 12 + i * (c4 + 8), 120, c4, 76)
    p.add("clusteredBarChart", 12, 204, 400, 504,
          roles={"Category": [(col("dim_district", "district"), "District")],
                 "Y": [(mea("District Transactions"), "Transactions")]},
          title="Districts by transactions", sort=(mea("District Transactions"), "Descending"))
    p.add("lineChart", 420, 204, W - 432, 250,
          roles={"Category": [(PERIOD_LBL, "Quarter")], "Y": [(mea("Total Transactions"), "Transactions")]},
          title="Quarterly transactions")
    hw = (W - 432 - 8) // 2
    p.add("donutChart", 420, 462, hw, 246,
          roles={"Category": [(CATEGORY, "Category")], "Y": [(mea("Total Transactions"), "Transactions")]},
          title="Category split")
    p.add("clusteredBarChart", 420 + hw + 8, 462, hw, 246,
          roles={"Category": [(BRAND, "Brand")], "Y": [(mea("Brand Share %"), "Share")]},
          title="Device brands (to 2022 Q1)", sort=(mea("Brand Share %"), "Descending"))
    pages.append(p)

    # ---------- 6 Insights
    p = Page("insights", "Insights")
    p.header("Insights & Recommendations")
    insights = [
        ("Hyper-growth", "Payment value grew from Rs 1.62 to Rs 64.27 lakh Cr (2018-2022), a 150.8% CAGR. Transactions CAGR 145.6%."),
        ("Merchant payments are the core", "Share of transactions rose from 10% to 53% and overtook peer-to-peer in 2021. Push merchant QR in tier-2/3 towns."),
        ("Value is still P2P", "P2P = 78% of value (avg ~Rs 3,300 per payment vs ~Rs 580 for merchant). Cross-sell financial products to P2P users."),
        ("Financial services gap", "Only 0.04% of 2022 transactions. Insurance, mutual funds and gold are the clearest upsell."),
        ("Engagement beats acquisition", "Transactions per user per quarter went from 2.9 to 27.7 while users grew 4.7 Cr -> 43.4 Cr."),
        ("Concentrated geography", "Top 5 states (Telangana, Maharashtra, Karnataka, Andhra Pradesh, Rajasthan) = 54% of value; South = 39%."),
        ("North-East white space", "Only 1.3% of value. Regional-language campaigns and merchant onboarding drives."),
        ("Urban hubs", "Bengaluru Urban and Hyderabad ~300 Cr transactions each in 2022; top 10 districts = 34% of volume."),
        ("COVID accelerated adoption", "-10.7% in 2020 Q2, then +40% next quarter and a steeper growth curve."),
        ("Budget Android base", "Xiaomi, Vivo, Samsung, Oppo, Realme = 84% of users. Keep the app light; OEM partnerships."),
    ]
    paras = []
    for i, (h, b) in enumerate(insights, 1):
        paras.append({"textRuns": [{"value": f"{i}. {h}: ", "textStyle": {"fontWeight": "bold", "fontSize": "12pt", "color": PURPLE}},
                                   {"value": b, "textStyle": {"fontSize": "12pt", "color": INK}}]})
        paras.append({"textRuns": [{"value": " ", "textStyle": {"fontSize": "5pt"}}]})
    paras.append({"textRuns": [{"value": "Data: PhonePe Pulse 2018 Q1 - 2022 Q4 (brand data to 2022 Q1). Amounts are nominal; registered users = sign-ups, not active users.",
                                "textStyle": {"fontSize": "9pt", "color": "#6B6480", "fontStyle": "italic"}}]})
    p.text(24, 68, W - 48, H - 80, paras)
    pages.append(p)
    return pages


def build_report(pages):
    d = RP / "definition"
    pages_dir = d / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    pages_dir.mkdir(parents=True)
    for p in pages:
        pd_ = pages_dir / p.name
        (pd_ / "visuals").mkdir(parents=True)
        page = {"$schema": SCHEMA + "page/2.1.0/schema.json", "name": p.name, "displayName": p.display,
                "displayOption": "FitToPage", "height": H, "width": W}
        if p.drill:
            page["pageBinding"] = {"name": rid("binding", p.key), "type": "Drillthrough",
                                   "parameters": [{"name": rid("param", p.key), "boundFilter": "f_drill_state",
                                                   "fieldExpr": p.drill}]}
            page["filterConfig"] = {"filters": [{"name": "f_drill_state", "field": p.drill, "type": "Categorical",
                                                 "howCreated": "Drillthrough"}]}
        (pd_ / "page.json").write_text(json.dumps(page, indent=2, ensure_ascii=False), encoding="utf-8")
        for v in p.visuals:
            vd = pd_ / "visuals" / v["name"]
            vd.mkdir()
            (vd / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")
    (pages_dir / "pages.json").write_text(json.dumps(
        {"$schema": SCHEMA + "pagesMetadata/1.1.0/schema.json", "pageOrder": [p.name for p in pages],
         "activePageName": pages[0].name}, indent=2), encoding="utf-8")

    # custom theme
    theme_src = ROOT / "powerbi" / "phonepe_theme.json"
    reg = RP / "StaticResources" / "RegisteredResources"
    reg.mkdir(parents=True, exist_ok=True)
    shutil.copy(theme_src, reg / "PhonePe_Pulse_theme.json")
    for old in reg.glob("india_states*.topojson"):          # copies Power BI made on manual uploads
        old.unlink()
    shutil.copy(ROOT / "powerbi" / MAP_ITEM, reg / MAP_ITEM)
    rep_path = d / "report.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    base_ver = rep["themeCollection"]["baseTheme"]["reportVersionAtImport"]
    rep["themeCollection"]["customTheme"] = {"name": "PhonePe_Pulse_theme.json", "reportVersionAtImport": base_ver,
                                             "type": "RegisteredResources"}
    rep["resourcePackages"] = [rp for rp in rep["resourcePackages"] if rp["name"] != "RegisteredResources"]
    rep["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources",
                                    "items": [{"name": MAP_ITEM, "path": MAP_ITEM, "type": "ShapeMap"},
                                              {"name": "PhonePe_Pulse_theme.json", "path": "PhonePe_Pulse_theme.json",
                                               "type": "CustomTheme"}]})
    rep_path.write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    import sys
    if "--report-only" not in sys.argv:
        build_model()
        print("model written")
    pages = build_pages()
    build_report(pages)
    print(f"report written: {len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals")
