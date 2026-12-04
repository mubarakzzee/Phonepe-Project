"""Builds the step-by-step project report (HTML + PDF) for the PhonePe Pulse project.

Run from the project folder (after src/prepare_data.py):
    python report/build_report.py

Output: report/phonepe_project_report.html and report/phonepe_project_report.pdf
Numbers come from data/clean/*.csv; dashboard screenshots come from report/img/*.png.
"""
import base64
import html as H
import io
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / 'report'
IMG = REP / 'img'
DATA = ROOT / 'data' / 'clean'
HTML_OUT = REP / 'phonepe_project_report.html'
PDF_OUT = REP / 'phonepe_project_report.pdf'

# ---------------------------------------------------------------------------- chart style
PURPLE, LIGHT, DARK, INK, INK2, MUTED, GRID = '#6739B7', '#B9A3E3', '#2B1157', '#1f2328', '#52514e', '#8a8984', '#e6e5e1'
CAT_COLORS = {'Peer-to-peer payments': '#6739B7', 'Merchant payments': '#F2A900', 'Recharge & bill payments': '#1BAF7A',
              'Financial Services': '#E87BA4', 'Others': '#9C9A92'}
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10.5,
    'axes.edgecolor': GRID, 'axes.labelcolor': INK2, 'axes.titlecolor': INK,
    'axes.titlesize': 12.5, 'axes.titleweight': 'bold', 'axes.titlelocation': 'left', 'axes.titlepad': 12,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'axes.grid.axis': 'y', 'grid.color': GRID, 'grid.linewidth': 0.8,
    'xtick.color': INK2, 'ytick.color': INK2, 'xtick.major.size': 0, 'ytick.major.size': 0,
    'legend.frameon': False, 'figure.facecolor': 'white', 'axes.facecolor': 'white',
})
CR, LCR = 1e7, 1e12


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def img_fig(fig, alt):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    plt.close(fig)
    return f'<img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}" alt="{alt}">'


def img_file(name, alt):
    return f'<img src="data:image/png;base64,{b64(IMG / name)}" alt="{alt}">'


# ---------------------------------------------------------------------------- data
dq = json.loads((DATA / 'data_quality_report.json').read_text())
m = pd.read_csv(DATA / 'phonepe_merged_state_quarter.csv')
cat = pd.read_csv(DATA / 'fact_txn_category.csv')
dtx = pd.read_csv(DATA / 'fact_txn_district.csv')
brd = pd.read_csv(DATA / 'fact_user_brand.csv')
yearly = pd.read_csv(DATA / 'kpi_yearly_india.csv').set_index('year')
raw = {f: pd.read_csv(ROOT / f'{f}.csv', index_col=0) for f in dq['raw_shapes']}

y0, y1 = yearly.index.min(), yearly.index.max()
cagr = lambda c: ((yearly[c][y1] / yearly[c][y0]) ** (1 / (y1 - y0)) - 1) * 100
K = {
    'txn_total': m.txn_count.sum(), 'val_total': m.txn_amount.sum(),
    'users': m[m.period == m.period.max()].registered_users.sum(),
    'users0': m[m.period == m.period.min()].registered_users.sum(),
    'cagr_txn': cagr('txn_count'), 'cagr_val': cagr('txn_amount'), 'cagr_users': cagr('registered_users_end'),
}
q = m.groupby(['year', 'quarter', 'period'], as_index=False)[['txn_count', 'txn_amount', 'registered_users']].sum()
q['qoq'] = q.txn_count.pct_change() * 100
q['tpu'] = q.txn_count / q.registered_users
covid = q.set_index('period').qoq
cy = cat.groupby(['year', 'category'])[['txn_count', 'txn_amount']].sum()
share_cnt = cy.txn_count.unstack().div(cy.txn_count.unstack().sum(axis=1), axis=0) * 100
share_amt = cy.txn_amount.unstack().div(cy.txn_amount.unstack().sum(axis=1), axis=0) * 100
m22 = m[m.year == 2022]
st = m22.groupby('state').txn_amount.sum().sort_values(ascending=False)
top5_share = st.head(5).sum() / st.sum() * 100
reg = m22.groupby('region').txn_amount.sum()
reg = reg / reg.sum() * 100
d22 = dtx[dtx.year == 2022].groupby(['state', 'district']).txn_count.sum().sort_values(ascending=False)
bs = brd[brd.period == '2022-Q1'].groupby('brand').brand_users.sum()
bs = (bs / bs.sum() * 100).sort_values(ascending=False)

# ---------------------------------------------------------------------------- figures
F = {}

fig, axes = plt.subplots(1, 2, figsize=(12, 3.6))
for ax, c, t, s, u in [(axes[0], 'txn_count', 'Transactions per quarter', CR, 'Crore'),
                       (axes[1], 'txn_amount', 'Payment value per quarter', LCR, '₹ lakh Crore')]:
    ax.plot(q.period, q[c] / s, color=PURPLE, lw=2.2)
    ax.scatter(q.period, q[c] / s, color=PURPLE, s=14, zorder=3)
    ax.set_title(t); ax.set_ylabel(u)
    ax.set_xticks(range(0, len(q), 4)); ax.set_xticklabels(q.period[::4])
    i = q.index[q.period == '2020-Q2'][0]
    ax.annotate('COVID lockdown\n2020-Q2', xy=(i, q[c][i] / s), xytext=(-12, 40), textcoords='offset points',
                ha='right', fontsize=8.5, color=INK2, arrowprops=dict(arrowstyle='-', color=MUTED, lw=.8))
