"""
Builds the Power BI import pack from data/clean (run prepare_data.py first).

  powerbi/data/*.csv            star-schema tables (keys only in facts, no duplicate slicer columns)
  powerbi/india_states.topojson custom map for the Shape Map visual (key property: ST_NM)
  powerbi/phonepe_theme.json    PhonePe-purple report theme

Usage:  python src/make_powerbi_assets.py <path-to-india_states.geojson>
"""
from pathlib import Path
import json
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
PBI = ROOT / "powerbi"
DATA = PBI / "data"
DATA.mkdir(parents=True, exist_ok=True)


def tables():
    r = lambda n: pd.read_csv(CLEAN / f"{n}.csv")
    dim_state = r("dim_state")
    dim_period = r("dim_period")
    dim_period["year_quarter_label"] = dim_period["year"].astype(str) + " Q" + dim_period["quarter"].astype(str)

    ftd, fud = r("fact_txn_district"), r("fact_user_district")
    dim_district = (pd.concat([ftd[["state", "district"]], fud[["state", "district"]]])
                    .drop_duplicates().sort_values(["state", "district"]).reset_index(drop=True))
    dim_district["district_key"] = dim_district["state"] + " | " + dim_district["district"]
    dim_district["district_label"] = dim_district["district"] + " (" + dim_district["state"] + ")"

    def keyed(df, district=False):
        df = df.drop(columns=["region", "year", "quarter", "period_date"])
        if district:
            df.insert(0, "district_key", df["state"] + " | " + df["district"])
            df = df.drop(columns=["district"])
        return df

    out = {
        "dim_state": dim_state,
        "dim_period": dim_period,
        "dim_district": dim_district,
        "fact_txn_category": keyed(r("fact_txn_category")),
        "fact_txn_district": keyed(ftd, district=True),
        "fact_user_district": keyed(fud, district=True),
        "fact_user_brand": keyed(r("fact_user_brand")),
        # top_* keep their own district name (they are a 'top districts' snapshot list)
        "fact_top_transaction": keyed(r("fact_top_transaction")),
        "fact_top_user": keyed(r("fact_top_user")),
        "kpi_state_cagr": r("kpi_state_cagr").drop(columns=["region"]),
    }
    for n, df in out.items():
        df.to_csv(DATA / f"{n}.csv", index=False)
        print(f"{n:24s} {df.shape}")


def geojson_to_topojson(src: Path, dst: Path, decimals: int = 4):
    """Minimal GeoJSON -> TopoJSON (one arc per ring, no arc sharing). Valid for Power BI Shape Map."""
    g = json.loads(src.read_text(encoding="utf-8"))
    arcs, geoms = [], []

    def ring_to_arc(ring):
        pts, last = [], None
        for x, y in ring:
            p = [round(x, decimals), round(y, decimals)]
            if p != last:
                pts.append(p)
                last = p
        arcs.append(pts)
        return len(arcs) - 1

    for f in g["features"]:
        geom = f["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        arc_polys = [[[ring_to_arc(r)] for r in poly] for poly in polys]
        geoms.append({"type": "MultiPolygon", "arcs": arc_polys,
                      "properties": {"ST_NM": f["properties"]["ST_NM"]}})

    topo = {"type": "Topology",
            "objects": {"india_states": {"type": "GeometryCollection", "geometries": geoms}},
            "arcs": arcs}
    dst.write_text(json.dumps(topo, separators=(",", ":")), encoding="utf-8")
    names = sorted(x["properties"]["ST_NM"] for x in geoms)
    data_states = set(pd.read_csv(CLEAN / "dim_state.csv")["state"])
    missing = data_states - set(names)
    print(f"topojson: {len(geoms)} states, {dst.stat().st_size/1e6:.2f} MB, unmatched data states: {missing or 'none'}")


THEME = {
    "name": "PhonePe Pulse",
    "dataColors": ["#6739B7", "#F2A900", "#1BAF7A", "#E87BA4", "#2A78D6", "#EB6834", "#008300", "#E34948"],
    "background": "#FFFFFF",
    "foreground": "#1E1438",
    "tableAccent": "#6739B7",
    "good": "#0CA30C", "neutral": "#F2A900", "bad": "#D03B3B",
    "maximum": "#2B1157", "center": "#9C7CD9", "minimum": "#EDE6F8",
    "visualStyles": {
        "*": {"*": {
            "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 12, "fontColor": {"solid": {"color": "#1E1438"}}}],
            "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": "#E4DCF3"}}, "radius": 8}],
            "dropShadow": [{"show": False}],
        }},
        "page": {"*": {"background": [{"color": {"solid": {"color": "#F4F0FB"}}, "transparency": 0}]}},
        "slicer": {"*": {
            "data": [{"mode": "Dropdown"}],
            "items": [{"fontColor": {"solid": {"color": "#1E1438"}}}],
            "header": [{"fontColor": {"solid": {"color": "#6739B7"}}, "fontFamily": "Segoe UI Semibold"}],
        }},
        "card": {"*": {
            "labels": [{"color": {"solid": {"color": "#391C70"}}, "fontSize": 24}],
            "categoryLabels": [{"color": {"solid": {"color": "#6B6480"}}}],
        }},
    },
}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tables()
    geojson_to_topojson(Path(sys.argv[1]), PBI / "india_states.topojson")
    (PBI / "phonepe_theme.json").write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    print("theme written")
