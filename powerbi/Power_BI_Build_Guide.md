# PhonePe Pulse — Power BI Build Guide

Follow the steps in order. Everything you need is in this `powerbi/` folder:

| File | Use |
|---|---|
| `data/*.csv` | 10 clean tables to import (star schema) |
| `DAX_measures.dax` | every table formula and measure, ready to copy |
| `india_states.topojson` | India state map for the **Shape Map** visual |
| `phonepe_theme.json` | PhonePe purple report theme |

Reference numbers to check your cards against are in `notebooks/phonepe_analysis.ipynb`, section 6
(also listed in **Step 10** below).

**Final report pages:** 1 Transactions (Pulse-style home) · 2 Users · 3 Growth & Trends · 4 Top Performers ·
5 State Detail (drill-through) · 6 Insights

---

## Step 1 — Setup (one time)

1. Open Power BI Desktop → **File → Options and settings → Options → Preview features** → tick **Shape map visual** → OK → restart Power BI.
2. Blank report → **View → Themes → Browse for themes** → pick `phonepe_theme.json`.
3. **File → Save as** → `PhonePe_Pulse_Dashboard.pbix` (save in the project folder).

## Step 2 — Import data

1. **Home → Get data → Text/CSV**, import each file from `powerbi/data/` (10 files). Click **Load** for each.
2. In **Table view**, check the types:
   - `dim_period[period_date]` → Date; `year`, `quarter`, `period_index` → Whole number
   - all `txn_count`, `registered_users`, `brand_users` → Whole number
   - all `txn_amount` → Decimal number; `brand_share` → Percentage
3. `dim_period`: select column `period` → **Column tools → Sort by column → period_index**. Do the same for `year_quarter_label`.
4. `dim_state[state]` → **Column tools → Data category → State or Province**.

## Step 3 — Relationships (Model view)

Delete any relationships Power BI auto-created, then drag these (all **Many-to-one (\*:1), single direction**):

| From (many side) | To (one side) |
|---|---|
| `fact_txn_category[state]`, `fact_txn_district[state]`, `fact_user_district[state]`, `fact_user_brand[state]`, `fact_top_transaction[state]`, `fact_top_user[state]`, `kpi_state_cagr[state]` | `dim_state[state]` |
| `fact_txn_category[period]`, `fact_txn_district[period]`, `fact_user_district[period]`, `fact_user_brand[period]`, `fact_top_transaction[period]`, `fact_top_user[period]` | `dim_period[period]` |
| `fact_txn_district[district_key]`, `fact_user_district[district_key]` | `dim_district[district_key]` |

```
                 dim_period
                     │
 fact_txn_category ──┼── fact_user_brand
 fact_top_*  ────────┤
 fact_txn_district ──┼── dim_district
 fact_user_district ─┘
                     │
                 dim_state ── kpi_state_cagr
```

Hide the `state`, `period`, `district_key` columns in the fact tables (right-click → Hide in report view) so slicers are only built from the `dim_` tables.

## Step 4 — Helper tables and measures

Open `DAX_measures.dax`.

1. **Modeling → New table** for each TABLE block: `_Measures`, `Map Metric`, `Top Metric`, `Growth Type`.
   - In `Map Metric` / `Top Metric` / `Growth Type`: select column `Metric`/`Growth` → **Sort by column → Order**.
2. **Numeric parameter:** **Modeling → New parameter → Numeric range** → Name `Top N`, Min 5, Max 20, Increment 5, Default 10 → untick "Add slicer" → Create.
3. **Field parameter "Top Level":** **Modeling → New parameter → Fields** → Name `Top Level` → add `dim_state[state]` and `dim_district[district_label]` → rename the items to **States** and **Districts** → Create.
4. **Field parameter "Trend Metric":** (do this after step 5) **New parameter → Fields** → Name `Trend Metric` → add measures `Total Transactions`, `Payment Value (Rs Cr)`, `Avg Transaction Value`, `Registered Users`, `Transactions per User`.
5. Select the `_Measures` table → **New measure** → paste every MEASURE block. After the first measure, delete column `x` from `_Measures`.
6. Set formats (Measure tools ribbon): counts → Whole number with separator; `%` measures → Percentage, 1 decimal; `Avg Transaction Value` → `₹` currency, 2 decimals.

> If a measure shows an error, check the table name spelling in the formula matches the imported table (e.g. `fact_txn_category`).

## Step 5 — The 14 dropdowns (brief asks for at least 10)

Insert → **Slicer**, then in Format → Slicer settings → **Style: Dropdown**. Turn on **Single select** where noted.