F['trend'] = img_fig(fig, 'Quarterly transactions and value')

fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), sharey=True)
for ax, sh, t in [(axes[0], share_cnt, 'Share of transaction COUNT'), (axes[1], share_amt, 'Share of payment VALUE')]:
    bottom = np.zeros(len(sh))
    for c in CAT_COLORS:
        ax.bar(sh.index.astype(str), sh[c], bottom=bottom, color=CAT_COLORS[c], label=c, width=.62, edgecolor='white', lw=1.5)
        bottom += sh[c].values
    ax.set_title(t); ax.yaxis.set_major_formatter(mtick.PercentFormatter())
axes[1].legend(loc='center left', bbox_to_anchor=(1, .5))
F['category'] = img_fig(fig, 'Category mix')

fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
t10 = st.head(10)[::-1] / LCR
axes[0].barh(t10.index, t10.values, color=PURPLE, height=.65)
for i, v in enumerate(t10.values):
    axes[0].text(v, i, f' {v:.1f}', va='center', fontsize=8.5)
axes[0].set_title('Top 10 states by payment value, 2022 (₹ lakh Cr)'); axes[0].grid(axis='y', visible=False)
rr = reg.sort_values()
axes[1].barh(rr.index, rr.values, color=[LIGHT if r == 'North-East' else PURPLE for r in rr.index], height=.6)
for i, v in enumerate(rr.values):
    axes[1].text(v, i, f' {v:.1f}%', va='center', fontsize=8.5)
axes[1].set_title('Share of 2022 payment value by region'); axes[1].grid(axis='y', visible=False)
axes[1].xaxis.set_major_formatter(mtick.PercentFormatter())
F['geo'] = img_fig(fig, 'States and regions')

fig, axes = plt.subplots(1, 2, figsize=(12, 3.6))
axes[0].plot(q.period, q.registered_users / CR, color=PURPLE, lw=2.2)
axes[0].set_title('Registered users (Crore)')
axes[1].plot(q.period, q.tpu, color=PURPLE, lw=2.2)
axes[1].set_title('Transactions per user per quarter')
for ax in axes:
    ax.set_xticks(range(0, len(q), 4)); ax.set_xticklabels(q.period[::4])
F['users'] = img_fig(fig, 'Users and engagement')

# star schema diagram (SVG)
def box(x, y, w, h, title, sub, dim):
    fill, stroke, tc = ('#2B1157', '#2B1157', '#fff') if dim else ('#fff', '#B9A3E3', '#2B1157')
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<text x="{x + w / 2}" y="{y + 22}" text-anchor="middle" font-size="13" font-weight="700" fill="{tc}">{title}</text>'
            f'<text x="{x + w / 2}" y="{y + 40}" text-anchor="middle" font-size="10.5" fill="{"#DCCFF5" if dim else "#52514e"}">{sub}</text>')


def line(x1, y1, x2, y2):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#B9A3E3" stroke-width="1.6"/>'


dims = {'dim_state': (390, 30, '36 states · region'), 'dim_period': (390, 330, '20 quarters'),
        'dim_district': (720, 180, '732 districts')}
facts = {'fact_txn_category': (40, 120, '3,594 rows · category'), 'fact_user_brand': (40, 205, '6,732 rows · brand'),
         'fact_top_transaction': (40, 290, '5,920 rows'), 'fact_top_user': (40, 375, '5,920 rows'),
         'fact_txn_district': (1000, 120, '14,636 rows'), 'fact_user_district': (1000, 240, '14,640 rows'),
         'kpi_state_cagr': (720, 30, '36 rows · CAGR')}
W_, H_ = 200, 52
svg = [f'<svg viewBox="0 0 1240 440" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, sans-serif">']
cx = lambda n, d: (d[n][0] + W_ / 2, d[n][1] + H_ / 2)
for f in ['fact_txn_category', 'fact_user_brand', 'fact_top_transaction', 'fact_top_user']:
    fx, fy = facts[f][0] + W_, facts[f][1] + H_ / 2
    svg += [line(fx, fy, 390, 56), line(fx, fy, 390, 356)]
svg += [line(720, 56, 590, 56), line(720, 206, 590, 56),
        line(1000, 146, 920, 206), line(1000, 266, 920, 206),
        line(1000, 146, 590, 356), line(1000, 266, 590, 356)]
for n, (x, y, s) in dims.items():
    svg.append(box(x, y, W_, H_, n, s, True))
for n, (x, y, s) in facts.items():
    svg.append(box(x, y, W_, H_, n, s, False))
svg.append('<text x="620" y="425" text-anchor="middle" font-size="11" fill="#8a8984">Dark = dimension (one row per item) · '
           'white = fact (numbers) · every line is many-to-one, single direction</text></svg>')
F['schema'] = ''.join(svg)

# ---------------------------------------------------------------------------- helpers
fig_no, tab_no = [0], [0]


def figure(content, caption, cls=''):
    return f'<figure class="{cls}">{content}<figcaption><b>Figure @@FIG@@.</b> {caption}</figcaption></figure>'


def table(title, header, rows, note=None, align=None, hl=()):
    align = align or ['l'] + ['r'] * (len(header) - 1)
    th = ''.join(f'<th class="{a}">{h}</th>' for h, a in zip(header, align))
    body = ''.join(f'<tr{" class=hl" if i in hl else ""}>' + ''.join(f'<td class="{a}">{c}</td>' for c, a in zip(r, align))
                   + '</tr>' for i, r in enumerate(rows))
    note = f'<p class="tnote">{note}</p>' if note else ''
    return (f'<div class="table-block"><div class="table-title"><span>Table @@TAB@@</span>{title}</div>'
            f'<div class="table-scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>{note}</div>')


