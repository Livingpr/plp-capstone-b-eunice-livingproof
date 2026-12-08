# TrustLock Escrow Pilot Review (Capstone, Track B: Fintech and Mobile Money)

## Business problem
TrustLock is a Nairobi fintech building a Bitcoin-based escrow platform for freelancers and clients. After a six-month test-network pilot, the founders need evidence on activation, funnel drop-off, payment speed, retention and fees before deciding where to spend limited money and engineering time. **The data is simulated.**

## Key findings
- **24.9%** of users activate within 14 days. Referral is the best channel (36.1%) and Social the weakest (11.1%).
- The largest funnel drop is **Created to Funded** (21.7% of deals lost).
- The delivery reminder lifts the share paid within 48 hours by **22.5 points** (95% CI 16.3 to 28.7, p = 6.1e-12).
- The top 10% of users produce **41.7%** of released value.
- Fees take **7.25%** of small deals against **1.58%** of large ones.

See [reports/executive_summary.md](reports/executive_summary.md) for the recommendations and estimated KES impact.

## Tools
Python (pandas, NumPy, SciPy, Matplotlib, seaborn, openpyxl), SQLite and SQL, Jupyter, Looker Studio, Git and GitHub.

## Repository structure
    data/        README.md (source, ethics), generate_data.py, raw/*.csv
    docs/        project_brief.md
    src/         cleaning.py, metrics.py
    notebooks/   01_cleaning, 02_eda, 03_analysis
    sql/         queries.sql
    outputs/     key_numbers.json
    reports/     executive_summary.md, dashboard.png, slides.pdf, stakeholder_summary.xlsx, figures/

## How to run
    pip install -r requirements.txt
    python data/generate_data.py          # optional: regenerates data/raw
    cd notebooks
    jupyter nbconvert --to notebook --execute --inplace 01_cleaning.ipynb
    jupyter nbconvert --to notebook --execute --inplace 02_eda.ipynb
    jupyter nbconvert --to notebook --execute --inplace 03_analysis.ipynb

Run the notebooks in order. Notebook 01 builds `data/trustlock.db`.

## Dashboard
[Live Looker Studio dashboard](DASHBOARD_LINK) | screenshot: `reports/dashboard.png`

## Privacy
All data is simulated. User IDs are salted hashes, and no names, phone numbers or wallet addresses exist. See `data/README.md`.

## Author
EUNICE LIVINGPROOF | Cohort 1MILDEVS | GitHub: [Livingpr](https://github.com/Livingpr)