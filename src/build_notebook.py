"""Builds notebooks/phonepe_analysis.ipynb (run: python src/build_notebook.py, then execute with nbconvert)."""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
nb = nbf.v4.new_notebook()
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md("""
# PhonePe Pulse — Data Visualization & Exploration

**Domain:** Fintech (UPI / digital payments) · **Data:** PhonePe Pulse, 2018 Q1 – 2022 Q4, 36 states/UTs, 732 districts
**Dashboard tool:** Power BI (see `powerbi/`). This notebook validates the data, computes the KPIs, growth rates
and Top-N lists that the dashboard shows, and records the insights.

| Stage | What |
|---|---|
| 1 | Load, validate and merge the six files |
| 2 | National KPIs and growth (YoY, QoQ, CAGR) |
| 3 | Transaction categories |
| 4 | Geography: states, regions, districts (Top N) |
| 5 | Users and engagement, device brands |
| 6 | Reference numbers to check the Power BI dashboard |
| 7 | Insights and recommendations |
""")

code("""
import json
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

pd.set_option('display.float_format', '{:,.2f}'.format)
pd.set_option('display.width', 160)
DATA = Path('../data/clean')

PURPLE, PURPLE_LIGHT, INK, MUTED, GRID = '#6739B7', '#B9A3E3', '#1E1438', '#6B6480', '#E4DCF3'
CAT_COLORS = {  # fixed colour per category (never re-assigned by rank)
    'Peer-to-peer payments': '#6739B7', 'Merchant payments': '#F2A900',
    'Recharge & bill payments': '#1BAF7A', 'Financial Services': '#E87BA4', 'Others': '#9C9A92'}
plt.rcParams.update({'figure.dpi': 110, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#C3C2B7', 'axes.grid': True, 'grid.color': GRID,
                     'grid.linewidth': 0.6, 'axes.axisbelow': True, 'axes.titleweight': 'bold',
                     'axes.titlesize': 12, 'axes.titlecolor': INK, 'axes.labelcolor': MUTED,
                     'xtick.color': MUTED, 'ytick.color': MUTED, 'font.size': 9.5})

CR, LAKH_CR = 1e7, 1e12
def cr(x):  return f'{x/CR:,.0f} Cr'
def lcr(x): return f'Rs {x/LAKH_CR:,.2f} lakh Cr'
""")

md("## 1. Load, validate and merge\nThe raw files are processed by `src/prepare_data.py`. Its checks are stored in `data_quality_report.json`.")
code("""
dq = json.loads((DATA / 'data_quality_report.json').read_text())
print('Raw shapes :', dq['raw_shapes'])
print('Nulls      :', dq['nulls'])
print('Duplicates :', dq['duplicates'])
print('Aggregated vs map transaction totals, max relative diff:', dq['agg_vs_map_transaction_max_rel_diff'])
print('Aggregated user (brand) vs map user totals, max relative diff:', dq['agg_user_vs_map_user_max_rel_diff'])
print('Brand data last period:', dq['brand_data_last_period'])
print('Top-file rows that match a map row:', f"{dq['top_transaction_rows_matched_in_map']:.1%}")
print('States:', dq['states'], '| Districts:', dq['districts'], '| Quarters:', len(dq['periods']))
""")
md("""
**Data-quality notes**

- No missing values and no duplicate rows in any file.
- The aggregated and map files agree exactly (difference ~1e-14 is floating-point noise), so the data is internally consistent.
- State slugs (e.g. `andaman-&-nicobar-islands`) were converted to official names that match the India map file. District names had
  the word "district" removed and were title-cased so `map_*` and `top_*` files use the same names (99.7% of top rows match).
- **Brand data ends at 2022 Q1** — PhonePe stopped publishing it. Brand visuals are capped at that quarter.
- Registered users is a **running total**, so it is never summed across quarters; the last quarter of a selection is used.
""")
code("""
m   = pd.read_csv(DATA / 'phonepe_merged_state_quarter.csv')
cat = pd.read_csv(DATA / 'fact_txn_category.csv')
dtx = pd.read_csv(DATA / 'fact_txn_district.csv')
dus = pd.read_csv(DATA / 'fact_user_district.csv')
brd = pd.read_csv(DATA / 'fact_user_brand.csv')
ttx = pd.read_csv(DATA / 'fact_top_transaction.csv')
tus = pd.read_csv(DATA / 'fact_top_user.csv')
yearly = pd.read_csv(DATA / 'kpi_yearly_india.csv')
cagr = pd.read_csv(DATA / 'kpi_state_cagr.csv')
print('Merged state-quarter table:', m.shape)
m.head()
""")