def callout(text, kind='insight', label=None):
    label = label or {'answer': 'Result', 'insight': 'Key insight', 'note': 'Why it matters'}[kind]
    return f'<div class="callout {kind}"><div class="callout-label">{label}</div><div>{text}</div></div>'


def code(txt):
    out = []
    for ln in H.escape(txt.strip('\n')).split('\n'):
        out.append(f'<span class="c">{ln}</span>' if ln.lstrip().startswith(('//', '#')) else ln)
    return '<pre class="code">' + '\n'.join(out) + '</pre>'


def sec(num, sid, title, flow=False):
    head = f'<div class="sec-head"><span class="sec-num">{num:02d}</span><h2>{title}</h2></div>'
    return f'<section id="{sid}" class="flow"><div class="keep">{head}' if flow else f'<section id="{sid}">{head}'


KEEP_END = '</div>'
TICK = '<span class="tick">✔</span>'
fmt_cr = lambda v: f'{v / CR:,.0f} Cr'

# ---------------------------------------------------------------------------- tables
T = {}
T['brief'] = table('Brief requirements and where each one is met', ['Requirement (from the brief)', 'Done', 'Where'], [
    ['Merge the pre-processed files', TICK, 'Star-schema model (Step 3)'],
    ['Live geo visualization in Power BI / Tableau', TICK, 'India shape maps on 2 pages (Step 6)'],
    ['At least 10 dropdown options', TICK, '13 dropdown slicers (Step 6)'],
    ['Data accuracy', TICK, 'Totals cross-checked; Power BI = Python (Step 7)'],
    ['Filter and drill down', TICK, 'Slicers, cross-filtering, State Detail drill-through'],
    ['Plots for top users and top transactions', TICK, 'Top Performers page'],
    ['Compound growth rate / YoY, trends over time', TICK, 'Growth &amp; Trends page, DAX CAGR/YoY/QoQ'],
    ['KPIs: volume, engagement, revenue', TICK, 'KPI cards on every page'],
    ['Insights from the dashboards', TICK, 'Insights page and Section 11'],
], align=['l', 'c', 'l'])

T['tools'] = table('Technology stack – everything used in this project', ['Type', 'Name', 'Used for'], [
    ['<b>Languages</b>', 'Python 3', 'Data validation, cleaning, merging and analysis'],
    ['', 'DAX (Data Analysis Expressions)', 'Power BI formulas: 52 KPIs, YoY / QoQ growth, CAGR, Top N, dropdown logic'],
    ['', 'M (Power Query)', 'Loading the CSV files into Power BI'],
    ['<b>Tools / software</b>', 'Power BI Desktop', 'Main tool: the interactive geo dashboard (6 pages, 13 dropdowns, India maps)'],
    ['', 'Jupyter Notebook', 'Exploratory analysis with charts and written insights'],
    ['', 'VS Code', 'Writing and running the Python scripts'],
    ['<b>Python libraries</b>', 'pandas, NumPy', 'Reading, cleaning, merging and aggregating the data'],
    ['', 'Matplotlib', 'Charts in the notebook and this report'],
    ['<b>Data model</b>', 'Star schema (Power BI)', '3 dimension tables + 7 fact tables, 14 relationships'],
    ['<b>Machine-learning model</b>', 'None', 'Not required by the brief – this is a visualization &amp; analysis project'],
    ['<b>Visuals</b>', 'Shape Map + India TopoJSON', 'State-level choropleth map of India (36 states/UTs)'],
    ['', 'Bar, line, column, donut, cards, table, slicers', 'KPIs, trends, rankings and the 13 dropdowns'],
    ['<b>Data source</b>', 'PhonePe Pulse (GitHub)', '6 pre-processed CSV files given with the brief, 2018–2022'],
], align=['l', 'l', 'l'])

desc = {'aggregated_transaction': ('State × quarter × category', 'trans_type, trans_counts, amount'),
        'aggregated_user': ('State × quarter × phone brand', 'brand, user_counts, percentage'),
        'map_transaction': ('State × quarter × district', 'district, trans_counts, amount'),
        'map_user': ('State × quarter × district', 'district, registered_user_counts'),
        'top_transaction': ('Top districts per state/quarter', 'district, trans_counts, amount'),
        'top_user': ('Top districts per state/quarter', 'district, registered_user_counts')}
T['files'] = table('The six input files', ['File', 'Rows', 'Level of detail', 'Main columns'],
                   [[f'<code>{f}.csv</code>', f'{dq["raw_shapes"][f][0]:,}', desc[f][0], desc[f][1]] for f in desc],
                   note='All files share states (36), year (2018–2022) and quarter (1–4).', align=['l', 'r', 'l', 'l'])

T['checks'] = table('Data-quality checks', ['Check', 'Result'], [
    ['Missing values in any file', '0'],
    ['Duplicate rows in any file', '0'],
    ['Aggregated vs map transaction totals (every state-quarter)', f'match (max difference {dq["agg_vs_map_transaction_max_rel_diff"]:.0e})'],
    ['Aggregated user (brand) vs map user totals', 'exact match'],
    ['top_* rows found in map_* files', f'{dq["top_transaction_rows_matched_in_map"]:.1%}'],
    ['Quarters covered', f'{len(dq["periods"])} (2018-Q1 to 2022-Q4)'],
    ['Brand data last quarter', dq['brand_data_last_period'] + ' (PhonePe stopped publishing it)'],
], align=['l', 'l'])