| # | Dropdown | Field | Notes |
|---|---|---|---|
| 1 | Data Type | (page navigator: Transactions / Users) | Insert → Buttons → **Navigator → Page navigator**; acts like Pulse's toggle |
| 2 | Year | `dim_period[year]` | |
| 3 | Quarter | `dim_period[quarter]` | |
| 4 | Region | `dim_state[region]` | |
| 5 | State | `dim_state[state]` | Rename header to "State (blank = All India)" |
| 6 | District | `dim_district[district_label]` | Visual filter: `District Has Data` **is not blank** → only districts of chosen state show |
| 7 | Transaction Category | `fact_txn_category[category]` | |
| 8 | Device Brand | `fact_user_brand[brand]` | Users page |
| 9 | Map Metric | `'Map Metric'[Metric]` | Single select, default "Transaction Count" |
| 10 | Rank By | `'Top Metric'[Metric]` | Single select |
| 11 | Top N | `'Top N'[Top N]` | Single select, default 10 |
| 12 | Top Level | `'Top Level'[Top Level]` | Single select: States / Districts |
| 13 | Trend Metric | `'Trend Metric'[Trend Metric]` | Single select (Growth page) |
| 14 | Growth Type | `'Growth Type'[Growth]` | Single select: YoY / QoQ |

**Sync across pages:** View → **Sync slicers** → sync Year, Quarter, Region, State, District on all pages.
**Note:** Transaction Category does not filter district visuals (the data has no category by district) — write this in a small text box under that slicer.

## Step 6 — Page 1 "Transactions" (Pulse-style home)

Canvas: Format page → Canvas settings → 16:9. Layout like PhonePe Pulse — map in the middle, KPI panel on the right:

```
┌──────────────────────────────────────────────────────────────────────┐
│ [PhonePe Pulse logo/title]   [Transactions | Users | Growth | Top]   │  ← dark purple band (#2B1157)
├──────────────────────────────────────────────────────────────────────┤
│ Year ▾  Quarter ▾  Region ▾  State ▾  District ▾  Category ▾  Map ▾  │
├───────────────────────────────────────────┬──────────────────────────┤
│                                           │ Selection Label (card)   │
│                                           │ Total Transactions       │
│          SHAPE MAP  (India)               │ Payment Value (Rs Cr)    │
│          colour = Selected Map Metric     │ Avg Transaction Value    │
│                                           │ Transactions YoY %       │
│                                           ├──────────────────────────┤
│                                           │ Categories (bar)         │
│                                           ├──────────────────────────┤
│                                           │ Rank By ▾ Top N ▾ Level ▾│
│                                           │ Top N bar chart          │
└───────────────────────────────────────────┴──────────────────────────┘
```

**Shape Map**
1. Insert the **Shape map** visual. Location = `dim_state[state]`; Color saturation = `Selected Map Metric`; Tooltips = `Total Transactions`, `Payment Value (Rs Cr)`, `Avg Transaction Value`, `Registered Users`, `Transactions YoY %`.
2. Format → **Map settings → Map type: Custom map** → Add map type → choose `india_states.topojson`. Projection: Mercator.
3. Format → Map settings → **View map keys**: all 36 states should be matched (names are already identical). Fill colours: Diverging off, minimum `#EDE6F8`, maximum `#2B1157` (one purple hue = light low → dark high).
4. Title → **fx** → field value → `Map Title` (title changes with the Map Metric dropdown).

**Cards:** use **Card (new)** or 5 cards: `Selection Label`, `Total Transactions`, `Payment Value (Rs Cr)`, `Avg Transaction Value`, `Transactions YoY %`. Callout value → Display units: **Billions** for Total Transactions; none for the others.

**Categories:** Clustered bar → Y-axis `fact_txn_category[category]`, X-axis `Total Transactions`; Tooltips `Category Share % (Count)`, `Category Share % (Value)`, `Avg Transaction Value`. Single purple colour.

**Top N chart:** Clustered bar → Y-axis `Top Level` (field parameter), X-axis `Top Metric Value`. Filters pane → this visual → add `Top N Flag` **is 1**. Sort by `Top Metric Value` descending. Title → fx → `Top Title`.

## Step 7 — Page 2 "Users"

Duplicate page 1 and change:
- Map Metric default → "Registered Users" (or keep the Map dropdown).
- Cards: `Registered Users`, `Users Added`, `Registered Users YoY %`, `Transactions per User`.
- Replace category bar with **Device brands**: bar → `fact_user_brand[brand]` × `Brand Share %`. Add text "Brand data available up to 2022 Q1".
- Add **Device Brand** slicer + line chart `dim_period[year_quarter_label]` × `Brand Users` (brand trend).
- Top N chart: set Rank By default → Registered Users.

