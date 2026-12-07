"""
TrustLock escrow pilot: SIMULATED data generator (seed 2026).
All data is synthetic: no real people, money, phone numbers or wallet addresses.

Writes data/raw/users.csv, data/raw/deals.csv and data/raw/deal_events.csv.
Run from the repository root:  python data/generate_data.py

Planted data-quality problems (for the audit): duplicate user and deal rows, missing and
inconsistently written county/channel/category text, deals whose client_id is not a user,
zero/negative/oversized amounts, approvals dated before delivery, and deals still open
at the 1 December 2026 snapshot.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
SALT = "trustlock-sim-2026"          # synthetic salt; a real salt must never be committed
PILOT_START = pd.Timestamp("2026-06-01")
PILOT_END = pd.Timestamp("2026-11-30 23:59:59")
SNAPSHOT = pd.Timestamp("2026-12-01 00:00:00")
N_USERS = 2000
TARGET_DEALS = 4200

rng = np.random.default_rng(SEED)
OUT = Path(__file__).resolve().parent / "raw"
OUT.mkdir(parents=True, exist_ok=True)


def pseudo(i):
    """Salted, shortened SHA-256 hash: the only user identifier in the data."""
    return hashlib.sha256(f"{SALT}-{i}".encode()).hexdigest()[:10]


def hours(x):
    return pd.Timedelta(hours=float(x))


# ======================================================================
# USERS (16 columns)
# ======================================================================
ids = np.arange(1, N_USERS + 1)
uid = np.array([pseudo(i) for i in ids])
signup_offset = (rng.beta(1.3, 1.0, N_USERS) * 181).astype(int)      # more signups later
signup_ts = (PILOT_START + pd.to_timedelta(signup_offset, unit="D")
             + pd.to_timedelta(rng.integers(0, 86400, N_USERS), unit="s"))

CHANNELS = ["Referral", "Community", "Social", "Search", "Partner"]
role = rng.choice(["Client", "Freelancer"], N_USERS, p=[0.42, 0.58])
channel = rng.choice(CHANNELS, N_USERS, p=[0.28, 0.22, 0.22, 0.14, 0.14])
profile_done = rng.random(N_USERS) < 0.64

users = pd.DataFrame({
    "user_id": uid,
    "signup_date": signup_ts.strftime("%Y-%m-%d"),
    "role": role,
    "acquisition_channel": channel,
    "county": rng.choice(["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret", "Nyeri", "Kisii", "Machakos"],
                         N_USERS, p=[.38, .14, .10, .10, .08, .07, .06, .07]),
    "device_type": rng.choice(["Android", "iOS", "Web"], N_USERS, p=[.55, .15, .30]),
    "age_band": rng.choice(["18-24", "25-34", "35-44", "45+"], N_USERS, p=[.25, .45, .20, .10]),
    "primary_category": rng.choice(["Writing", "Design", "Software", "Marketing", "Translation", "Video", "Other"], N_USERS),
    "experience_level": rng.choice(["Beginner", "Intermediate", "Expert"], N_USERS, p=[.30, .50, .20]),
    "kyc_level": rng.choice(["Basic", "Verified"], N_USERS, p=[.60, .40]),
    "preferred_language": rng.choice(["English", "Swahili"], N_USERS, p=[.70, .30]),
    "notification_opt_in": rng.random(N_USERS) < 0.72,
    "wallet_type": rng.choice(["Custodial test wallet", "Self-custody test wallet"], N_USERS, p=[.70, .30]),
    "connection_type": rng.choice(["Mobile data", "Wi-Fi"], N_USERS, p=[.65, .35]),
    "profile_completed": profile_done,
    "tester_wave": np.where(signup_offset < 61, "Wave 1", np.where(signup_offset < 122, "Wave 2", "Wave 3")),
})

# Who ever engages with deals, and how much (heavy-tailed value weight)
base_gate = {"Referral": 0.78, "Partner": 0.62, "Community": 0.58, "Search": 0.42, "Social": 0.30}
gate_p = np.array([base_gate[c] for c in channel]) * np.where(role == "Client", 1.0, 0.9)
gate_p = np.clip(gate_p * np.where(profile_done, 1.1, 0.85), 0.05, 0.95)
engaged = rng.random(N_USERS) < gate_p
value_mult = {"Referral": 1.3, "Partner": 1.2, "Community": 1.0, "Search": 0.9, "Social": 0.7}
w = rng.lognormal(0, 1.1, N_USERS) * np.array([value_mult[c] for c in channel])
w = np.where(engaged, w, 0.0)

# ======================================================================
# DEALS (22 columns)
# ======================================================================
client_idx = np.where((role == "Client") & engaged)[0]
free_idx = np.where((role == "Freelancer") & engaged)[0]
lam = w[client_idx] / w[client_idx].sum() * TARGET_DEALS
n_client_deals = rng.poisson(lam)

pending = []                                    # (creation time, client position)
for ci, k in zip(client_idx, n_client_deals):
    gap_days = rng.lognormal(np.log(14), 0.5)   # this client's typical days between deals
    t = signup_ts[ci] + hours(rng.exponential(5 * 24))
    for _ in range(k):
        if t > PILOT_END:
            break
        pending.append((t, ci))
        t = t + hours(rng.exponential(gap_days * 24))
pending.sort(key=lambda x: x[0])

free_signup = signup_ts[free_idx].to_numpy()
free_w = w[free_idx]
kyc_arr = users["kyc_level"].to_numpy()
CATS = ["Writing", "Design", "Software", "Marketing", "Translation", "Video", "Other"]

rows = []
for created, ci in pending:
    mask = free_signup <= created.to_datetime64()
    if not mask.any():
        continue
    p = free_w[mask] / free_w[mask].sum()
    fi = free_idx[mask][rng.choice(mask.sum(), p=p)]

    amount = int(max(500, round(float(np.clip(np.exp(rng.normal(np.log(5000), 1.1)), 500, 250000)) / 50) * 50))
    platform_fee = max(50, int(round(0.015 * amount)))
    network_fee = int(np.clip(rng.normal(35, 8), 15, 80))
    deadline = int(rng.choice([3, 7, 14], p=[.30, .50, .20]))
    timelock = deadline + 7
    reminder = bool(rng.random() < 0.5)

    p_fund = float(np.clip(0.88 - 0.06 * np.log10(amount / 1000), 0.6, 0.9))
    if kyc_arr[ci] == "Basic":
        p_fund *= 0.92

    funded_at = accepted_at = delivered_at = approved_at = released_at = None
    outcome, outcome_at = "Cancelled", created + pd.Timedelta(days=7)
    expiry = None
    if rng.random() < p_fund:
        funded_at = created + hours(rng.lognormal(np.log(6), 1.2))
        expiry = funded_at + pd.Timedelta(days=timelock)
        outcome, outcome_at = "Refunded", expiry
        if rng.random() < 0.90:
            accepted_at = funded_at + hours(rng.lognormal(np.log(10), 1.0))
            if rng.random() < 0.88:
                delivered_at = accepted_at + hours(max(2, deadline * 24 * rng.beta(2, 2) * 1.15))
                if rng.random() < (0.97 if reminder else 0.90):
                    approved_at = delivered_at + hours(rng.lognormal(np.log(34 if reminder else 60), 0.9))
                    released_at = approved_at + hours(rng.lognormal(np.log(0.5), 0.6))
                    if released_at <= expiry:
                        outcome, outcome_at = "Released", released_at
        if outcome == "Refunded":               # the timelock fired first: later steps never happened
            accepted_at = accepted_at if accepted_at is not None and accepted_at <= expiry else None
            delivered_at = delivered_at if delivered_at is not None and delivered_at <= expiry else None
            approved_at = released_at = None

    cut = lambda x: x if (x is not None and x <= SNAPSHOT) else None     # snapshot truncation
    funded_at, accepted_at, delivered_at, approved_at, released_at = map(
        cut, (funded_at, accepted_at, delivered_at, approved_at, released_at))
    if outcome_at > SNAPSHOT:
        outcome, outcome_at = "Open", None
    refunded_at = outcome_at if outcome == "Refunded" else None

    stage = "Created"
    for name, v in [("Funded", funded_at), ("Accepted", accepted_at),
                    ("Delivered", delivered_at), ("Approved", approved_at)]:
        if v is not None:
            stage = name

    rows.append({
        "client_id": uid[ci], "freelancer_id": uid[fi], "created_at": created,
        "category": str(rng.choice(CATS, p=[.22, .18, .20, .12, .10, .10, .08])),
        "amount_kes": amount, "platform_fee_kes": platform_fee, "network_fee_kes": network_fee,
        "fee_payer": str(rng.choice(["Client", "Freelancer", "Split"], p=[.5, .2, .3])),
        "timelock_days": timelock, "deadline_days": deadline,
        "reminder_group": "Reminder" if reminder else "No reminder",
        "funded_at": funded_at, "accepted_at": accepted_at, "delivered_at": delivered_at,
        "approved_at": approved_at, "released_at": released_at, "refunded_at": refunded_at,
        "status": outcome, "stage_reached": stage,
        "client_rating": float(rng.choice([2, 3, 4, 5], p=[.05, .15, .35, .45])) if outcome == "Released" else np.nan,
        "dispute_flag": bool(delivered_at is not None and rng.random() < 0.025),
    })

deals = pd.DataFrame(rows).sort_values("created_at").reset_index(drop=True)
deals.insert(0, "deal_id", [f"D{i:05d}" for i in range(1, len(deals) + 1)])
for c in ["created_at", "funded_at", "accepted_at", "delivered_at", "approved_at", "released_at", "refunded_at"]:
    deals[c] = pd.to_datetime(deals[c])
assert len(deals) >= 1000, f"only {len(deals)} deals: raise TARGET_DEALS"

# ======================================================================
# DEAL EVENTS (10 columns), built from the clean deals
# ======================================================================
device_of = dict(zip(users["user_id"], users["device_type"]))
ev = []
for r in deals.itertuples(index=False):
    def add(typ, ts, actor, who, notif="n/a"):
        if pd.notna(ts):
            ev.append({"deal_id": r.deal_id, "event_type": typ, "event_time": ts, "actor_role": actor,
                       "actor_user_id": who, "hours_since_created": round((ts - r.created_at).total_seconds() / 3600, 2),
                       "platform": device_of.get(who, "System"), "notification_channel": notif,
                       "is_system_event": actor == "System"})
    add("Created", r.created_at, "Client", r.client_id)
    add("Funded", r.funded_at, "Client", r.client_id)
    add("Accepted", r.accepted_at, "Freelancer", r.freelancer_id)
    add("Delivered", r.delivered_at, "Freelancer", r.freelancer_id)
    if r.reminder_group == "Reminder" and pd.notna(r.delivered_at):
        remind_at = r.delivered_at + pd.Timedelta(hours=24)
        if remind_at <= SNAPSHOT and (pd.isna(r.approved_at) or r.approved_at > remind_at):
            add("Reminder_sent", remind_at, "System", "system", str(rng.choice(["SMS", "Push", "Email"])))
    add("Approved", r.approved_at, "Client", r.client_id)
    add("Released", r.released_at, "System", "system", "In-app")
    add("Refunded", r.refunded_at, "System", "system", "In-app")
    if r.status == "Cancelled":
        add("Cancelled", r.created_at + pd.Timedelta(days=7), "System", "system", "In-app")
events = pd.DataFrame(ev).sort_values("event_time").reset_index(drop=True)
events.insert(0, "event_id", [f"E{i:06d}" for i in range(1, len(events) + 1)])

# ======================================================================
# PLANTED DATA-QUALITY PROBLEMS (after events, so events stay truthful)
# ======================================================================
idx = rng.choice(N_USERS, 45, replace=False)
users.loc[idx[:22], "county"] = None
users.loc[idx[22:34], "county"] = users.loc[idx[22:34], "county"].str.lower()
users.loc[idx[34:], "county"] = users.loc[idx[34:], "county"] + " "
idx2 = rng.choice(N_USERS, 30, replace=False)
users.loc[idx2[:15], "acquisition_channel"] = users.loc[idx2[:15], "acquisition_channel"].str.lower()
users.loc[idx2[15:], "acquisition_channel"] = users.loc[idx2[15:], "acquisition_channel"].str.upper() + " "
users = pd.concat([users, users.sample(6, random_state=1)], ignore_index=True)

n = len(deals)
pick = rng.choice(n, 60, replace=False)
deals.loc[pick[:8], "client_id"] = [pseudo(900000 + i) for i in range(8)]          # not in users
deals.loc[pick[8:11], "amount_kes"] = 0
deals.loc[pick[11:14], "amount_kes"] = -deals.loc[pick[11:14], "amount_kes"]
deals.loc[pick[14:18], "amount_kes"] = deals.loc[pick[14:18], "amount_kes"] * 100   # typing error
deals.loc[pick[18:38], "category"] = None
deals.loc[pick[38:60], "category"] = deals.loc[pick[38:60], "category"].str.lower()
bad = rng.choice(deals.index[deals["status"] == "Released"], 10, replace=False)
deals.loc[bad, "approved_at"] = deals.loc[bad, "delivered_at"] - pd.Timedelta(hours=2)
deals.loc[bad, "released_at"] = deals.loc[bad, "approved_at"] + pd.Timedelta(minutes=30)
deals = pd.concat([deals, deals.sample(12, random_state=1)], ignore_index=True)

fmt = "%Y-%m-%d %H:%M:%S"
users.to_csv(OUT / "users.csv", index=False)
deals.to_csv(OUT / "deals.csv", index=False, date_format=fmt)
events.to_csv(OUT / "deal_events.csv", index=False, date_format=fmt)

for name, df in [("users", users), ("deals", deals), ("deal_events", events)]:
    print(f"{name:12} {df.shape[0]:>6,} rows x {df.shape[1]} columns")
print(deals["status"].value_counts().to_dict())