md("## 2. National KPIs and growth")
code("""
k = yearly.copy()
k['Transactions (Cr)'] = k.txn_count / CR
k['Payment value (lakh Cr)'] = k.txn_amount / LAKH_CR
k['Avg txn value (Rs)'] = k.avg_txn_value
k['Users at year end (Cr)'] = k.registered_users_end / CR
k = k.rename(columns={'txn_count_yoy_pct': 'Txn YoY %', 'txn_amount_yoy_pct': 'Value YoY %',
                      'registered_users_end_yoy_pct': 'Users YoY %'})
k[['year', 'Transactions (Cr)', 'Payment value (lakh Cr)', 'Avg txn value (Rs)', 'Users at year end (Cr)',
   'Txn YoY %', 'Value YoY %', 'Users YoY %']].set_index('year')
""")
code("""
y0, y1 = yearly.year.min(), yearly.year.max(); n = y1 - y0
g = lambda col: ((yearly.set_index('year')[col][y1] / yearly.set_index('year')[col][y0]) ** (1/n) - 1) * 100
india_cagr = {'Transactions': g('txn_count'), 'Payment value': g('txn_amount'), 'Registered users': g('registered_users_end')}
print(f'India CAGR {y0}-{y1}:')
for kk, v in india_cagr.items(): print(f'  {kk:18s} {v:6.1f}% per year')
""")
code("""
q = m.groupby(['period', 'year', 'quarter'], as_index=False)[['txn_count', 'txn_amount']].sum().sort_values(['year','quarter'])
q['qoq_pct'] = q.txn_count.pct_change() * 100
fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
for ax, col, title, scale, unit in [(axes[0], 'txn_count', 'Transactions per quarter', CR, 'Crore'),
                                    (axes[1], 'txn_amount', 'Payment value per quarter', LAKH_CR, 'Rs lakh Crore')]:
    ax.plot(q.period, q[col] / scale, color=PURPLE, lw=2, marker='o', ms=4)
    ax.set_title(title); ax.set_ylabel(unit)
    ax.tick_params(axis='x', rotation=90)
    covid = q.index[q.period == '2020-Q2'][0]
    ax.annotate('COVID lockdown\\n2020-Q2', xy=('2020-Q2', q.loc[covid, col] / scale),
                xytext=(-10, 35), textcoords='offset points', ha='right', color=MUTED, fontsize=8,
                arrowprops=dict(arrowstyle='-', color=MUTED, lw=0.8))
plt.tight_layout(); plt.show()
q.loc[q.period.between('2019-Q4', '2020-Q4'), ['period', 'qoq_pct']].set_index('period').T
""")
md("""
**Reading:** volumes grew every quarter except **2020-Q2** (nationwide lockdown, transactions −10.7% QoQ), then jumped +40% in 2020-Q3.
The curve bends upward after 2020: COVID pushed people from cash to UPI and the habit stayed.
""")

md("## 3. Transaction categories")
code("""
cy = cat.groupby(['year', 'category'])[['txn_count', 'txn_amount']].sum()
share_cnt = cy.txn_count.unstack() .div(cy.txn_count.unstack().sum(axis=1), axis=0) * 100
share_amt = cy.txn_amount.unstack().div(cy.txn_amount.unstack().sum(axis=1), axis=0) * 100
order = list(CAT_COLORS)
fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
for ax, s, title in [(axes[0], share_cnt, 'Share of transaction COUNT (%)'), (axes[1], share_amt, 'Share of payment VALUE (%)')]:
    bottom = np.zeros(len(s))
    for c in order:
        ax.bar(s.index.astype(str), s[c], bottom=bottom, color=CAT_COLORS[c], label=c, width=0.6,
               edgecolor='white', linewidth=1.5)
        bottom += s[c].values
    ax.set_title(title); ax.yaxis.set_major_formatter(mt.PercentFormatter())
axes[1].legend(loc='center left', bbox_to_anchor=(1, 0.5), frameon=False)
plt.tight_layout(); plt.show()
pd.concat({'count share %': share_cnt.T, 'value share %': share_amt.T}, axis=1).round(1)
""")
code("""
atv = (cy.txn_amount / cy.txn_count).unstack(0).round(0)
print('Average transaction value by category (Rs):'); atv
""")
md("""
**Reading:** **Merchant payments** grew from 10% of transactions (2018) to **53% (2022)** and overtook peer-to-peer in 2021 (43.7% vs 42.1%) —
PhonePe moved from "send money to friends" to "pay at the shop (QR)". By value, **P2P still dominates (78%)** because a P2P payment
averages ~Rs 3,300 versus ~Rs 580 for a merchant payment. Recharge & bill payments fell from 37% to 9% of the count.
""")