## Step 8 — Page 3 "Growth & Trends"  (YoY / CAGR / KPIs)

- Slicers: Trend Metric, Growth Type, Year, State.
- **Line chart**: X `dim_period[year_quarter_label]`, Y `Trend Metric` (field parameter) → one chart, metric switches with dropdown.
- **Column chart**: X `year_quarter_label`, Y `Transactions Growth %` (switches YoY/QoQ). Second column chart for `Payment Value Growth %`. (Separate charts — never two different measures on two y-axes.)
- **KPI cards**: `Transactions CAGR %`, `Payment Value CAGR %`, `Registered Users CAGR %` (select 2018–2022 to get India CAGR).
- **Bar chart**: `dim_state[state]` × `kpi_state_cagr[txn_amount_cagr_pct]` (Sum) sorted desc → state CAGR ranking.
- **100% stacked column**: X `dim_period[year]`, Y `Total Transactions`, Legend `fact_txn_category[category]` → category mix shift. Give each category a fixed colour.
- **Matrix**: rows `dim_state[state]`, values `Total Transactions`, `Transactions YoY %`, `Payment Value YoY %`, `Registered Users YoY %` with conditional formatting (data bars / icons).

## Step 9 — Pages 4–6

**Page 4 "Top Performers"** (brief: "plots to determine top user and top transactions") — from the `top_*` files:
- Bar: `fact_top_transaction[district]` × `Top File Transactions` (add `dim_state[state]` to tooltips — a few district names exist in two states), Filters → district → **Top N = 10 by Top File Transactions**.
- Bar: `fact_top_user[district]` × `Top File Users`, Top 10 the same way.
- Bar: `dim_state[state]` × `Total Transactions` Top 10, and `dim_state[state]` × `Registered Users` Top 10.
- Table: Top 10 districts with state, transactions, payment value, avg value.

**Page 5 "State Detail" (drill-through = drill down into a state)**
- Visualizations pane → **Drill through** → add `dim_state[state]`. Keep "Keep all filters" on.
- Content: `Selection Label` card, KPI cards, district bar (`dim_district[district]` × `District Transactions`), category donut, quarterly trend line, brand bar.
- Use: right-click any state on the map / bar → **Drill through → State Detail**. A back button is added automatically.
- Also enable in-visual drill-down: a bar chart with axis `dim_state[region]` → `dim_state[state]` → `dim_district[district]` and turn on the ↓ drill mode.

**Page 6 "Insights":** text boxes with the 10 insights from the notebook (section 7) + one chart for each top insight.

## Step 10 — Check your numbers (data accuracy)

Set the slicers and compare your cards with these values (from the notebook):

| Selection | Total Transactions | Payment Value (Rs Cr) | Avg Txn Value | Registered Users |
|---|---|---|---|---|
| All India, all years | 71,723,727,320 | 12,140,592.81 | ₹1,692.69 | 433,946,553 |
| All India, 2022 | 39,301,293,734 | 6,426,633.29 | ₹1,635.22 | 433,946,553 |
| All India, 2022 Q4 | 12,031,197,446 | 1,891,488.85 | ₹1,572.15 | 433,946,553 |
| Tamil Nadu, 2022 | 1,478,892,898 | 241,049.28 | ₹1,629.93 | 25,136,112 |
| Karnataka, 2021 Q2 | 530,649,046 | 83,788.72 | ₹1,578.99 | 25,751,023 |

Growth checks: All India 2022 → `Transactions YoY %` = **103.8%**. Year 2018–2022 → `Transactions CAGR %` = **145.6%**, `Payment Value CAGR %` = **150.8%**, `Registered Users CAGR %` = **43.5%**. 2020 Q2 with Growth Type = QoQ → `Transactions Growth %` = **−10.7%**.

## Step 11 — Polish, security and submission

- **User-friendly:** add a "Reset filters" button (Insert → Buttons → Reset / bookmark of the default state), tooltips on every visual, consistent number formats (Crore for value).
- **Efficient:** star schema, measures instead of calculated columns, no bi-directional relationships, ~70k rows total — the report stays fast.
- **Secure:** data is public aggregated PhonePe Pulse data (no personal information). Keep the `.pbix` local or share via Power BI Service with a work/school account; do not use "Publish to web" for anything private.
- **Submission:** `PhonePe_Pulse_Dashboard.pbix` + **File → Export → Export to PDF** (one page per dashboard page) + `notebooks/phonepe_analysis.html` + this guide.
- **"Live" dashboard:** Power BI Service needs a work/school email (Gmail is not accepted). If your institute gives you one: Home → **Publish** → share the link. Otherwise, submit the .pbix + PDF.