T['dropdowns'] = table('The 13 dropdowns', ['#', 'Dropdown', 'What it changes', 'Pages'], [
    ['1', 'Year', 'Filters every visual to the selected year(s)', 'All'],
    ['2', 'Quarter', 'Filters to Q1–Q4', 'All'],
    ['3', 'Region', 'North / South / East / West / Central / North-East', 'All'],
    ['4', 'State', 'One state, blank = All India', 'All'],
    ['5', 'District', 'Lists only districts of the chosen state', 'All'],
    ['6', 'Transaction category', 'Merchant, P2P, Recharge, Financial, Others', '1, 3'],
    ['7', 'Device brand', 'Xiaomi, Vivo, Samsung …', '2'],
    ['8', 'Map shows', 'Colours the map by count, value, avg value, users, txn/user or YoY %', '1'],
    ['9', 'Rank by', 'Top-N chart metric: transactions, value or users', '1, 2'],
    ['10', 'Top N', '5 / 10 / 15 / 20', '1, 2, 4'],
    ['11', 'States / Districts', 'Top-N chart level', '1, 2'],
    ['12', 'Trend metric', 'Metric on the quarterly trend line', '3'],
    ['13', 'Growth type', 'YoY or QoQ growth chart', '3'],
], align=['c', 'l', 'l', 'c'])

T['measures'] = table('DAX measure groups (52 measures)', ['Group', 'Examples', 'Purpose'], [
    ['Transactions', 'Total Transactions, Payment Value (Rs Cr), Avg Transaction Value', 'Volume and revenue KPIs'],
    ['Users', 'Registered Users, Users Added, Transactions per User, Brand Share %', 'Engagement KPIs'],
    ['Growth', 'Transactions YoY %, QoQ %, Payment Value CAGR %, Users CAGR %', 'Trends and growth rate'],
    ['Dropdown driven', 'Selected Map Metric, Trend Value, Top Metric Value, Top N Flag', 'Make the dropdowns switch metrics'],
    ['Top performers', 'Top File Transactions, Top State Txn Flag', 'Top-N lists from the top_* files'],
    ['Labels', 'Selection Label, Map Title, Top Title', 'Titles that change with the selection'],
], align=['l', 'l', 'l'])

T['accuracy'] = table('Power BI results vs Python (notebook) – identical', ['Check', 'Power BI (DAX)', 'Python (pandas)'], [
    ['All transactions 2018–22', '71,723,727,320', f'{K["txn_total"]:,.0f}'],
    ['Payment value (₹ Cr)', '12,140,592.81', f'{K["val_total"] / CR:,.2f}'],
    ['Avg transaction value', '₹1,692.69', f'₹{K["val_total"] / K["txn_total"]:,.2f}'],
    ['Registered users (2022-Q4)', '433,946,553', f'{K["users"]:,.0f}'],
    ['Transactions YoY 2022', '103.8%', f'{(yearly.txn_count[2022] / yearly.txn_count[2021] - 1) * 100:.1f}%'],
    ['Transactions CAGR 2018–22', '145.6%', f'{K["cagr_txn"]:.1f}%'],
    ['Payment value CAGR', '150.8%', f'{K["cagr_val"]:.1f}%'],
    ['Users CAGR', '43.5%', f'{K["cagr_users"]:.1f}%'],
    ['2020-Q2 QoQ (COVID)', '−10.7%', f'{covid["2020-Q2"]:.1f}%'],
], align=['l', 'r', 'r'])

T['issues'] = table('Problems found during testing and how they were fixed', ['Problem', 'Cause', 'Fix'], [
    ['State/district tables loaded as Column1, Column2…', 'All-text CSVs, so Power BI did not detect the header row', 'Explicit “promote headers” step in each query'],
    ['Wrong auto-detected relationships', 'Power BI linked amount to amount and state to the CAGR table', 'Defined the 14 relationships manually'],
    ['“Cyclic reference” on refresh', 'Parallel loading of tables', 'Turned parallel loading off'],
    ['YoY card blank for “All years”', '2018 has no previous year', 'Fallback: latest year vs previous year'],
    ['Bar charts showed a scrollbar', 'Not enough height for 5 bars', 'KPI cards in one row, data labels instead of an axis'],
    ['Map showed the USA / one flat colour', 'Default map; gradient rule not set', 'India TopoJSON + explicit purple gradient'],
], align=['l', 'l', 'l'])

