"""Reusable metric functions shared by the notebooks."""
import numpy as np
import pandas as pd

from cleaning import SNAPSHOT


def party_funded(deals):
    """One row per (user, funded deal). Client and freelancer are both parties."""
    f = deals[deals["funded_at"].notna()]
    cols = ["funded_at", "deal_id", "amount_clean", "status"]
    c = f.loc[~f["orphan_client"].astype(bool), ["client_id"] + cols].rename(columns={"client_id": "user_id"})
    fr = f[["freelancer_id"] + cols].rename(columns={"freelancer_id": "user_id"})
    return pd.concat([c, fr], ignore_index=True)


def user_activation(users, deals, window_days=14):
    first = party_funded(deals).groupby("user_id")["funded_at"].min().rename("first_funded_at")
    u = users.merge(first, left_on="user_id", right_index=True, how="left")
    u["days_to_activate"] = (u["first_funded_at"] - u["signup_date"]).dt.total_seconds() / 86400
    u["activated"] = u["days_to_activate"] <= window_days
    u["mature"] = u["signup_date"] <= SNAPSHOT - pd.Timedelta(days=window_days)
    return u


def second_deal(deals, window_days=30):
    p = party_funded(deals).sort_values(["user_id", "funded_at"])
    p["n"] = p.groupby("user_id").cumcount() + 1
    t1 = p[p["n"] == 1].set_index("user_id")["funded_at"].rename("t1")
    t2 = p[p["n"] == 2].set_index("user_id")["funded_at"].rename("t2")
    df = pd.concat([t1, t2], axis=1)
    df["second_within_window"] = (df["t2"] - df["t1"]).dt.total_seconds() / 86400 <= window_days
    df["mature"] = df["t1"] <= SNAPSHOT - pd.Timedelta(days=window_days)
    return df.reset_index()


def user_value(deals):
    """Released KES per user over deals they took part in (client or freelancer)."""
    p = party_funded(deals)
    p = p[(p["status"] == "Released") & p["amount_clean"].notna()]
    return p.groupby("user_id")["amount_clean"].sum()


def rfm_table(deals):
    p = party_funded(deals)
    g = p.groupby("user_id").agg(last_funded=("funded_at", "max"), frequency=("deal_id", "count"))
    g["recency"] = (SNAPSHOT - g["last_funded"]).dt.days
    g["monetary"] = user_value(deals).reindex(g.index).fillna(0)
    g["R"] = pd.qcut(g["recency"].rank(method="first"), 4, labels=[4, 3, 2, 1]).astype(int)
    g["F"] = pd.qcut(g["frequency"].rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    g["M"] = pd.qcut(g["monetary"].rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
    g["score"] = g[["R", "F", "M"]].sum(axis=1)
    g["segment"] = pd.cut(g["score"], bins=[2, 5, 8, 10, 12],
                          labels=["At risk", "Needs attention", "Loyal", "Champions"])
    return g.reset_index()


def cohort_retention(deals, last_month="2026-11"):
    """% of each first-funded-month cohort funding a deal k months later. Incomplete cells are NaN."""
    p = party_funded(deals)
    p["month"] = p["funded_at"].dt.to_period("M")
    p = p.join(p.groupby("user_id")["month"].min().rename("cohort"), on="user_id")
    p["k"] = (p["month"] - p["cohort"]).apply(lambda x: x.n)
    counts = p.groupby(["cohort", "k"])["user_id"].nunique().unstack()
    ret = counts.div(counts[0], axis=0) * 100
    last = pd.Period(last_month, "M")
    for c in ret.index:
        for k in ret.columns:
            if c + int(k) > last:
                ret.loc[c, k] = np.nan
    return ret, counts