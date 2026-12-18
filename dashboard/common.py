"""Shared helpers: data loading, styling, small UI components."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import data_prep

NAVY = "#1F3864"
BLUE = "#4C78A8"
LIGHT = "#9DB4D6"
GREEN = "#2E9E5B"
RED = "#D64545"
GREY = "#98A2B3"

SEGMENT_ORDER = [
    "Champions", "Loyal Customers", "Potential Loyalists", "New Customers", "Promising",
    "Need Attention", "About to Sleep", "At Risk", "Can't Lose Them", "Hibernating",
]
SEGMENT_COLORS = {
    "Champions": "#1a7f37", "Loyal Customers": "#4daf4a", "Potential Loyalists": "#a6d96a",
    "New Customers": "#66c2a5", "Promising": "#3288bd", "Need Attention": "#e6b800",
    "About to Sleep": "#fdae61", "At Risk": "#f46d43", "Can't Lose Them": "#d73027", "Hibernating": "#8c8c8c",
}

CSS = """
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1400px;}
[data-testid="stSidebar"] {background: #FFFFFF; border-right: 1px solid #E6E9F0;}
h1, h2, h3 {color: #1F3864;}

.hero {background: linear-gradient(120deg, #0f2447 0%, #1F3864 55%, #2f5597 100%);
       color: #fff; padding: 1.35rem 1.8rem; border-radius: 16px; margin-bottom: 1.1rem;
       box-shadow: 0 6px 18px rgba(31,56,100,.18);}
.hero .eyebrow {font-size: .75rem; letter-spacing: .12em; text-transform: uppercase; opacity: .75; font-weight: 600;}
.hero .title {font-size: 1.9rem; font-weight: 750; line-height: 1.15; margin: .15rem 0 .25rem 0;}
.hero .meta {font-size: .92rem; opacity: .85;}

.kpi {background: #fff; border: 1px solid #E6E9F0; border-left: 5px solid var(--accent, #1F3864);
      border-radius: 12px; padding: .85rem 1.05rem; box-shadow: 0 1px 3px rgba(16,24,40,.06); height: 100%;}
.kpi .label {font-size: .7rem; letter-spacing: .07em; text-transform: uppercase; color: #667085; font-weight: 650;}
.kpi .value {font-size: 1.65rem; font-weight: 750; color: #101828; line-height: 1.25;}
.kpi .sub {font-size: .78rem; color: #667085; margin-top: .1rem;}
.kpi .up {color: #1a7f37; font-weight: 600;} .kpi .down {color: #c0392b; font-weight: 600;}

.section-title {font-size: 1.08rem; font-weight: 720; color: #1F3864; margin: 1.1rem 0 .35rem 0;}
.section-sub {font-size: .85rem; color: #667085; margin: -.25rem 0 .5rem 0;}

.chip {display: inline-block; background: #EEF3FA; color: #1F3864; border-radius: 999px;
       padding: .28rem .8rem; font-size: .82rem; margin: 0 .4rem .4rem 0; border: 1px solid #DCE6F5;}

.badge {display: inline-block; padding: .3rem .9rem; border-radius: 999px; font-weight: 700;
        font-size: .95rem; color: #fff; letter-spacing: .01em;}
.score-card {background: #fff; border: 1px solid #E6E9F0; border-radius: 14px; padding: .9rem 1rem;
             text-align: center; box-shadow: 0 1px 3px rgba(16,24,40,.06);}
.score-card .name {font-size: .7rem; letter-spacing: .09em; text-transform: uppercase; color: #667085; font-weight: 650;}
.score-card .num {font-size: 2.3rem; font-weight: 800; color: #1F3864; line-height: 1.1;}
.score-card .num span {font-size: 1rem; color: #98A2B3; font-weight: 600;}
.score-card .dots {font-size: 1.05rem; letter-spacing: .15em; margin: .1rem 0;}
.score-card .desc {font-size: .8rem; color: #667085;}

.rec {display: flex; gap: .75rem; padding: .7rem .2rem; border-bottom: 1px solid #F0F2F7;}
.rec:last-child {border-bottom: none;}
.rec .ico {font-size: 1.25rem; line-height: 1.5;}
.rec .ttl {font-weight: 700; color: #101828; font-size: .93rem;}
.rec .txt {color: #475467; font-size: .88rem; line-height: 1.45;}
.pill {display: inline-block; padding: .12rem .6rem; border-radius: 999px; font-size: .72rem; font-weight: 700;
       background: #EEF3FA; color: #1F3864; margin-left: .35rem;}
</style>
"""


def setup_page() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading data ...")
def load_transactions() -> pd.DataFrame:
    if not data_prep.TX_PATH.exists() or not data_prep.RFM_PATH.exists():
        with st.spinner("Preparing data files (first run only, about a minute) ..."):
            data_prep.build()
    df = pd.read_parquet(data_prep.TX_PATH)
    df["Country"] = df["Country"].astype(str)
    return df


@st.cache_data(show_spinner=False)
def load_rfm() -> pd.DataFrame:
    load_transactions()  # makes sure the files exist
    return pd.read_parquet(data_prep.RFM_PATH).set_index("CustomerID")


# ----------------------------------------------------------------------------- formatting
def gbp(v: float, decimals: int = 0) -> str:
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e6:
        return f"{sign}£{a / 1e6:,.2f}M"
    if a >= 1e4:
        return f"{sign}£{a / 1e3:,.1f}K"
    return f"{sign}£{a:,.{decimals}f}"


def kpi(label: str, value: str, sub: str = "", accent: str = NAVY) -> str:
    sub_html = f'<div class="sub">{sub}</div>' if sub else ""
    return (
        f'<div class="kpi" style="--accent:{accent}"><div class="label">{label}</div>'
        f'<div class="value">{value}</div>{sub_html}</div>'
    )


def section(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)
    if sub:
        st.markdown(f'<div class="section-sub">{sub}</div>', unsafe_allow_html=True)


def show_chart(fig, **kwargs) -> None:
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=10, r=10, t=40, b=10),
        font=dict(family="sans-serif", size=12, color="#344054"),
        title=dict(font=dict(size=14, color=NAVY)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, width="stretch", **kwargs)


def show_table(df: pd.DataFrame, **kwargs) -> None:
    st.dataframe(df, width="stretch", **kwargs)
