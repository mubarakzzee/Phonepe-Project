# PhonePe Pulse — Data Visualization and Exploration

Interactive geo dashboard (Power BI) and analysis of PhonePe Pulse data: 2018 Q1 – 2022 Q4, 36 states/UTs, 732 districts.

## Project structure

```
Phonepe Project/
├── *.csv                          raw files given with the brief (6)
├── src/
│   ├── prepare_data.py            validate, clean, merge -> data/clean/
│   ├── make_powerbi_assets.py     star-schema tables, India TopoJSON, theme -> powerbi/
│   └── build_notebook.py          builds the analysis notebook
├── data/clean/                    merged + KPI tables, data_quality_report.json
├── notebooks/
│   ├── phonepe_analysis.ipynb     KPIs, YoY/QoQ/CAGR, Top N, insights (executed)
│   └── phonepe_analysis.html      same, viewable in any browser
└── powerbi/
    ├── Power_BI_Build_Guide.md    step-by-step dashboard build (start here)
    ├── DAX_measures.dax           all measures and helper tables
    ├── india_states.topojson      custom map for the Shape Map visual
    ├── phonepe_theme.json         report theme
    └── data/*.csv                 10 tables to import
```

## Re-run the pipeline

```bash
python src/prepare_data.py
python src/make_powerbi_assets.py data/geo/india_states.geojson
python src/build_notebook.py
jupyter nbconvert --to notebook --execute --inplace notebooks/phonepe_analysis.ipynb
```

`data/geo/india_states.geojson` is the public India states file (36 states/UTs, property `ST_NM`).

## Data preparation

- No nulls or duplicates in any file. Aggregated and map files agree exactly, so the data is consistent.
- State slugs → official names matching the map; district names cleaned (" district" removed, title case).
- Registered users is cumulative, so it is never summed across quarters (the last quarter of a selection is used).
- Brand data ends at 2022 Q1.

## Headline results

| KPI | 2018 | 2022 | CAGR |
|---|---|---|---|
| Transactions | 108 Cr | 3,930 Cr | 145.6% |
| Payment value | ₹1.62 lakh Cr | ₹64.27 lakh Cr | 150.8% |
| Registered users (year end) | 10.2 Cr | 43.4 Cr | 43.5% |

- Merchant payments rose from 10% to 53% of transactions and overtook peer-to-peer in 2021. P2P is still 78% of value.
- Top 5 states (Telangana, Maharashtra, Karnataka, Andhra Pradesh, Rajasthan) hold 54% of value. The South holds 39% and the North-East 1.3%.
- Transactions per user per quarter went from 2.9 to 27.7. Engagement grew faster than sign-ups.
- COVID: −10.7% in 2020 Q2, then +40% the next quarter.
