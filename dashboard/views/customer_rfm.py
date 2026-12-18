"""Page 2: Customer RFM analysis (based on Online_Retail_RFM_Analysis.ipynb)."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from common import (BLUE, GREEN, LIGHT, NAVY, RED, SEGMENT_COLORS, SEGMENT_ORDER, gbp, kpi, load_rfm,
                    load_transactions, section, setup_page, show_chart, show_table)
from rfm_logic import SEGMENT_INFO, recommendations, segment_stats

setup_page()
tx = load_transactions()
rfm = load_rfm()
seg_stats = segment_stats(rfm).reindex(SEGMENT_ORDER)


@st.cache_data(show_spinner=False)
def category_penetration() -> pd.Series:
    p = tx[tx["IsProduct"] & ~tx["IsCancellation"] & tx["CustomerID"].isin(rfm.index)]
    return (p.groupby("Category")["CustomerID"].nunique() / len(rfm)).sort_values(ascending=False)


@st.cache_data(show_spinner=False)
def customer_tx(cid: int) -> pd.DataFrame:
    return tx[tx["CustomerID"] == cid]


# ------------------------------------------------------------------ header
st.markdown(
    '<div class="hero"><div class="eyebrow">Online Retail Analytics</div>'
    '<div class="title">Customer RFM Analysis</div>'
    '<div class="meta">Recency, Frequency and Monetary value: find a customer, see their segment and what to do next.</div></div>',
    unsafe_allow_html=True,
)

tab_lookup, tab_segments = st.tabs(["🔎 Customer lookup", "📈 Segment overview"])

# ================================================================== customer lookup
with tab_lookup:
    s1, s2 = st.columns([1, 2])
    seg_filter = s1.selectbox("Filter by segment (optional)", ["All segments"] + SEGMENT_ORDER)
    pool = rfm if seg_filter == "All segments" else rfm[rfm["Segment"] == seg_filter]
    pool = pool.sort_values("Monetary", ascending=False)
    if pool.empty:
        st.warning("No customers in this segment.")
        st.stop()

    labels = {cid: f"{cid}  |  {r.Country}  |  £{r.Monetary:,.0f}  |  {r.Segment}" for cid, r in pool.iterrows()}
    cid = s2.selectbox(
        f"Customer ({len(pool):,} available, type to search)", options=list(pool.index),
        format_func=lambda i: labels[i], help="Start typing a customer ID or country to search the list; sorted by net spend.",
    )

    c = rfm.loc[cid]
    seg = c["Segment"]
    color = SEGMENT_COLORS[seg]
    info = SEGMENT_INFO[seg]
    ctx = customer_tx(cid)
    sales = ctx[~ctx["IsCancellation"]]
    pct_top = c["Rank"] / len(rfm)

    # ---- hero card for the customer
    st.markdown(
        f'<div class="hero" style="background:linear-gradient(120deg,#0f2447 0%,#1F3864 60%,{color}CC 140%);">'
        f'<div class="eyebrow">Customer</div>'
        f'<div class="title">#{cid} <span class="badge" style="background:{color};margin-left:.6rem;vertical-align:middle;">{info["icon"]} {seg}</span></div>'
        f'<div class="meta">{info["tagline"]} &nbsp;|&nbsp; Ranked <b>#{int(c["Rank"]):,}</b> of {len(rfm):,} by net spend (top {pct_top:.1%}) '
        f'&nbsp;|&nbsp; RFM score <b>{c["RFM_Score"]}</b></div></div>',
        unsafe_allow_html=True,
    )

    # ---- R / F / M score cards
    def dots(score: int) -> str:
        return "".join(f'<span style="color:{color if i < score else "#D0D5DD"}">●</span>' for i in range(5))

    def score_card(name: str, score: int, desc: str) -> str:
        return (f'<div class="score-card"><div class="name">{name}</div><div class="num">{score}<span> / 5</span></div>'
                f'<div class="dots">{dots(score)}</div><div class="desc">{desc}</div></div>')

    r1, r2, r3 = st.columns(3)
    r1.markdown(score_card("Recency", int(c["R"]), f"{int(c['Recency'])} days since last order"), unsafe_allow_html=True)
    r2.markdown(score_card("Frequency", int(c["F"]), f"{int(c['Frequency'])} order{'s' if c['Frequency'] != 1 else ''} placed"), unsafe_allow_html=True)
    r3.markdown(score_card("Monetary", int(c["M"]), f"£{c['Monetary']:,.0f} net spend"), unsafe_allow_html=True)

    st.write("")
    left, right = st.columns([5, 6], gap="large")

    # ---- personalised recommendations
    with left:
        cats = set(sales[sales["IsProduct"]].groupby("Category")["Revenue"].sum().loc[lambda s: s > 0].index)
        recs = recommendations(c, seg_stats, cats, category_penetration())
        with st.container(border=True):
            st.markdown(f'<div class="section-title" style="margin-top:0">Personalised recommendations'
                        f'<span class="pill">{info["goal"]}</span></div>', unsafe_allow_html=True)
            html = "".join(
                f'<div class="rec"><div class="ico">{ico}</div><div><div class="ttl">{ttl}</div><div class="txt">{txt}</div></div></div>'
                for ico, ttl, txt in recs
            )
            st.markdown(html, unsafe_allow_html=True)

    # ---- customer profile
    with right:
        with st.container(border=True):
            st.markdown('<div class="section-title" style="margin-top:0">Customer profile</div>', unsafe_allow_html=True)
            a1, a2, a3 = st.columns(3)
            a1.markdown(kpi("Location", str(c["Country"]), "country", NAVY), unsafe_allow_html=True)
            a2.markdown(kpi("First purchase", f"{c['FirstPurchase']:%d %b %Y}", f"{(c['LastPurchase'] - c['FirstPurchase']).days} days active in data", BLUE), unsafe_allow_html=True)
            a3.markdown(kpi("Last purchase", f"{c['LastPurchase']:%d %b %Y}", f"{int(c['Recency'])} days ago", LIGHT), unsafe_allow_html=True)
            st.write("")
            sg = seg_stats.loc[seg]

            def delta(v: float, ref: float) -> str:
                d = v / ref - 1 if ref else 0
                cls = "up" if d >= 0 else "down"
                return f'<span class="{cls}">{d:+.0%}</span> vs {seg} average'

            b1, b2, b3 = st.columns(3)
            b1.markdown(kpi("Net revenue", gbp(c["Monetary"]), delta(c["Monetary"], sg["Avg net spend"]), GREEN), unsafe_allow_html=True)
            b2.markdown(kpi("Average order value", gbp(c["AOV"]), delta(c["AOV"], sg["Avg order value"]), GREEN), unsafe_allow_html=True)
            b3.markdown(kpi("Transactions", f"{int(c['Frequency'])}", delta(c["Frequency"], sg["Avg orders"]), GREEN), unsafe_allow_html=True)
            if c["Returns"] > 0:
                st.caption(f"Gross sales £{c['GrossSales']:,.0f}, of which £{c['Returns']:,.0f} was cancelled or returned ({c['Returns'] / c['GrossSales']:.1%}).")

    # ---- charts
    section("What this customer buys", "Net revenue by product and by category (real products only)")
    pp = ctx[ctx["IsProduct"]]
    ch1, ch2 = st.columns([3, 2])
    with ch1:
        top_p = pp.groupby("ProductName")["Revenue"].sum().nlargest(10).sort_values()
        if len(top_p):
            fig = go.Figure(go.Bar(x=top_p.values, y=[n[:36] for n in top_p.index], orientation="h", marker_color=color,
                                   customdata=top_p.index, hovertemplate="%{customdata}<br>£%{x:,.0f}<extra></extra>"))
            fig.update_layout(title="Top products by net revenue", xaxis_title="Net revenue (£)", height=400)
            show_chart(fig)
        else:
            st.info("No product purchases to show.")
    with ch2:
        cat = pp.groupby("Category")["Revenue"].sum()
        cat = cat[cat > 0].sort_values(ascending=False)
        if len(cat):
            top = cat.head(7)
            if len(cat) > 7:
                top = pd.concat([top, pd.Series({"Other categories": cat.iloc[7:].sum()})])
            fig = go.Figure(go.Pie(labels=top.index, values=top.values, hole=.55, sort=False, textinfo="percent",
                                   marker=dict(colors=px.colors.qualitative.Set3, line=dict(color="white", width=1.5)),
                                   hovertemplate="%{label}<br>£%{value:,.0f} (%{percent})<extra></extra>"))
            fig.update_layout(title="Product categories", height=400, legend=dict(font=dict(size=11)),
                              annotations=[dict(text=f"<b>{len(cat)}</b><br>categories", showarrow=False, font=dict(size=14))])
            show_chart(fig)
        else:
            st.info("No category data to show.")

    section("Purchase history", "Monthly net spend")
    m = ctx.assign(Month=ctx["InvoiceDate"].dt.to_period("M").dt.to_timestamp()).groupby("Month")["Revenue"].sum()
    months = pd.date_range(tx["InvoiceDate"].min().to_period("M").to_timestamp(), tx["InvoiceDate"].max().to_period("M").to_timestamp(), freq="MS")
    m = m.reindex(months, fill_value=0)
    fig = go.Figure(go.Bar(x=m.index, y=m.values, marker_color=[RED if v < 0 else color for v in m.values],
                           hovertemplate="%{x|%b %Y}<br>£%{y:,.0f}<extra></extra>"))
    fig.update_layout(title="Net spend by month", yaxis_title="Net spend (£)", height=300, bargap=.3)
    show_chart(fig)

    with st.expander("Recent orders"):
        orders = (sales.groupby("InvoiceNo").agg(Date=("InvoiceDate", "min"), Lines=("StockCode", "nunique"),
                                                 Units=("Quantity", "sum"), Value=("Revenue", "sum"))
                  .sort_values("Date", ascending=False).head(15))
        orders["Value"] = orders["Value"].map(lambda v: f"£{v:,.2f}")
        show_table(orders)

# ================================================================== segment overview
with tab_segments:
    section("How the customer base splits across segments",
            f"{len(rfm):,} customers with net spend above zero. Segments are assigned from Recency and Frequency scores.")
    order = SEGMENT_ORDER
    ss = seg_stats.reindex(order)
    k1, k2, k3, k4 = st.columns(4)
    champ = ss.loc["Champions"]
    risk = ss.loc[["At Risk", "Can't Lose Them"]]
    k1.markdown(kpi("Champions", f"{champ['% customers']:.1f}%", f"of customers, {champ['% revenue']:.0f}% of revenue", SEGMENT_COLORS["Champions"]), unsafe_allow_html=True)
    k2.markdown(kpi("Revenue at risk", gbp(risk["Net revenue"].sum()), f"{int(risk['Customers'].sum())} At Risk / Can't Lose Them customers", RED), unsafe_allow_html=True)
    k3.markdown(kpi("Hibernating", f"{ss.loc['Hibernating', '% customers']:.1f}%", f"of customers, only {ss.loc['Hibernating', '% revenue']:.0f}% of revenue", "#8c8c8c"), unsafe_allow_html=True)
    k4.markdown(kpi("Active (ordered within 90 days)", f"{(rfm['Recency'] <= 90).mean():.0%}", f"of customers, {rfm.loc[rfm['Recency'] <= 90, 'Monetary'].sum() / rfm['Monetary'].sum():.0%} of revenue", BLUE), unsafe_allow_html=True)
    st.write("")

    o1, o2 = st.columns([3, 2])
    with o1:
        y = order[::-1]
        fig = go.Figure()
        fig.add_bar(y=y, x=ss.loc[y, "% customers"], orientation="h", name="% of customers", marker_color=LIGHT,
                    hovertemplate="%{y}<br>%{x:.1f}% of customers<extra></extra>")
        fig.add_bar(y=y, x=ss.loc[y, "% revenue"], orientation="h", name="% of net revenue", marker_color=NAVY,
                    hovertemplate="%{y}<br>%{x:.1f}% of revenue<extra></extra>")
        fig.update_layout(title="Share of customers vs share of revenue", barmode="group", height=470, xaxis_ticksuffix="%",
                          legend=dict(orientation="h", y=1.1, x=0))
        show_chart(fig)
    with o2:
        grid = rfm.pivot_table(index="R", columns="F", values="Monetary", aggfunc="size").reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5]).fillna(0)
        fig = go.Figure(go.Heatmap(z=grid.values, x=[1, 2, 3, 4, 5], y=[5, 4, 3, 2, 1], colorscale="Blues", showscale=False,
                                   text=grid.values.astype(int), texttemplate="%{text}",
                                   hovertemplate="R=%{y}, F=%{x}<br>%{z} customers<extra></extra>"))
        fig.update_layout(title="Customers by Recency x Frequency score", height=470,
                          xaxis=dict(title="Frequency score", type="category"), yaxis=dict(title="Recency score", type="category"))
        show_chart(fig)

    tbl = ss.copy()
    tbl.insert(0, "Goal", [SEGMENT_INFO[s]["goal"] for s in tbl.index])
    tbl = tbl.assign(**{
        "Customers": tbl["Customers"].astype(int),
        "% customers": tbl["% customers"].map(lambda v: f"{v:.1f}%"),
        "Net revenue": tbl["Net revenue"].map(lambda v: f"£{v:,.0f}"),
        "% revenue": tbl["% revenue"].map(lambda v: f"{v:.1f}%"),
        "Avg net spend": tbl["Avg net spend"].map(lambda v: f"£{v:,.0f}"),
        "Avg orders": tbl["Avg orders"].map(lambda v: f"{v:.1f}"),
        "Avg recency (days)": tbl["Avg recency (days)"].map(lambda v: f"{v:.0f}"),
        "Avg order value": tbl["Avg order value"].map(lambda v: f"£{v:,.0f}"),
    })[["Goal", "Customers", "% customers", "Net revenue", "% revenue", "Avg net spend", "Avg orders", "Avg recency (days)", "Avg order value"]]
    show_table(tbl)
    st.caption("Scores are percentile-based (1 to 5) and relative to this customer base; customers with identical values share a score. "
               "Net spend = sales minus cancellations. Recency is measured to the day after the last order in the data.")