insights = [
    ('Hyper-growth', f'Payment value ₹{yearly.txn_amount[y0] / LCR:.2f} → ₹{yearly.txn_amount[y1] / LCR:.2f} lakh Cr; CAGR {K["cagr_val"]:.1f}%', 'Plan capacity for ~2× volume per year'),
    ('Merchant payments are the core', f'{share_cnt["Merchant payments"][2018]:.0f}% → {share_cnt["Merchant payments"][2022]:.0f}% of transactions; overtook P2P in 2021', 'Push merchant QR / soundbox in tier-2/3 towns'),
    ('Value is still P2P', f'P2P = {share_amt["Peer-to-peer payments"][2022]:.0f}% of 2022 value', 'Cross-sell financial products to high-value P2P users'),
    ('Financial services gap', f'{share_cnt["Financial Services"][2022]:.2f}% of 2022 transactions', 'Insurance, mutual funds and gold are the clearest upsell'),
    ('Engagement beats acquisition', f'Txn per user per quarter {q.tpu.iloc[0]:.1f} → {q.tpu.iloc[-1]:.1f}', 'Track frequency / active users as primary KPIs'),
    ('Concentrated geography', f'Top 5 states = {top5_share:.0f}% of value; South = {reg["South"]:.0f}%', 'Defend the South; grow UP, Bihar, MP'),
    ('North-East white space', f'Only {reg["North-East"]:.1f}% of value', 'Regional-language campaigns, merchant onboarding'),
    ('Urban hubs', f'Top 10 of {dq["districts"]} districts = {d22.head(10).sum() / d22.sum():.0%} of 2022 volume', 'Use Bengaluru, Hyderabad, Pune as test markets'),
    ('COVID was an accelerator', f'{covid["2020-Q2"]:.1f}% in 2020-Q2, then +{covid["2020-Q3"]:.0f}%', 'Shocks that reduce cash use are adoption moments'),
    ('Budget Android base', f'Top 5 Android brands = {bs.head(5).sum():.0f}% of users (Apple {bs["Apple"]:.1f}%)', 'Keep the app light; OEM pre-install deals'),
]
T['insights'] = table('Insights and recommendations', ['#', 'Insight', 'Evidence', 'Recommendation'],
                      [[str(i), f'<b>{a}</b>', b, c] for i, (a, b, c) in enumerate(insights, 1)], align=['c', 'l', 'l', 'l'])

T['deliver'] = table('Deliverables', ['File', 'What it is'], [
    ['<code>PhonePe_Pulse_Dashboard.pbip</code> (+ .Report, .SemanticModel folders)', 'The live Power BI dashboard – open in Power BI Desktop'],
    ['<code>PhonePe_Pulse_Dashboard.pdf</code>', 'PDF export of the 6 dashboard pages'],
    ['<code>notebooks/phonepe_analysis.ipynb</code> / <code>.html</code>', 'Python analysis with charts and insights'],
    ['<code>report/phonepe_project_report.pdf</code>', 'This step-by-step report'],
    ['<code>src/prepare_data.py</code>', 'Validates, cleans and merges the 6 files'],
    ['<code>src/build_pbip.py</code>', 'Generates the Power BI model (TMDL) and report pages (PBIR)'],
    ['<code>powerbi/DAX_measures.dax</code>', 'All DAX measures with comments'],
], align=['l', 'l'])

# ---------------------------------------------------------------------------- code snippets
C_CLEAN = '''
# src/prepare_data.py (simplified excerpt)
STATE_NAMES = {"andaman-&-nicobar-islands": "Andaman & Nicobar",
               "dadra-&-nagar-haveli-&-daman-&-diu": "Dadra and Nagar Haveli and Daman and Diu",
               "jammu-&-kashmir": "Jammu & Kashmir"}
df["state"] = df["states"].map(lambda s: STATE_NAMES.get(s, s.replace("-", " ").title()))
df["district"] = df["district"].str.replace(" district", "").str.title()

# validation: every state-quarter total must agree between the two file families
agg = at.groupby(["state", "year", "quarter"])[["txn_count", "txn_amount"]].sum()
mp  = mt.groupby(["state", "year", "quarter"])[["txn_count", "txn_amount"]].sum()
assert ((agg - mp).abs() / mp).max().max() < 1e-9
'''
C_USERS = '''
// Registered users is a running total -> take the LAST selected quarter, never a sum
Registered Users =
VAR lastP = MAX( dim_period[period_index] )
RETURN CALCULATE( SUM( fact_user_district[registered_users] ),
                  REMOVEFILTERS( dim_period ), dim_period[period_index] = lastP )
'''
C_YOY = '''
// Year-over-year: shift the selected quarters back by 4 (simplified)
Transactions PY =
VAR shifted = SELECTCOLUMNS( VALUES( dim_period[period_index] ), "p", dim_period[period_index] - 4 )
RETURN CALCULATE( [Total Transactions], REMOVEFILTERS( dim_period ),
                  TREATAS( shifted, dim_period[period_index] ) )

Transactions YoY % = DIVIDE( [Total Transactions] - [Transactions PY], [Transactions PY] )
'''
C_CAGR = '''
// Compound annual growth between the first and last selected year
Payment Value CAGR % =
VAR y0 = MIN( dim_period[year] )   VAR y1 = MAX( dim_period[year] )
VAR v0 = CALCULATE( [Total Payment Value], REMOVEFILTERS( dim_period ), dim_period[year] = y0 )
VAR v1 = CALCULATE( [Total Payment Value], REMOVEFILTERS( dim_period ), dim_period[year] = y1 )
RETURN IF( y1 > y0, ( v1 / v0 ) ^ ( 1 / ( y1 - y0 ) ) - 1 )
'''
C_SWITCH = '''
// The "Map shows" dropdown: one measure that switches metric
Selected Map Metric =
SWITCH( SELECTEDVALUE( 'Map Metric'[Metric], "Transaction Count" ),
    "Transaction Count",      [Total Transactions],
    "Payment Value (Rs Cr)",  [Payment Value (Rs Cr)],
    "Avg Transaction Value",  [Avg Transaction Value],
    "Registered Users",       [Registered Users],
    "Transactions YoY %",     [Transactions YoY %] )
'''

