"""
PhonePe Pulse - data preparation.

Reads the six pre-processed CSVs, validates them, standardises names,
merges them into analysis / Power BI ready tables and writes KPI + growth tables.

Run from the project folder:  python src/prepare_data.py
Outputs  -> data/clean/*.csv   and   data/clean/data_quality_report.json
"""
from pathlib import Path
import json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "clean"
OUT.mkdir(parents=True, exist_ok=True)

FILES = ["aggregated_transaction", "aggregated_user", "map_transaction",
         "map_user", "top_transaction", "top_user"]

# Raw slug -> official display name (matches the India GeoJSON 'ST_NM' property)
STATE_NAMES = {
    "andaman-&-nicobar-islands": "Andaman & Nicobar",
    "dadra-&-nagar-haveli-&-daman-&-diu": "Dadra and Nagar Haveli and Daman and Diu",
    "jammu-&-kashmir": "Jammu & Kashmir",
}
# Region grouping (used as an extra slicer)
REGION = {
    "North": ["Chandigarh", "Delhi", "Haryana", "Himachal Pradesh", "Jammu & Kashmir",
              "Ladakh", "Punjab", "Rajasthan", "Uttarakhand", "Uttar Pradesh"],
    "South": ["Andhra Pradesh", "Karnataka", "Kerala", "Puducherry", "Tamil Nadu",
              "Telangana", "Lakshadweep", "Andaman & Nicobar"],
    "East": ["Bihar", "Jharkhand", "Odisha", "West Bengal"],
    "West": ["Goa", "Gujarat", "Maharashtra", "Dadra and Nagar Haveli and Daman and Diu"],
    "Central": ["Chhattisgarh", "Madhya Pradesh"],
    "North-East": ["Arunachal Pradesh", "Assam", "Manipur", "Meghalaya", "Mizoram",
                   "Nagaland", "Sikkim", "Tripura"],
}
STATE_TO_REGION = {s: r for r, ss in REGION.items() for s in ss}


def state_name(slug: str) -> str:
    return STATE_NAMES.get(slug, slug.replace("-", " ").title())


def district_name(raw: str) -> str:
    name = raw.strip().lower()
    if name.endswith(" district"):
        name = name[: -len(" district")]
    return name.title()


def load():
    d = {f: pd.read_csv(ROOT / f"{f}.csv", index_col=0) for f in FILES}
    return d