md("## 4. Geography — states, regions and districts")
code("""
m22 = m[m.year == 2022]
st = (m22.groupby('state').agg(txn=('txn_count', 'sum'), value=('txn_amount', 'sum'))
      .assign(users=m[m.period == '2022-Q4'].set_index('state').registered_users)
      .sort_values('value', ascending=False))
st['value_share_%'] = st.value / st.value.sum() * 100
st['avg_txn_value'] = st.value / st.txn
top10 = st.head(10)
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(top10.index[::-1], top10.value[::-1] / LAKH_CR, color=PURPLE, height=0.65)
for i, v in enumerate(top10.value[::-1] / LAKH_CR):
    ax.text(v, i, f' {v:,.1f}', va='center', color=INK, fontsize=8.5)
ax.set_title('Top 10 states by payment value, 2022 (Rs lakh Crore)'); ax.grid(axis='y', visible=False)
plt.tight_layout(); plt.show()
print(f"Top 5 states hold {st['value_share_%'].head(5).sum():.1f}% of 2022 payment value")
st.head(10).assign(txn=lambda x: x.txn/CR, value=lambda x: x.value/LAKH_CR, users=lambda x: x.users/CR) \\
  .rename(columns={'txn': 'txn (Cr)', 'value': 'value (lakh Cr)', 'users': 'users Q4 (Cr)'})
""")
code("""
reg = m22.groupby('region').agg(value=('txn_amount', 'sum'))
reg = reg.assign(share=reg.value / reg.value.sum() * 100).sort_values('share', ascending=False)
reg['share'].round(1).to_frame('2022 value share %').T
""")
code("""
d22 = (dtx[dtx.year == 2022].groupby(['state', 'district'])[['txn_count', 'txn_amount']].sum()
       .sort_values('txn_count', ascending=False))
d22['label'] = [f'{d} ({s})' for s, d in d22.index]
t = d22.head(10)
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(t.label[::-1], t.txn_count[::-1] / CR, color=PURPLE, height=0.65)
for i, v in enumerate(t.txn_count[::-1] / CR):
    ax.text(v, i, f' {v:,.0f}', va='center', color=INK, fontsize=8.5)
ax.set_title('Top 10 districts by transactions, 2022 (Crore)'); ax.grid(axis='y', visible=False)
plt.tight_layout(); plt.show()
print(f"Top 10 of {dq['districts']} districts = {t.txn_count.sum()/d22.txn_count.sum():.1%} of all 2022 transactions")
""")
md("### Top lists from the `top_*` files (as PhonePe publishes them)")
code("""
tt22 = ttx[ttx.year == 2022].groupby(['state', 'district']).txn_count.sum().nlargest(10) / CR
tu22 = tus[tus.period == '2022-Q4'].set_index(['state', 'district']).registered_users.nlargest(10) / 1e5
pd.concat([tt22.rename('2022 transactions (Cr)').reset_index(),
           tu22.rename('users 2022-Q4 (lakh)').reset_index()], axis=1, keys=['Top transactions', 'Top users'])
""")
code("""
cg = cagr.sort_values('txn_amount_cagr_pct', ascending=False)
big = cg[cg.txn_amount_2022 >= cg.txn_amount_2022.quantile(0.5)]   # larger half of states, avoids tiny-base UTs
fig, ax = plt.subplots(figsize=(8, 4.5))
b = big.head(12)
ax.barh(b.state[::-1], b.txn_amount_cagr_pct[::-1], color=PURPLE, height=0.65)
for i, v in enumerate(b.txn_amount_cagr_pct[::-1]):
    ax.text(v, i, f' {v:.0f}%', va='center', color=INK, fontsize=8.5)
ax.set_title('Payment value CAGR 2018-2022 — fastest-growing large states'); ax.xaxis.set_major_formatter(mt.PercentFormatter())
ax.grid(axis='y', visible=False); plt.tight_layout(); plt.show()
cg[['state', 'txn_count_cagr_pct', 'txn_amount_cagr_pct', 'users_cagr_pct']].head(8).round(1)
""")
md("""
**Reading:** the **South leads (39% of 2022 value)**; Telangana is #1 by value (14.5%) ahead of the much more populous Maharashtra and UP,
and its value CAGR (~198%/yr) is the highest of all states. Top 5 states = 54% of value. **Bengaluru Urban and Hyderabad** each did ~300 Cr
transactions in 2022; the top 10 districts alone are a third of national volume. The **North-East is ~1%** of value — the biggest
white space. (Small UTs like Andaman & Nicobar show very high CAGR only because they started from a tiny base.)
""")

