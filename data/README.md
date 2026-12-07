# Data

## Source, licence and date accessed
- **Source:** simulated TrustLock escrow pilot data, created by `generate_data.py` (seed 2026). **The data is synthetic.** No real users, money, phone numbers or wallet addresses exist in it.
- **Licence:** MIT, as part of this repository. There are no third-party data licences.
- **Date generated:** 2026-12-08 (the snapshot date inside the story is 1 December 2026).
- **Regenerate:** `python data/generate_data.py` rewrites `data/raw/*.csv` identically.

## Tables and grain
| Table | Grain (one row is...) | Rows | Columns | Key |
|---|---|---|---|---|
| `users` | one pilot user | about 2,000 | 16 | `user_id` (salted hash) |
| `deals` | one escrow deal | about 2,000 | 22 | `deal_id`; `client_id` and `freelancer_id` reference `users.user_id` |
| `deal_events` | one event in a deal's life | about 9,000 | 10 | `event_id`; `deal_id` references `deals.deal_id` |

Main fields used: `signup_date`, `role`, `acquisition_channel`, `county` (users); `created_at`, `funded_at`, `accepted_at`, `delivered_at`, `approved_at`, `released_at`, `refunded_at`, `status`, `amount_kes`, `platform_fee_kes`, `network_fee_kes`, `fee_payer`, `reminder_group` (deals); `event_type`, `event_time` (events).

## Ethics and Privacy Statement
**Applicable law:** the Kenya Data Protection Act, 2019. The data is simulated, but I handled it as if it were real.

**Personal or sensitive fields that would exist in a real pilot:** names, phone numbers, email addresses, wallet addresses, ID numbers (KYC), county, age band, device and the full transaction history of each person. Financial behaviour is especially revealing.

**What was removed or pseudonymised:**
- Names, phone numbers, emails, wallet addresses and ID numbers are **not collected** (data minimisation).
- `user_id` is a salted SHA-256 hash, shortened to 10 characters. In a real project the salt would be kept secret and out of the repository. Here it is synthetic, so it appears in the generator.
- Only coarse attributes are kept: county, age band and device type.

**How published outputs avoid identifying individuals:**
- Reports, charts, the dashboard and the Excel file show aggregates only. No `user_id` appears in them.
- Groups with fewer than 5 users are not reported on their own.
- No wallet address or contact detail exists anywhere in the repository.

**Purpose and retention:** the data is used only for this pilot review.