def main():
    d = load()
    report = {"raw_shapes": {f: list(df.shape) for f, df in d.items()},
              "nulls": {f: int(df.isna().sum().sum()) for f, df in d.items()},
              "duplicates": {f: int(df.duplicated().sum()) for f, df in d.items()}}

    # ---- standardise ------------------------------------------------------
    for f, df in d.items():
        df["state"] = df.pop("states").map(state_name)
        df["region"] = df["state"].map(STATE_TO_REGION)
        assert df["region"].notna().all(), f"region missing in {f}"
        df["period"] = df["year"].astype(str) + "-Q" + df["quarter"].astype(str)
        df["period_date"] = pd.PeriodIndex.from_fields(
            year=df["year"], quarter=df["quarter"], freq="Q").to_timestamp()
        if "district" in df:
            df["district"] = df["district"].map(district_name)

    at, au = d["aggregated_transaction"], d["aggregated_user"]
    mt, mu = d["map_transaction"], d["map_user"]
    tt, tu = d["top_transaction"], d["top_user"]

    at = at.rename(columns={"trans_type": "category", "trans_counts": "txn_count",
                            "amount": "txn_amount"})
    au = au.rename(columns={"user_counts": "brand_users", "percentage": "brand_share"})
    mt = mt.rename(columns={"trans_counts": "txn_count", "amount": "txn_amount"})
    mu = mu.rename(columns={"registered_user_counts": "registered_users"})
    tt = tt.rename(columns={"trans_counts": "txn_count", "amount": "txn_amount"})
    tu = tu.rename(columns={"registered_user_counts": "registered_users"})

    # ---- validation checks -----------------------------------------------
    key = ["state", "year", "quarter"]
    chk_at = at.groupby(key)[["txn_count", "txn_amount"]].sum()
    chk_mt = mt.groupby(key)[["txn_count", "txn_amount"]].sum()
    report["agg_vs_map_transaction_max_rel_diff"] = float(
        ((chk_at - chk_mt).abs() / chk_mt).max().max())
    chk_au = au.groupby(key)["brand_users"].sum()
    chk_mu = mu.groupby(key)["registered_users"].sum()
    common = chk_au.index.intersection(chk_mu.index)
    report["agg_user_vs_map_user_max_rel_diff"] = float(
        ((chk_au[common] - chk_mu[common]).abs() / chk_mu[common]).max())
    report["brand_data_last_period"] = au["period"].max()
    report["top_files_note"] = ("top_* files hold a subset of districts per state/quarter "
                                "(the top districts); figures equal the matching map_* rows.")
    m = tt.merge(mt, on=key + ["district"], how="left", suffixes=("_top", "_map"))
    report["top_transaction_rows_matched_in_map"] = float(m["txn_count_map"].notna().mean())
    report["periods"] = sorted(at["period"].unique().tolist())
    report["states"] = int(at["state"].nunique())
    report["districts"] = int(mt.groupby(["state", "district"]).ngroups)

    # ---- dimension + fact tables (Power BI star schema) ------------------
    dim_state = (pd.DataFrame({"state": sorted(at["state"].unique())})
                 .assign(region=lambda x: x["state"].map(STATE_TO_REGION),
                         country="India",
                         map_location=lambda x: x["state"] + ", India"))
    dim_period = (at[["year", "quarter", "period", "period_date"]].drop_duplicates()
                  .sort_values(["year", "quarter"]).reset_index(drop=True))
    dim_period["period_index"] = np.arange(1, len(dim_period) + 1)

    cols_t = ["state", "region", "year", "quarter", "period", "period_date"]
    fact_txn_category = at[cols_t + ["category", "txn_count", "txn_amount"]]
    fact_txn_district = mt[cols_t + ["district", "txn_count", "txn_amount"]]
    fact_user_district = mu[cols_t + ["district", "registered_users"]]
    fact_user_brand = au[cols_t + ["brand", "brand_users", "brand_share"]]
    fact_top_txn = tt[cols_t + ["district", "txn_count", "txn_amount"]]
    fact_top_user = tu[cols_t + ["district", "registered_users"]]

    # ---- merged state-quarter table (all metrics in one place) ----------
    st_txn = mt.groupby(cols_t, as_index=False)[["txn_count", "txn_amount"]].sum()
    st_usr = mu.groupby(cols_t, as_index=False)["registered_users"].sum()
    cat_wide = (at.pivot_table(index=key, columns="category", values="txn_count", aggfunc="sum")
                .add_prefix("count_").reset_index())
    merged = st_txn.merge(st_usr, on=cols_t, how="outer").merge(cat_wide, on=key, how="left")
    merged = merged.sort_values(["state", "year", "quarter"]).reset_index(drop=True)
    merged["avg_txn_value"] = merged["txn_amount"] / merged["txn_count"]
    merged["txn_per_user"] = merged["txn_count"] / merged["registered_users"]
    g = merged.groupby("state")
    for c in ["txn_count", "txn_amount", "registered_users"]:
        merged[f"{c}_qoq_pct"] = g[c].pct_change(1) * 100
        merged[f"{c}_yoy_pct"] = g[c].pct_change(4) * 100   # same quarter, previous year

    # ---- yearly KPI + CAGR ------------------------------------------------
    yearly = (merged.groupby("year")
              .agg(txn_count=("txn_count", "sum"), txn_amount=("txn_amount", "sum"))
              .join(merged[merged["quarter"] == 4].groupby("year")["registered_users"].sum()
                    .rename("registered_users_end")))
    yearly["avg_txn_value"] = yearly["txn_amount"] / yearly["txn_count"]
    for c in ["txn_count", "txn_amount", "registered_users_end"]:
        yearly[f"{c}_yoy_pct"] = yearly[c].pct_change() * 100
    yearly = yearly.reset_index()

    y0, y1 = merged["year"].min(), merged["year"].max()
    n = y1 - y0
    sy = (merged.groupby(["state", "year"])
          .agg(txn_count=("txn_count", "sum"), txn_amount=("txn_amount", "sum")))
    su = merged[merged["quarter"] == 4].set_index(["state", "year"])["registered_users"]
    cagr = pd.DataFrame({
        "txn_count_cagr_pct": (sy["txn_count"].xs(y1, level=1) / sy["txn_count"].xs(y0, level=1)) ** (1 / n) - 1,
        "txn_amount_cagr_pct": (sy["txn_amount"].xs(y1, level=1) / sy["txn_amount"].xs(y0, level=1)) ** (1 / n) - 1,
        "users_cagr_pct": (su.xs(y1, level=1) / su.xs(y0, level=1)) ** (1 / n) - 1,
    }) * 100
    cagr = cagr.join(sy.xs(y1, level=1).add_suffix(f"_{y1}")).reset_index()
    cagr["region"] = cagr["state"].map(STATE_TO_REGION)

    # ---- write ------------------------------------------------------------
    outputs = {
        "dim_state": dim_state, "dim_period": dim_period,
        "fact_txn_category": fact_txn_category, "fact_txn_district": fact_txn_district,
        "fact_user_district": fact_user_district, "fact_user_brand": fact_user_brand,
        "fact_top_transaction": fact_top_txn, "fact_top_user": fact_top_user,
        "phonepe_merged_state_quarter": merged, "kpi_yearly_india": yearly,
        "kpi_state_cagr": cagr,
    }
    for name, df in outputs.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    report["outputs"] = {k: list(v.shape) for k, v in outputs.items()}
    (OUT / "data_quality_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
