# biotech-close-clock

How close to the SEC deadline do public biotech and pharma companies file their 10-Qs and 10-Ks, and how often do they file a late notice (NT 10-Q or NT 10-K)? This repo measures it from public EDGAR data for every filing from January 1, 2025 to December 16, 2026, split by filer size, with software companies as a comparison group.

## Why this, and who it's for

[Billow AI Labs](https://thebillow.ai/) (YC Summer 2026, San Francisco) is an AI-native accounting firm. Billow's agents and CPAs run bookkeeping, month-end close, AP, AR, and FP&A inside a client's existing stack (NetSuite, QuickBooks, Dynamics 365, and more). Its [biotech page](https://thebillow.ai/industries/biotech) focuses on clinical trial accruals and close for clinical-stage and public biotechs, and cites a $400M public biotech whose close went from 15 days to 2. Sources are the [YC company page](https://www.ycombinator.com/companies/billow-ai-labs) and [thebillow.ai](https://thebillow.ai/).

A slow close shows up in public data. A public company that closes late files its 10-Q late in the SEC window, or files an NT 10-Q asking for the 5 extra days. So the filing clock is a free, outside-in read on where close pain sits.

## Results

<!-- headline-start -->
- I looked at 754 biotech and pharma companies (SIC 2834, 2835, and 2836) that filed 3,980 original 10-Qs in the window. <!-- check biotech_pharma|10-Q|all|companies=754 --> <!-- check biotech_pharma|10-Q|all|filings=3,980 -->
- Small filers are most of the market. Non-accelerated filers wrote 74.5% of biotech 10-Qs, compared with 44.7% in software. <!-- check biotech_pharma|10-Q|non_share|pct_of_10q_from_non_accelerated=74.5 --> <!-- check software|10-Q|non_share|pct_of_10q_from_non_accelerated=44.7 -->
- Small biotechs file at the wire. 36.8% of non-accelerated biotech 10-Qs landed in the last 2 business days before the deadline, and 19.4% on the deadline day itself. For large accelerated filers it was 14.0%. <!-- check biotech_pharma|10-Q|non|pct_filed_last_2_business_days=36.8 --> <!-- check biotech_pharma|10-Q|non|pct_filed_on_deadline_day=19.4 --> <!-- check biotech_pharma|10-Q|large|pct_filed_last_2_business_days=14.0 -->
- Late notices are almost only a small-filer event. Non-accelerated biotechs filed 5.4 NT 10-Qs per 100 10-Qs, against 0.4 for large accelerated filers. On 10-Ks the gap is 11.4 against 1.1. <!-- check biotech_pharma|10-Q|non|nt_per_100_filings=5.4 --> <!-- check biotech_pharma|10-Q|large|nt_per_100_filings=0.4 --> <!-- check biotech_pharma|10-K|non|nt_per_100_filings=11.4 --> <!-- check biotech_pharma|10-K|large|nt_per_100_filings=1.1 -->
- 11.9% of the biotech companies filed at least one NT 10-Q in two years. <!-- check biotech_pharma|10-Q|all|pct_companies_with_any_nt=11.9 -->
- Software small filers look the same or worse, with 45.8% of their 10-Qs in the last 2 business days. <!-- check software|10-Q|non|pct_filed_last_2_business_days=45.8 -->
<!-- headline-end -->

What it means. Size predicts deadline pressure far better than industry does. Software small filers look the same or worse, so biotech is not uniquely slow. The difference is that three quarters of biotech's public filers are small, so the slow-close segment is most of the biotech market. That is the clinical-stage company with a one or two person finance team and a CRO accrual to estimate every quarter. Full table in `results/by_category.csv`.

## How it works

1. `src/fetch.py` lists every company EDGAR files under SIC 2834, 2835, 2836 (biotech and pharma) and 7372 (software), then pulls each company's submissions JSON from `data.sec.gov`. That is 4,364 companies, most of them inactive shells with no filings in the window. Polite client, generic User-Agent, about 5 requests per second, cached to `data/raw/` (not committed).
2. `src/analyze.py` keeps original 10-Q and 10-K filings (no amendments) and NT notices filed in the window. For each filing it computes the statutory deadline from the period end and the filer's category (10-Q is 40 days for large accelerated and accelerated filers and 45 for others. 10-K is 60, 75, and 90). Weekends and federal holidays roll the deadline forward. It then counts business days of slack at filing.
3. Output is aggregates only, in `results/summary.json` and `results/by_category.csv`. No per-company list is published.

## Run it

```
pip install -r requirements.txt
python3 src/fetch.py      # about 25 minutes the first time, cached after
python3 src/analyze.py
python3 -m pytest -q      # unit tests plus a check that every README headline number equals results/summary.json
```

## Limits

- Filer category is today's category from EDGAR, applied to all filings in the window. A company that changed status mid-window gets the wrong deadline for some filings.
- SIC codes are self-reported and include some shells and SPACs under 2834 and 2836.
- "After deadline" counts filings past the base deadline, including companies that filed an NT notice and then filed inside the 5-day extension.
- Filing late in the window is not the same as a slow close. Some companies close fast and still file on the last day by choice. The NT rate is the cleaner signal.
- The comparison group is one SIC code (7372), not every industry.

## Data

All data is public SEC EDGAR data (U.S. government work, free to reuse). See the [EDGAR fair access policy](https://www.sec.gov/os/accessing-edgar-data).
