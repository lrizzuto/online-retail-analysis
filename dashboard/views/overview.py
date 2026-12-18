"""Page 1: Business overview (based on Online_Retail_Analysis.ipynb)."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import BLUE, GREEN, GREY, LIGHT, NAVY, RED, gbp, kpi, load_transactions, section, setup_page, show_chart, show_table

setup_page()
tx = load_transactions()

MAP_NAMES = {"EIRE": "Ireland", "RSA": "South Africa", "USA": "United States"}
data_start, data_end = tx["InvoiceDate"].min(), tx["InvoiceDate"].max()

# ------------------------------------------------------------------ sidebar filters
with st.sidebar:
    st.markdown("### Filters")
    rng = st.date_input(
        "Date range", value=(data_start.date(), data_end.date()),
        min_value=data_start.date(), max_value=data_end.date(),
    )
    countries = sorted(tx["Country"].unique())
    picked = st.multiselect("Countries", countries, placeholder="All countries")
    st.caption("Amounts are shown in £ (UK retailer). Net revenue = sales minus cancellations/returns.")

if isinstance(rng, (tuple, list)) and len(rng) == 2:
    d0, d1 = rng
else:
    d0 = d1 = rng[0] if isinstance(rng, (tuple, list)) else rng

f = tx[(tx["InvoiceDate"].dt.date >= d0) & (tx["InvoiceDate"].dt.date <= d1)]
if picked:
    f = f[f["Country"].isin(picked)]

st.markdown(
    f'<div class="hero"><div class="eyebrow">Online Retail Analytics</div>'
    f'<div class="title">Business Overview</div>'
    f'<div class="meta">{d0:%d %b %Y} to {d1:%d %b %Y} &nbsp;|&nbsp; '
    f'{"All countries" if not picked else ", ".join(picked[:3]) + ("..." if len(picked) > 3 else "")}'
    f' &nbsp;|&nbsp; {len(f):,} transaction lines</div></div>',
    unsafe_allow_html=True,
)

if f.empty:
    st.warning("No data for the selected filters.")
    st.stop()

sales = f[~f["IsCancellation"]]
canc = f[f["IsCancellation"]]
gross = sales["Revenue"].sum()
returns = -canc["Revenue"].sum()
net = f["Revenue"].sum()
orders = sales["InvoiceNo"].nunique()
customers = f["CustomerID"].nunique()
aov = gross / orders if orders else 0
return_rate = returns / gross if gross else 0

# ------------------------------------------------------------------ KPI cards
c1, c2, c3, c4, c5 = st.columns(5)
c1.markdown(kpi("Net revenue", gbp(net), f"Gross sales {gbp(gross)}", NAVY), unsafe_allow_html=True)
c2.markdown(kpi("Customers", f"{customers:,}", "with at least one order or return", BLUE), unsafe_allow_html=True)
c3.markdown(kpi("Orders", f"{orders:,}", "sales invoices", LIGHT), unsafe_allow_html=True)
c4.markdown(kpi("Average order value", gbp(aov), f"Median order {gbp(sales.groupby('InvoiceNo')['Revenue'].sum().median())}", GREEN), unsafe_allow_html=True)
c5.markdown(kpi("Return rate", f"{return_rate:.1%}", f"{gbp(returns)} of gross sales cancelled", RED), unsafe_allow_html=True)

# ------------------------------------------------------------------ monthly data
f = f.assign(Month=f["InvoiceDate"].dt.to_period("M").dt.to_timestamp())
sales = f[~f["IsCancellation"]]
canc = f[f["IsCancellation"]]
monthly = pd.DataFrame({"net": f.groupby("Month")["Revenue"].sum()})
monthly["gross"] = sales.groupby("Month")["Revenue"].sum()
monthly["returns"] = -canc.groupby("Month")["Revenue"].sum()
order_tot = sales.groupby(["Month", "InvoiceNo"])["Revenue"].sum().reset_index()
monthly["orders"] = order_tot.groupby("Month")["InvoiceNo"].nunique()
monthly["aov_mean"] = order_tot.groupby("Month")["Revenue"].mean()
monthly["aov_median"] = order_tot.groupby("Month")["Revenue"].median()
monthly = monthly.fillna(0)
monthly["return_rate"] = np.where(monthly["gross"] > 0, monthly["returns"] / monthly["gross"], 0)

last_month = data_end.to_period("M").to_timestamp()
partial = last_month if data_end < (last_month + pd.offsets.MonthEnd(0)).normalize() else None

# quick highlights
peak = monthly["net"].idxmax()
top_country = f.groupby("Country")["Revenue"].sum().sort_values(ascending=False)
p_all = f[f["IsProduct"]]
top_cat = p_all.groupby("Category")["Revenue"].sum().sort_values(ascending=False)
chips = [
    f"Peak month: <b>{peak:%b %Y}</b> ({gbp(monthly.loc[peak, 'net'])})",
    f"Largest market: <b>{top_country.index[0]}</b> ({top_country.iloc[0] / top_country.sum():.0%} of net revenue)",
]
if len(top_cat):
    chips.append(f"Top category: <b>{top_cat.index[0]}</b> ({top_cat.iloc[0] / top_cat.sum():.0%} of product revenue)")
st.markdown("".join(f'<span class="chip">{c}</span>' for c in chips), unsafe_allow_html=True)

# ------------------------------------------------------------------ revenue trends
section("Revenue trends", "Monthly performance. The last month in the data is incomplete" + (f" ({data_end:%d %b %Y})." if partial else "."))
tab_rev, tab_aov, tab_ret = st.tabs(["Net revenue", "Orders and average order value", "Return rate"])

with tab_rev:
    colors = [LIGHT if (partial is not None and m == partial) else NAVY for m in monthly.index]
    fig = go.Figure()
    fig.add_bar(x=monthly.index, y=monthly["net"], marker_color=colors, name="Net revenue",
                hovertemplate="%{x|%b %Y}<br>Net revenue £%{y:,.0f}<extra></extra>")
    fig.add_scatter(x=monthly.index, y=monthly["net"].rolling(3, min_periods=1).mean(), mode="lines",
                    line=dict(color="#F28E2B", width=2.5), name="3-month average",
                    hovertemplate="3-mo avg £%{y:,.0f}<extra></extra>")
    fig.update_layout(title="Net revenue by month (light bar = partial month)", yaxis_title="Net revenue (£)",
                      legend=dict(orientation="h", y=1.12, x=0), bargap=.25)
    show_chart(fig)

with tab_aov:
    fig = go.Figure()
    fig.add_bar(x=monthly.index, y=monthly["orders"], name="Orders", marker_color=LIGHT, yaxis="y",
                hovertemplate="%{x|%b %Y}<br>%{y:,} orders<extra></extra>")
    fig.add_scatter(x=monthly.index, y=monthly["aov_mean"], name="AOV (mean)", mode="lines+markers",
                    line=dict(color=NAVY, width=2.5), yaxis="y2", hovertemplate="Mean £%{y:,.0f}<extra></extra>")
    fig.add_scatter(x=monthly.index, y=monthly["aov_median"], name="AOV (median)", mode="lines+markers",
                    line=dict(color="#F28E2B", width=2.5, dash="dot"), yaxis="y2", hovertemplate="Median £%{y:,.0f}<extra></extra>")
    fig.update_layout(title="Orders and average order value by month",
                      yaxis=dict(title="Orders"), yaxis2=dict(title="Order value (£)", overlaying="y", side="right", showgrid=False),
                      legend=dict(orientation="h", y=1.12, x=0), bargap=.3)
    show_chart(fig)
    st.caption("The mean AOV swings with a few very large orders; the median is a steadier view of a typical order.")

with tab_ret:
    fig = go.Figure()
    fig.add_bar(x=monthly.index, y=monthly["return_rate"] * 100, marker_color=RED,
                hovertemplate="%{x|%b %Y}<br>%{y:.1f}% of gross sales<extra></extra>")
    fig.update_layout(title="Cancelled/returned value as % of gross sales", yaxis_title="Return rate (%)", bargap=.3)
    show_chart(fig)
    st.caption("Spikes are usually caused by a few very large cancelled orders rather than broad returns.")

# ------------------------------------------------------------------ geography
section("Geographic analysis", "Where revenue comes from")
g_left, g_right = st.columns([3, 2])

geo = pd.DataFrame({"net": f.groupby("Country")["Revenue"].sum()})
geo["customers"] = f.groupby("Country")["CustomerID"].nunique()
geo["orders"] = sales.groupby("Country")["InvoiceNo"].nunique()
geo["gross"] = sales.groupby("Country")["Revenue"].sum()
geo["aov"] = geo["gross"] / geo["orders"]
geo = geo.fillna(0).sort_values("net", ascending=False)
geo["share"] = geo["net"] / geo["net"].sum()

with g_left:
    exclude_uk = st.toggle("Exclude United Kingdom", value=False, help="The UK dominates revenue; excluding it shows the other markets more clearly.")
    mg = geo[(geo["net"] > 0) & ~geo.index.isin(["Unspecified", "European Community", "Channel Islands"])]
    if exclude_uk:
        mg = mg.drop(index="United Kingdom", errors="ignore")
    mg = mg.assign(map_name=[MAP_NAMES.get(c, c) for c in mg.index])
    if len(mg):
        fig = go.Figure(go.Choropleth(
            locations=mg["map_name"], locationmode="country names", z=np.log10(mg["net"].clip(lower=1)),
            text=mg.index, customdata=np.stack([mg["net"], mg["customers"], mg["share"] * 100], axis=-1),
            hovertemplate="<b>%{text}</b><br>Net revenue £%{customdata[0]:,.0f}<br>Customers %{customdata[1]:,.0f}<br>%{customdata[2]:.1f}% of total<extra></extra>",
            colorscale="Blues", marker_line_color="white", marker_line_width=.5,
            colorbar=dict(title="Net revenue", tickvals=[2, 3, 4, 5, 6], ticktext=["£100", "£1K", "£10K", "£100K", "£1M"], len=.75),
        ))
        fig.update_geos(showframe=False, showcoastlines=False, projection_type="natural earth",
                        landcolor="#EEF1F6", showland=True, bgcolor="rgba(0,0,0,0)", lataxis_range=[-45, 80])
        fig.update_layout(title="Net revenue by country (log colour scale)", height=430, margin=dict(l=0, r=0, t=40, b=0))
        show_chart(fig)
    else:
        st.info("No countries to display.")

with g_right:
    top = geo.head(10).reset_index().rename(columns={"index": "Country"})
    show = top.assign(
        **{"Net revenue": top["net"].map(lambda v: f"£{v:,.0f}"), "Share": top["share"].map(lambda v: f"{v:.1%}"),
           "Customers": top["customers"].astype(int), "AOV": top["aov"].map(lambda v: f"£{v:,.0f}")}
    )[["Country", "Net revenue", "Share", "Customers", "AOV"]]
    st.markdown("**Top 10 countries**")
    show_table(show, hide_index=True, height=390)
    uk_share = geo["share"].get("United Kingdom", 0)
    st.caption(f"UK share of net revenue: {uk_share:.0%}. Outside the UK the average order is typically larger but rests on fewer customers.")

# ------------------------------------------------------------------ products
section("Product performance", "Real products only (postage, fees and other non-product codes are excluded)")
p = f[f["IsProduct"]]
p_sales = p[~p["IsCancellation"]]
metric = st.radio("Rank products by", ["Net revenue", "Units sold"], horizontal=True)

pl, pr = st.columns(2)
with pl:
    if metric == "Net revenue":
        top_p = p.groupby("ProductName")["Revenue"].sum().nlargest(10).sort_values()
        label, fmt = "Net revenue (£)", "£%{x:,.0f}"
    else:
        top_p = p_sales.groupby("ProductName")["Quantity"].sum().nlargest(10).sort_values()
        label, fmt = "Units sold", "%{x:,.0f} units"
    fig = go.Figure(go.Bar(x=top_p.values, y=[n[:38] for n in top_p.index], orientation="h", marker_color=NAVY,
                           customdata=top_p.index, hovertemplate="%{customdata}<br>" + fmt + "<extra></extra>"))
    fig.update_layout(title=f"Top 10 products by {metric.lower()}", xaxis_title=label, height=430)
    show_chart(fig)

with pr:
    cat_net = p.groupby("Category")["Revenue"].sum().sort_values(ascending=False)
    cat_net = cat_net[cat_net > 0]
    named = cat_net.drop(index="Other / uncategorised", errors="ignore")
    top10 = named.head(10)
    pie = pd.concat([top10, pd.Series({"Other categories": cat_net.sum() - top10.sum()})])
    fig = go.Figure(go.Pie(labels=pie.index, values=pie.values, hole=.5, sort=False, textinfo="percent",
                           marker=dict(colors=px.colors.qualitative.Set3, line=dict(color="white", width=1.5)),
                           hovertemplate="%{label}<br>£%{value:,.0f} (%{percent})<extra></extra>"))
    fig.update_layout(title="Revenue by product category (top 10 + others)", height=430,
                      legend=dict(font=dict(size=11)),
                      annotations=[dict(text=f"<b>{gbp(cat_net.sum())}</b><br>product revenue", showarrow=False, font=dict(size=13))])
    show_chart(fig)

cat_tbl = pd.DataFrame({
    "Net revenue": cat_net,
    "Share": cat_net / cat_net.sum(),
    "Products": p_sales.groupby("Category")["StockCode"].nunique(),
    "Units sold": p_sales.groupby("Category")["Quantity"].sum(),
})
gross_c = p_sales.groupby("Category")["Revenue"].sum()
cat_tbl["Return rate"] = (-p[p["IsCancellation"]].groupby("Category")["Revenue"].sum() / gross_c).reindex(cat_tbl.index).fillna(0)
cat_tbl = cat_tbl.fillna(0)
with st.expander("Category details"):
    d = cat_tbl.assign(**{
        "Net revenue": cat_tbl["Net revenue"].map(lambda v: f"£{v:,.0f}"),
        "Share": cat_tbl["Share"].map(lambda v: f"{v:.1%}"),
        "Products": cat_tbl["Products"].astype(int),
        "Units sold": cat_tbl["Units sold"].map(lambda v: f"{v:,.0f}"),
        "Return rate": cat_tbl["Return rate"].map(lambda v: f"{v:.1%}"),
    })
    show_table(d)
    st.caption("Categories are derived from product descriptions with keyword rules (the data has no category field); "
               "Home Décor & Gifts acts as a catch-all, so treat category shares as approximate. "
               "A high return rate in a category can come from one very large cancelled order.")