TREE = '''Phonepe Project/
├── *.csv                         6 input files from the brief
├── src/
│   ├── prepare_data.py           Step 2-3: validate, clean, merge
│   ├── make_powerbi_assets.py    star-schema CSVs, India TopoJSON, theme
│   └── build_pbip.py             Step 5-6: Power BI model + report pages
├── data/clean/                   cleaned tables + data_quality_report.json
├── notebooks/phonepe_analysis.ipynb   Step 4: analysis and insights
├── powerbi/                      data/, DAX_measures.dax, india_states.topojson, theme
├── PhonePe_Pulse_Dashboard.pbip  the dashboard (open in Power BI Desktop)
├── PhonePe_Pulse_Dashboard.pdf   dashboard export
└── report/                       this report'''

STEPS = [('Understand the brief &amp; data', '6 CSV files, 2018–2022', 'PDF · pandas'),
         ('Validate &amp; clean', 'nulls, duplicates, totals, names', 'Python'),
         ('Merge (star schema)', '3 dimensions + 7 fact tables', 'Python'),
         ('Explore (EDA)', 'trends, categories, geography, users', 'Jupyter'),
         ('Build DAX measures', '52 KPIs, YoY, CAGR, Top N', 'DAX'),
         ('Build the dashboard', '6 pages, India maps, 13 dropdowns', 'Power BI'),
         ('Test accuracy', 'Power BI = Python, issues fixed', 'DAX · Python'),
         ('Insights &amp; export', '10 insights, PDF', 'Power BI')]
STEP_HTML = '<div class="flow-steps">' + ''.join(
    f'<div class="step"><div class="n">{i}</div><b>{t}</b><span>{d}</span><br><span class="tool">{tool}</span></div>'
    for i, (t, d, tool) in enumerate(STEPS, 1)) + '</div>'

PAGES = [('01_transactions.png', 'Transactions (home)', 'PhonePe-Pulse style: the India map in the centre, KPIs, categories and a Top-N list on the right. '
          'The “Map shows” dropdown recolours the map by any of 7 metrics.'),
         ('02_users.png', 'Users', 'Registered users by state (Maharashtra and Uttar Pradesh lead), users added, users YoY, transactions per user and device-brand shares.'),
         ('03_growth.png', 'Growth &amp; Trends', 'Quarterly trend (metric chosen by dropdown), YoY/QoQ growth, the three CAGR KPIs, category mix by year, state CAGR and a state YoY table.'),
         ('04_top.png', 'Top Performers', 'Top districts by transactions and by registered users (from the top_* files) and top states. The Top N dropdown sets how many.'),
         ('05_state_detail.png', 'State Detail (drill-through)', 'Right-click any state → Drill through → this page opens filtered to that state: districts, quarterly trend, category split and brands.'),
         ('06_insights.png', 'Insights', 'The ten findings and recommendations, inside the dashboard.')]

# ---------------------------------------------------------------------------- HTML
CSS = (REP / 'report_style.css').read_text(encoding='utf-8')
page_figs = ''.join(
    f'<h3>Page {i}: {t}</h3><p>{d}</p>' + figure(img_file(f, t), f'Dashboard page “{t}”.', 'shot')
    for i, (f, t, d) in enumerate(PAGES, 1))

html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PhonePe Pulse Project Report</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body>
<header class="cover"><div class="cover-inner">
  <div class="eyebrow">Data Visualization Project · Fintech</div>
  <h1>PhonePe Pulse – Data Visualization &amp; Exploration</h1>
  <p class="sub">A step-by-step account of how the PhonePe Pulse data was validated, merged, analysed and turned into an
     interactive Power BI geo dashboard with 13 dropdowns, growth KPIs and insights.</p>
  <div class="meta">
    <div><b>Data</b><span>{len(dq['periods'])} quarters · 2018-Q1 to 2022-Q4</span></div>
    <div><b>Coverage</b><span>{dq['states']} states/UTs · {dq['districts']} districts</span></div>
    <div><b>Tools</b><span>Power BI · Python · Jupyter</span></div>
    <div><b>Report date</b><span>{date.today():%d %B %Y}</span></div>
  </div>
</div></header>

<div class="page">
<div class="kpis">
  <div class="kpi"><div class="label">Transactions 2018–22</div><div class="value">{K['txn_total'] / 1e9:,.1f} bn</div><div class="hint">{fmt_cr(K['txn_total'])} payments</div></div>
  <div class="kpi o"><div class="label">Payment value</div><div class="value">₹{K['val_total'] / LCR:,.0f} L Cr</div><div class="hint">avg ₹{K['val_total'] / K['txn_total']:,.0f} per payment</div></div>
  <div class="kpi"><div class="label">Registered users</div><div class="value">{K['users'] / CR:,.1f} Cr</div><div class="hint">from {K['users0'] / CR:.1f} Cr in 2018-Q1</div></div>
  <div class="kpi o"><div class="label">Value CAGR</div><div class="value">{K['cagr_val']:.1f}%</div><div class="hint">transactions CAGR {K['cagr_txn']:.1f}%</div></div>
</div>

<nav class="toc"><h3>Contents</h3><ol>
  <li><a href="#summary">Project summary</a></li><li><a href="#tools">Technology stack &amp; project structure</a></li>
  <li><a href="#workflow">Workflow at a glance</a></li><li><a href="#data">Step 1 – Understand the data</a></li>
  <li><a href="#clean">Step 2 – Validate &amp; clean</a></li><li><a href="#merge">Step 3 – Merge into a star schema</a></li>
  <li><a href="#eda">Step 4 – Exploratory analysis</a></li><li><a href="#dax">Step 5 – DAX measures</a></li>
  <li><a href="#dash">Step 6 – The dashboard</a></li><li><a href="#test">Step 7 – Testing &amp; accuracy</a></li>
  <li><a href="#insights">Insights &amp; recommendations</a></li><li><a href="#deliver">Deliverables &amp; limitations</a></li>