md("## 5. Users, engagement and device brands")
code("""
uq = m.groupby('period', as_index=False).agg(users=('registered_users', 'sum'), txn=('txn_count', 'sum'))
uq['txn_per_user'] = uq.txn / uq.users
fig, axes = plt.subplots(1, 2, figsize=(12, 3.6))
axes[0].plot(uq.period, uq.users / CR, color=PURPLE, lw=2, marker='o', ms=4); axes[0].set_title('Registered users (Crore)')
axes[1].plot(uq.period, uq.txn_per_user, color=PURPLE, lw=2, marker='o', ms=4); axes[1].set_title('Transactions per user per quarter')
for ax in axes: ax.tick_params(axis='x', rotation=90)
plt.tight_layout(); plt.show()
uq.iloc[[0, 3, 7, 11, 15, 19]].set_index('period').round(1)
""")
code("""
b = brd[brd.period == '2022-Q1'].groupby('brand').brand_users.sum().sort_values(ascending=False)
bs = (b / b.sum() * 100)
named = bs.drop('Others')
top = named.head(6); top['All other brands'] = named.iloc[6:].sum() + bs['Others']
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.barh(top.index[::-1], top[::-1], color=[PURPLE_LIGHT] + [PURPLE]*6, height=0.65)
for i, v in enumerate(top[::-1]): ax.text(v, i, f' {v:.1f}%', va='center', color=INK, fontsize=8.5)
ax.set_title('Share of registered users by device brand, 2022-Q1'); ax.xaxis.set_major_formatter(mt.PercentFormatter())
ax.grid(axis='y', visible=False); plt.tight_layout(); plt.show()
""")
md("""
**Reading:** users grew from 4.7 Cr (2018-Q1) to **43.4 Cr (2022-Q4)**, but **engagement grew faster**: transactions per user per quarter
went from ~2.9 to ~27.7. Users are now transacting about twice a week. The base is mostly budget Android phones (Xiaomi, Vivo, Samsung,
Oppo, Realme ≈ 84%); Apple is ~3%. So the app must stay light and work well on low-end phones.
""")

md("## 6. Reference numbers — use these to check the Power BI cards")
code("""
def ref(sel):
    s = m[sel]
    last = s.period.max()
    return pd.Series({'Transactions': s.txn_count.sum(), 'Payment value (Rs Cr)': s.txn_amount.sum() / CR,
                      'Avg txn value (Rs)': s.txn_amount.sum() / s.txn_count.sum(),
                      'Registered users (last qtr)': s[s.period == last].registered_users.sum()})
checks = pd.DataFrame({
    'All India, all years': ref(m.year > 0),
    'All India, 2022':      ref(m.year == 2022),
    'All India, 2022 Q4':   ref(m.period == '2022-Q4'),
    'Tamil Nadu, 2022':     ref((m.year == 2022) & (m.state == 'Tamil Nadu')),
    'Karnataka, 2021 Q2':   ref((m.period == '2021-Q2') & (m.state == 'Karnataka')),
})
yoy22 = (m[m.year == 2022].txn_count.sum() / m[m.year == 2021].txn_count.sum() - 1) * 100
print(f'Transactions YoY % for 2022 (all quarters selected): {yoy22:.1f}%')
checks.map(lambda v: f'{v:,.2f}')
""")

md("""
## 7. Insights and recommendations

| # | Insight | Evidence | Recommendation |
|---|---|---|---|
| 1 | Hyper-growth, not saturation | Value 1.6 → 64.3 lakh Cr (CAGR ~151%), transactions CAGR ~146% | Plan capacity (UPI success rate, servers) for ~2× volume per year |
| 2 | Merchant payments are the new core | 10% → 53% of count; overtook P2P in 2021 | Push merchant QR / soundbox in tier-2/3 towns; merchant lending & offers |
| 3 | Value is still P2P-driven | P2P = 78% of value, ATV ~Rs 3,300 | Cross-sell financial services to high-value P2P users |
| 4 | Financial services barely used | 0.04% of count in 2022 | Insurance / mutual fund / gold journeys are the clearest upsell gap |
| 5 | Engagement > acquisition | Txn per user 2.9 → 27.7 per quarter | Retention metrics (MAU, frequency) should be primary KPIs |
| 6 | Concentrated geography | Top 5 states = 54% value; South = 39% | Defend the South; grow UP, Bihar, MP where users are many but value per user lower |
| 7 | North-East is white space | ~1% of value | Regional-language campaigns, agent/merchant onboarding drives |
| 8 | Urban hubs drive volume | Bengaluru Urban, Hyderabad, Pune lead; top 10 districts = 34% | Use them as test markets for new features |
| 9 | COVID was an accelerator | −10.7% in 2020-Q2, then +40% and steeper slope | Shocks that reduce cash use are adoption moments — be ready with offers |
| 10 | Budget Android user base | Top 5 Android brands ≈ 84% | Keep app light; test on low-end devices; OEM partnerships (pre-install) |

*Limitations:* the dataset ends at 2022 Q4, brand data at 2022 Q1. Amounts are nominal (not inflation adjusted). "Registered users" counts
sign-ups, not active users.
""")

nb["cells"] = C
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
out = ROOT / "notebooks" / "phonepe_analysis.ipynb"
out.parent.mkdir(exist_ok=True)
nbf.write(nb, out)
print("written", out)
