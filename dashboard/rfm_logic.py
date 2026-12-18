"""Segment playbook and personalised recommendations (from the RFM notebook)."""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_INFO = {
    "Champions": dict(icon="🏆", goal="Protect", tagline="Bought recently, order often and spend the most.",
        action="Reward and retain: assign an account manager, give early access to new and seasonal ranges, and ask for referrals. Avoid discounting."),
    "Loyal Customers": dict(icon="💙", goal="Protect", tagline="Order regularly and reasonably recently.",
        action="Upsell and cross-sell across categories, offer volume pricing or loyalty tiers, and keep contact regular."),
    "Potential Loyalists": dict(icon="🌱", goal="Grow", tagline="Recent buyers with moderate frequency.",
        action="Encourage the next order with bundles, free-shipping thresholds and reorder reminders."),
    "New Customers": dict(icon="✨", goal="Grow", tagline="Very recent first-time buyers.",
        action="Onboard them: welcome message, best-seller guide and a quick follow-up to secure the second order."),
    "Promising": dict(icon="🚀", goal="Grow", tagline="Recent buyers with low frequency so far.",
        action="Build the habit with recommendations based on the first purchase and a time-limited offer."),
    "Need Attention": dict(icon="⏰", goal="Re-engage", tagline="Average on all measures and starting to cool.",
        action="Time-sensitive reactivation: remind them of past favourites and make a limited-time offer."),
    "About to Sleep": dict(icon="😴", goal="Re-engage", tagline="Below-average recency and frequency.",
        action="Light-touch nudges: new arrivals, seasonally relevant ranges and low-cost reminders."),
    "At Risk": dict(icon="⚠️", goal="Win back", tagline="Used to order often but has been quiet for a while.",
        action="Personal outreach: ask what changed, make a targeted win-back offer and highlight new products in their usual categories."),
    "Can't Lose Them": dict(icon="🚨", goal="Win back (urgent)", tagline="Among the most frequent buyers, but now silent.",
        action="Top priority: contact them directly, tailor an offer and find out whether they changed supplier or needs."),
    "Hibernating": dict(icon="🧊", goal="Low priority", tagline="Low engagement and inactive for a long time.",
        action="Use automated, low-cost win-back or seasonal campaigns and stop spending effort if there is no response."),
}


def segment_stats(rfm: pd.DataFrame) -> pd.DataFrame:
    g = rfm.groupby("Segment")
    out = pd.DataFrame({
        "Customers": g.size(),
        "Net revenue": g["Monetary"].sum(),
        "Avg net spend": g["Monetary"].mean(),
        "Avg orders": g["Frequency"].mean(),
        "Avg recency (days)": g["Recency"].mean(),
        "Avg order value": g["GrossSales"].sum() / g["Frequency"].sum(),
    })
    out["% customers"] = out["Customers"] / out["Customers"].sum() * 100
    out["% revenue"] = out["Net revenue"] / out["Net revenue"].sum() * 100
    return out


def recommendations(cust: pd.Series, seg_stats: pd.DataFrame, cust_categories: set[str],
                    penetration: pd.Series) -> list[tuple[str, str, str]]:
    """Return a list of (icon, title, text) personalised recommendations."""
    seg = cust["Segment"]
    info = SEGMENT_INFO[seg]
    s = seg_stats.loc[seg]
    recs: list[tuple[str, str, str]] = [(info["icon"], f"{info['goal']}: {seg}", info["action"])]

    # 1. ordering rhythm
    gap, rec_days, freq = cust["OwnGapDays"], int(cust["Recency"]), int(cust["Frequency"])
    if freq >= 3 and pd.notna(gap):
        eff_gap = max(float(gap), 7.0)                       # weekly floor: same-day/daily orderers are not "overdue" after a couple of days
        ratio = rec_days / eff_gap
        rhythm = "almost every day" if gap < 1 else f"every ~{gap:.0f} days"
        if ratio > 3:
            rec = ("📞", "Well overdue for an order",
                   f"Usually orders {rhythm} but has been silent for {rec_days} days ({ratio:.1f}x the usual gap). Contact now with a personal call or tailored offer.")
        elif ratio > 1.5:
            rec = ("🔔", "Slightly overdue",
                   f"Usually orders {rhythm}; the last order was {rec_days} days ago ({ratio:.1f}x the usual gap). A friendly reorder reminder is worthwhile.")
        else:
            rec = ("✅", "On a healthy rhythm",
                   f"Usually orders {rhythm} and the last order was {rec_days} days ago. No intervention needed; protect availability of their regular items.")
        recs.append(rec)
    elif freq == 1:
        recs.append(("🔁", "Convert to a repeat buyer",
                     f"Only one order so far (last order {rec_days} days ago). A reorder prompt featuring the products they already bought is the quickest route to a second order."))
    else:
        recs.append(("🔁", "Build the ordering habit",
                     f"{freq} orders so far (last one {rec_days} days ago). Not enough history for a reliable rhythm yet, so keep contact regular."))

    # 2. cross-sell
    missing = penetration.drop(index=[c for c in cust_categories if c in penetration.index], errors="ignore")
    missing = missing[missing >= 0.40].sort_values(ascending=False).head(2)
    if len(missing):
        names = " and ".join(missing.index)
        shares = " / ".join(f"{v:.0%}" for v in missing.values)
        recs.append(("🧩", "Cross-sell opportunity",
                     f"Introduce {names}: bought by {shares} of customers but not yet by this one."))
    else:
        recs.append(("🧩", "Broad range buyer", "Already buys across the main product categories; focus on depth (new items in their favourite categories)."))

    # 3. value vs segment
    spend_delta = cust["Monetary"] / s["Avg net spend"] - 1
    aov_delta = cust["AOV"] / s["Avg order value"] - 1
    if aov_delta < -0.2:
        recs.append(("🛒", "Basket-growth opportunity",
                     f"Average order value £{cust['AOV']:,.0f} is {abs(aov_delta):.0%} below the {seg} average (£{s['Avg order value']:,.0f}). Try bundles, volume pricing or minimum-order incentives."))
    elif aov_delta > 0.2 and seg in ("At Risk", "Can't Lose Them", "Need Attention", "About to Sleep", "Hibernating"):
        recs.append(("💰", "Worth more than the typical customer here",
                     f"Average order value £{cust['AOV']:,.0f} is {aov_delta:.0%} above the {seg} average (£{s['Avg order value']:,.0f}), so winning this account back is worth more than for a typical {seg} customer. Prioritise outreach."))
    elif aov_delta > 0.2:
        recs.append(("💎", "High-value baskets",
                     f"Average order value £{cust['AOV']:,.0f} is {aov_delta:.0%} above the {seg} average (£{s['Avg order value']:,.0f}). Maintain service levels and make sure they hear about premium or new lines first."))
    else:
        recs.append(("📊", "In line with segment",
                     f"Net spend is {spend_delta:+.0%} versus the {seg} average, with a typical basket size (£{cust['AOV']:,.0f})."))
    return recs