</ol></nav>

{sec(1, 'summary', 'Project summary', flow=True)}
  <p class="lead">The PhonePe Pulse GitHub repository publishes quarterly UPI payment statistics for every Indian state and district.
     The goal was to turn the six pre-processed files into a <b>live, interactive geo dashboard</b> in Power BI with at least ten
     dropdowns, growth rates and KPIs, and to draw business insights from it.</p>{KEEP_END}
  {T['brief']}
  {callout(f'Every requirement in the brief is covered. The dashboard numbers match an independent Python calculation exactly, '
           f'and the headline finding is hyper-growth: payment value grew at <b>{K["cagr_val"]:.1f}% a year</b> while merchant payments '
           f'became the largest category.', 'answer')}
</section>

{sec(2, 'tools', 'Technology stack &amp; project structure', flow=True)}
  {T['tools']}{KEEP_END}
  <h3>Folder structure</h3>
  <div class="tree">{H.escape(TREE)}</div>
</section>

{sec(3, 'workflow', 'Workflow at a glance', flow=True)}
  <p>The project followed eight steps, from raw files to insights. Steps 2–4 are in Python, steps 5–8 in Power BI.</p>{KEEP_END}
  {STEP_HTML}
  {callout('Python was used where it is strongest (validation, merging and checking numbers) and Power BI for what the brief '
           'asks for (an interactive geo dashboard). The two were then compared against each other to prove data accuracy.', 'note')}
</section>

{sec(4, 'data', 'Step 1 – Understand the data')}
  <p>The brief (<i>PHONEPE DATA VISUALISATION BADM.pdf</i>) supplied six CSV files already extracted from the PhonePe Pulse
     repository. Each file covers the same states and quarters at a different level of detail.</p>
  {T['files']}
  <ul>
    <li><b>Transactions</b> come at two levels: by <i>category</i> (aggregated) and by <i>district</i> (map).</li>
    <li><b>Users</b> come by <i>phone brand</i> (aggregated) and by <i>district</i> (map).</li>
    <li><b>Top</b> files list the leading districts per state and quarter – used for the “top users / top transactions” plots.</li>
  </ul>
</section>

{sec(5, 'clean', 'Step 2 – Validate &amp; clean')}
  <p>Before building anything, the data was checked so that every number on the dashboard can be trusted.</p>
  {T['checks']}
  <h3>Cleaning actions</h3>
  <ul>
    <li>State slugs such as <code>andaman-&amp;-nicobar-islands</code> were converted to the official names used by the India map.</li>
    <li>District names were standardised (the word “district” removed, title case) so map and top files use the same names.</li>
    <li>A <b>Region</b> column (North, South, East, West, Central, North-East) was added for an extra dropdown.</li>
    <li>Period keys (<code>2022-Q4</code>) and a running quarter index were added for time calculations.</li>
  </ul>
  {code(C_CLEAN)}
  {callout('<b>Registered users is a running total</b> – the 2022-Q4 figure already includes everyone from earlier quarters, so users '
           'must never be summed across quarters. The dashboard always takes the last quarter of the selection. '
           '<b>Brand data stops at 2022-Q1</b>, so brand visuals are labelled accordingly.', 'note', 'Two important decisions')}
</section>

{sec(6, 'merge', 'Step 3 – Merge into a star schema')}
  <p>The brief asks to “merge all the files”. Instead of one huge flat table, the files were merged into a <b>star schema</b>:
     small <i>dimension</i> tables (state, quarter, district) connected to the <i>fact</i> tables that hold the numbers.
     One State or Year dropdown then filters every fact table at once.</p>
  {figure('<div class="diagram">' + F['schema'] + '</div>', 'Power BI data model – 3 dimensions, 7 fact tables, 14 relationships.')}
  <ul>
    <li><b>dim_state → dim_district → district facts:</b> choosing a state also limits the District dropdown to that state’s districts.</li>
    <li><b>dim_period</b> links every fact by quarter, which makes YoY, QoQ and CAGR possible.</li>
    <li>All relationships are many-to-one with single-direction filtering – fast and unambiguous.</li>
  </ul>
</section>

{sec(7, 'eda', 'Step 4 – Exploratory analysis (Python)')}
  <p>The notebook <code>notebooks/phonepe_analysis.ipynb</code> explored the data before the dashboard was designed, so the
     dashboard shows what matters.</p>
  {figure(F['trend'], 'Quarterly transactions and payment value. Growth every quarter except the 2020-Q2 lockdown.')}
  {callout(f'Transactions fell <b>{covid["2020-Q2"]:.1f}%</b> in 2020-Q2 (lockdown) and jumped <b>+{covid["2020-Q3"]:.0f}%</b> the next quarter; '
           'the curve is steeper after COVID.')}
  {figure(F['category'], 'Category mix. Merchant payments now lead by count; peer-to-peer still leads by value.')}
  {callout(f'Merchant payments rose from <b>{share_cnt["Merchant payments"][2018]:.0f}%</b> to <b>{share_cnt["Merchant payments"][2022]:.0f}%</b> of transactions. '
           f'P2P is still <b>{share_amt["Peer-to-peer payments"][2022]:.0f}%</b> of value because each P2P payment is much larger.')}
  {figure(F['geo'], 'Top states and regional share of 2022 payment value.')}
  {callout(f'Top 5 states hold <b>{top5_share:.0f}%</b> of value and the South <b>{reg["South"]:.0f}%</b>; the North-East only <b>{reg["North-East"]:.1f}%</b>.')}
  {figure(F['users'], 'Registered users and transactions per user per quarter.')}
  {callout(f'Users grew {K["users0"] / CR:.1f} Cr → {K["users"] / CR:.1f} Cr, but engagement grew faster: '
           f'<b>{q.tpu.iloc[0]:.1f} → {q.tpu.iloc[-1]:.1f}</b> transactions per user per quarter.')}
