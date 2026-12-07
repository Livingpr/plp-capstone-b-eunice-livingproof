"""Reusable cleaning pipeline for the TrustLock pilot extract."""
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp("2026-12-01")
CHANNELS = ["Referral", "Community", "Social", "Search", "Partner"]
TIME_COLS = ["created_at", "funded_at", "accepted_at", "delivered_at",
             "approved_at", "released_at", "refunded_at"]
MAX_AMOUNT = 250_000
SMALL, LARGE = 2_000, 10_000


def audit_quality(users, deals, events):
    """Audit the RAW tables. Returns issue, dimension, table, column, rows_affected."""
    d = deals.copy()
    for c in TIME_COLS:
        d[c] = pd.to_datetime(d[c], errors="coerce")
    known = set(users["user_id"])
    county = users["county"].dropna()
    cat = deals["category"].dropna()
    rows = [
        ("Duplicate user rows", "Uniqueness", "users", "user_id", int(users.duplicated("user_id").sum())),
        ("Exact duplicate deal rows", "Uniqueness", "deals", "(all)", int(deals.duplicated().sum())),
        ("Missing county", "Completeness", "users", "county", int(users["county"].isna().sum())),
        ("Missing deal category", "Completeness", "deals", "category", int(deals["category"].isna().sum())),
        ("County written with wrong case or spaces", "Consistency", "users", "county",
         int((county != county.str.strip().str.title()).sum())),
        ("Channel written with wrong case or spaces", "Consistency", "users", "acquisition_channel",
         int((~users["acquisition_channel"].isin(CHANNELS)).sum())),
        ("Category written with wrong case", "Consistency", "deals", "category",
         int((cat != cat.str.strip().str.title()).sum())),
        ("Deals whose client_id is not a known user", "Validity", "deals", "client_id",
         int((~deals["client_id"].isin(known)).sum())),
        ("Amount zero or negative", "Validity", "deals", "amount_kes", int((deals["amount_kes"] <= 0).sum())),
        ("Amount above the KES 250,000 cap (typing error or outlier)", "Accuracy", "deals", "amount_kes",
         int((deals["amount_kes"] > MAX_AMOUNT).sum())),
        ("Approved before delivered (impossible order)", "Accuracy", "deals", "approved_at",
         int((d["approved_at"] < d["delivered_at"]).sum())),
        ("Events dated after the snapshot", "Timeliness", "deal_events", "event_time",
         int((pd.to_datetime(events["event_time"]) > SNAPSHOT).sum())),
        ("Deals still open at the snapshot (incomplete)", "Timeliness", "deals", "status",
         int((deals["status"] == "Open").sum())),
        ("Users signed up in the last 14 days (activation window incomplete)", "Timeliness", "users",
         "signup_date", int((pd.to_datetime(users["signup_date"]) > SNAPSHOT - pd.Timedelta(days=14)).sum())),
    ]
    return pd.DataFrame(rows, columns=["issue", "dimension", "table", "column", "rows_affected"])


def clean_trustlock(users, deals, events):
    """Clean users, deals and events. Returns (clean_users, clean_deals, clean_events, log).

    Rules: drop duplicates; standardise county, channel and category text; flag and exclude
    invalid amounts; flag deals with impossible timestamp order and exclude them from timing
    metrics; flag (do not delete) deals whose client is not a known user; add fee and timing
    columns. Nothing is deleted without being counted in the log.
    """
    log = []

    u = users.copy()
    n = len(u)
    u = u.drop_duplicates("user_id", keep="first").copy()
    log.append(f"Uniqueness: removed {n - len(u)} duplicate user rows ({len(u):,} users remain)")
    u["county_missing"] = u["county"].isna()
    u["county"] = u["county"].str.strip().str.title().fillna("Unknown")
    log.append(f"Completeness: {int(u['county_missing'].sum())} missing counties set to 'Unknown' and flagged")
    n_bad = int((~u["acquisition_channel"].isin(CHANNELS)).sum())
    u["acquisition_channel"] = u["acquisition_channel"].str.strip().str.title()
    assert u["acquisition_channel"].isin(CHANNELS).all(), "unknown channel after cleaning"
    log.append(f"Consistency: standardised {n_bad} acquisition_channel values and the county text")
    u["signup_date"] = pd.to_datetime(u["signup_date"])

    d = deals.copy()
    n = len(d)
    d = d.drop_duplicates().drop_duplicates("deal_id", keep="first").copy()
    log.append(f"Uniqueness: removed {n - len(d)} duplicate deal rows ({len(d):,} deals remain)")
    for c in TIME_COLS:
        d[c] = pd.to_datetime(d[c], errors="coerce")
    n_cat = int(d["category"].isna().sum())
    d["category"] = d["category"].str.strip().str.title().fillna("Unknown")
    log.append(f"Completeness and consistency: {n_cat} missing categories set to 'Unknown'; category case standardised")

    d["orphan_client"] = ~d["client_id"].isin(u["user_id"])
    log.append(f"Validity: {int(d['orphan_client'].sum())} deals have a client_id that is not a user; "
               "kept and flagged, excluded from user-level metrics")

    invalid = (d["amount_kes"] <= 0) | (d["amount_kes"] > MAX_AMOUNT)
    d["amount_invalid"] = invalid
    d["amount_clean"] = d["amount_kes"].where(~invalid)
    log.append(f"Validity and accuracy: {int(invalid.sum())} amounts are zero, negative or above KES {MAX_AMOUNT:,}; "
               "set to missing in amount_clean and excluded from value and fee metrics")

    order_bad = ((d["funded_at"] < d["created_at"]) | (d["accepted_at"] < d["funded_at"])
                 | (d["delivered_at"] < d["accepted_at"]) | (d["approved_at"] < d["delivered_at"])
                 | (d["released_at"] < d["approved_at"]))
    d["time_order_issue"] = order_bad
    log.append(f"Accuracy: {int(order_bad.sum())} deals have timestamps out of order; "
               "flagged and excluded from payment-time metrics")

    d["fee_total_kes"] = d["platform_fee_kes"] + d["network_fee_kes"]
    d["fee_pct"] = d["fee_total_kes"] / d["amount_clean"] * 100
    d["amount_band"] = np.select([d["amount_clean"].isna(), d["amount_clean"] < SMALL, d["amount_clean"] < LARGE],
                                 ["Unknown", "Small", "Medium"], default="Large")
    hrs = (d["released_at"] - d["delivered_at"]).dt.total_seconds() / 3600
    d["hours_delivery_to_release"] = hrs.where(~order_bad)
    d["paid_within_48h"] = (d["hours_delivery_to_release"] <= 48).astype(int)
    log.append(f"Derived: fee_total_kes, fee_pct, amount_band (Small < {SMALL:,}, Large >= {LARGE:,}), "
               "hours_delivery_to_release, paid_within_48h")
    log.append(f"Timeliness: {int((d['status'] == 'Open').sum())} deals are still open at the snapshot; "
               "stage and timing metrics use only deals old enough to have finished")

    e = events.copy()
    n = len(e)
    e["event_time"] = pd.to_datetime(e["event_time"])
    e = e.drop_duplicates("event_id").copy()
    log.append(f"Uniqueness: events checked, {n - len(e)} duplicates removed")
    return u, d, e, log