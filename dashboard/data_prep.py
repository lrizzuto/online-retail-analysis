"""Build the data files used by the dashboard from Online_Retail_Cleaned.xlsx.

Run once (or let the app run it automatically if the files in ./data are missing):
    python data_prep.py [path/to/Online_Retail_Cleaned.xlsx]

It mirrors the logic of the two analysis notebooks:
  * Online_Retail_Analysis.ipynb      -> product categories, revenue, returns
  * Online_Retail_RFM_Analysis.ipynb  -> RFM scores and segments
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from categories import categorise

HERE = Path(__file__).parent
DATA_DIR = HERE / "data"
TX_PATH = DATA_DIR / "transactions.parquet"
RFM_PATH = DATA_DIR / "rfm.parquet"
PRODUCT_RE = r"\d{5}[A-Za-z]*"

SOURCE_CANDIDATES = [
    HERE / "Online_Retail_Cleaned.xlsx",
    HERE.parent / "Online_Retail_Cleaned.xlsx",
    Path("Online_Retail_Cleaned.xlsx"),
    Path("/mnt/user-data/outputs/Online_Retail_Cleaned.xlsx"),
]

SEGMENT_RULES = [
    (r"[1-2][1-2]", "Hibernating"),
    (r"[1-2][3-4]", "At Risk"),
    (r"[1-2]5", "Can't Lose Them"),
    (r"3[1-2]", "About to Sleep"),
    (r"33", "Need Attention"),
    (r"[3-4][4-5]", "Loyal Customers"),
    (r"41", "Promising"),
    (r"51", "New Customers"),
    (r"[4-5][2-3]", "Potential Loyalists"),
    (r"5[4-5]", "Champions"),
]


def find_source(explicit: str | None = None) -> Path:
    paths = [Path(explicit)] if explicit else SOURCE_CANDIDATES
    for p in paths:
        if p.exists():
            return p
    raise FileNotFoundError(
        "Online_Retail_Cleaned.xlsx not found. Put it next to app.py (or pass its path to data_prep.py)."
    )


def _nice_name(s: pd.Series) -> pd.Series:
    return s.str.strip().str.title().str.replace("'S", "'s", regex=False)


def _quintile_score(values: pd.Series, higher_is_better: bool) -> pd.Series:
    # Percentile rank -> 1..5; customers with identical values share a score.
    pct = values.rank(method="min", ascending=higher_is_better, pct=True)
    return np.ceil(pct * 5).clip(1, 5).astype(int)


def _segment(r: int, f: int) -> str:
    import re

    key = f"{r}{f}"
    for pattern, name in SEGMENT_RULES:
        if re.fullmatch(pattern, key):
            return name
    raise ValueError(key)


def build(source: str | None = None) -> None:
    src = find_source(source)
    print(f"Reading {src} ...")
    df = pd.read_excel(src, sheet_name="Cleaned Data")

    df["InvoiceNo"] = df["InvoiceNo"].astype(str)
    df["StockCode"] = df["StockCode"].astype(str)
    df["CustomerID"] = df["CustomerID"].astype(int)
    df["IsCancellation"] = df["IsCancellation"].astype(bool)
    df["IsProduct"] = df["StockCode"].str.fullmatch(PRODUCT_RE)

    # one description per StockCode (most common), then derive category
    desc = df.groupby("StockCode")["Description"].agg(lambda s: s.value_counts().index[0])
    name_map = _nice_name(desc)
    cat_map = desc.map(categorise)
    df["ProductName"] = df["StockCode"].map(name_map)
    df["Category"] = np.where(df["IsProduct"], df["StockCode"].map(cat_map), "Non-product (postage, fees, other)")
    df = df.drop(columns=["Description"])

    # ------------------------------------------------------------------ RFM
    sales = df[~df.IsCancellation]
    cancels = df[df.IsCancellation]
    snapshot = df["InvoiceDate"].max().normalize() + pd.Timedelta(days=1)

    rfm = sales.groupby("CustomerID").agg(
        FirstPurchase=("InvoiceDate", "min"),
        LastPurchase=("InvoiceDate", "max"),
        Frequency=("InvoiceNo", "nunique"),
        GrossSales=("Revenue", "sum"),
        Units=("Quantity", "sum"),
        Country=("Country", "first"),
    )
    rfm["Recency"] = (snapshot - rfm["LastPurchase"].dt.normalize()).dt.days
    rfm["Returns"] = -cancels.groupby("CustomerID")["Revenue"].sum().reindex(rfm.index).fillna(0)
    rfm["Monetary"] = rfm["GrossSales"] - rfm["Returns"]
    rfm = rfm[rfm["Monetary"] > 0].copy()

    rfm["R"] = _quintile_score(rfm["Recency"], higher_is_better=False)
    rfm["F"] = _quintile_score(rfm["Frequency"], higher_is_better=True)
    rfm["M"] = _quintile_score(rfm["Monetary"], higher_is_better=True)
    rfm["RFM_Score"] = rfm["R"].astype(str) + rfm["F"].astype(str) + rfm["M"].astype(str)
    rfm["Segment"] = [_segment(r, f) for r, f in zip(rfm["R"], rfm["F"])]
    rfm["AOV"] = rfm["GrossSales"] / rfm["Frequency"]
    rfm["Rank"] = rfm["Monetary"].rank(ascending=False, method="first").astype(int)

    # customer's own ordering rhythm (median days between orders)
    inv = (
        sales.groupby(["CustomerID", "InvoiceNo"])["InvoiceDate"].min().reset_index().sort_values(["CustomerID", "InvoiceDate"])
    )
    inv["gap"] = inv.groupby("CustomerID")["InvoiceDate"].diff().dt.days
    rfm["OwnGapDays"] = inv.groupby("CustomerID")["gap"].median().reindex(rfm.index)
    rfm["Snapshot"] = snapshot

    DATA_DIR.mkdir(exist_ok=True)
    df.to_parquet(TX_PATH, index=False)
    rfm.reset_index().to_parquet(RFM_PATH, index=False)
    print(f"Saved {len(df):,} transaction rows and {len(rfm):,} customers to {DATA_DIR}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else None)