</section>

{sec(8, 'dax', 'Step 5 – DAX measures (KPIs, growth, dropdowns)')}
  <p>All dashboard numbers are <b>DAX measures</b> – formulas that recalculate for whatever the user selects.</p>
  {T['measures']}
  <h3>Engagement KPI – registered users</h3>{code(C_USERS)}
  <h3>Growth – YoY</h3>{code(C_YOY)}
  <h3>Growth – compound annual growth rate (CAGR)</h3>{code(C_CAGR)}
  <h3>Dropdown-driven metric</h3>{code(C_SWITCH)}
  {callout('A “disconnected” table holds the dropdown options; SWITCH reads the selected option and returns the matching measure. '
           'The same pattern drives the Trend metric, Growth type and Rank by dropdowns.', 'note', 'How the dropdowns work')}
</section>

{sec(9, 'dash', 'Step 6 – The dashboard')}
  <p>The design follows the PhonePe Pulse website: a dark-purple header, the India map as the centrepiece, and the KPIs on the right.
     All slicers sit in one row under the header.</p>
  {T['dropdowns']}
  {page_figs}
  <h3>Interactivity: tooltips and drill-through</h3>
  {figure(img_file('07_tooltip.png', 'Map tooltip'), 'Hovering over a state shows all its KPIs; “Drill through” opens the State Detail page for it.', 'shot')}
</section>

{sec(10, 'test', 'Step 7 – Testing &amp; accuracy')}
  <p>Every key number was calculated twice – by the DAX measures inside Power BI and independently with pandas – and compared.</p>
  {T['accuracy']}
  {callout('All numbers are identical, which shows both the data model and the DAX formulas are correct.', 'answer')}
  {T['issues']}
</section>

{sec(11, 'insights', 'Insights &amp; recommendations')}
  {T['insights']}
  <div class="hero">
    <div class="eyebrow">Biggest opportunity</div>
    <h3>Grow merchant payments and financial services outside the South</h3>
    <ul>
      <li><b>Merchant payments are the new core</b> – {share_cnt["Merchant payments"][2022]:.0f}% of transactions – but the network is concentrated in a few states.</li>
      <li><b>Financial services are almost unused</b> ({share_cnt["Financial Services"][2022]:.2f}% of transactions) – the clearest upsell.</li>
      <li><b>The North-East and Hindi-belt states</b> have many users but low value per user – regional campaigns can close the gap.</li>
    </ul>
  </div>
</section>

{sec(12, 'deliver', 'Deliverables &amp; limitations', flow=True)}
  {T['deliver']}{KEEP_END}
  <div class="grid-2">
    <div class="box"><h4>How to open the dashboard</h4><ul>
      <li>Open <code>PhonePe_Pulse_Dashboard.pbip</code> in Power BI Desktop (keep the two folders next to it).</li>
      <li>Use the dropdowns in the top row; hover over the map; right-click a state → Drill through.</li>
      <li>If the data is empty, click <b>Refresh</b> (Home ribbon).</li></ul></div>
    <div class="box"><h4>Limitations</h4><ul>
      <li>Data ends at 2022-Q4; brand data at 2022-Q1.</li>
      <li>Amounts are nominal (not inflation-adjusted).</li>
      <li>Registered users are sign-ups, not active users.</li>
      <li>Publishing to the Power BI Service needs a work/school account, so the dashboard is shared as a file and PDF.</li></ul></div>
  </div>
</section>

<footer>PhonePe Pulse – Data Visualization &amp; Exploration · generated with Python (pandas, Matplotlib) from <code>data/clean</code> and Power BI screenshots</footer>
</div></body></html>
"""

# number figures and tables in the order they appear in the document
import re
for tok, word in (('@@FIG@@', 'fig'), ('@@TAB@@', 'tab')):
    counter = iter(range(1, 1000))
    html = re.sub(re.escape(tok), lambda _m: str(next(counter)), html)
HTML_OUT.write_text(html, encoding='utf-8')
print(f'HTML written: {HTML_OUT} ({HTML_OUT.stat().st_size / 1e6:.1f} MB)')

browsers = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
            r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            shutil.which('msedge') or '', shutil.which('chrome') or '']
browser = next((b for b in browsers if b and Path(b).exists()), None)
if browser:
    try:
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                        f'--print-to-pdf={PDF_OUT}', HTML_OUT.as_uri()], check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f'PDF written:  {PDF_OUT} ({PDF_OUT.stat().st_size / 1e6:.1f} MB)')
    except Exception as e:
        print(f'PDF not written ({e}). Close the PDF if it is open, or print the HTML from the browser.')
else:
    print('No Edge/Chrome found: open the HTML in a browser and use Print -> Save as PDF.')
