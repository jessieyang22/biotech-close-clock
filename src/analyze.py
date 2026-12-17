"""Close-clock study: how close to the SEC deadline do biotech/pharma companies file,
and how often do they file a late notice (NT 10-Q / NT 10-K)?

Reads data/raw/ (written by fetch.py), writes results/summary.json and results/by_category.csv.
Only aggregates are written. No per-company output.
"""
import csv
import datetime as dt
import json
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RES = ROOT / "results"

WINDOW = (dt.date(2025, 1, 1), dt.date(2026, 12, 16))

# Federal holidays 2025-2027 when EDGAR is closed (deadline rolls to next business day).
HOLIDAYS = {dt.date.fromisoformat(d) for d in [
    "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-05-26", "2025-06-19",
    "2025-07-04", "2025-09-01", "2025-10-13", "2025-11-11", "2025-11-27", "2025-12-25",
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03",
    "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15",
]}

# Statutory days after period end (Form 10-Q General Instruction A, Form 10-K General Instruction A).
DAYS = {
    "10-Q": {"large": 40, "accel": 40, "non": 45},
    "10-K": {"large": 60, "accel": 75, "non": 90},
}


def filer_tier(category):
    c = (category or "").lower()
    if "large accelerated" in c:
        return "large"
    if "accelerated" in c and "non-accelerated" not in c:
        return "accel"
    return "non"


def roll(d):
    while d.weekday() >= 5 or d in HOLIDAYS:
        d += dt.timedelta(days=1)
    return d


def deadline(form, period_end, tier):
    return roll(period_end + dt.timedelta(days=DAYS[form][tier]))


def business_days_between(a, b):
    """Business days from a (exclusive) to b (inclusive), negative if b < a."""
    if a == b:
        return 0
    sign = 1 if b > a else -1
    lo, hi = (a, b) if b > a else (b, a)
    n, d = 0, lo
    while d < hi:
        d += dt.timedelta(days=1)
        if d.weekday() < 5 and d not in HOLIDAYS:
            n += 1
    return sign * n


def load():
    companies = json.loads((RAW / "companies.json").read_text())
    seen, out = set(), []
    for c in companies:
        if c["cik"] in seen:
            continue
        seen.add(c["cik"])
        p = RAW / "subs" / f"CIK{int(c['cik']):010d}.json"
        if p.exists():
            s = json.loads(p.read_text())
            s["group"] = c["group"]
            out.append(s)
    return out


def filings(sub):
    """Yield (form, filing_date, report_date) for original 10-Q/10-K and NT notices in the window."""
    for f, fd, rd in zip(sub["form"], sub["filingDate"], sub["reportDate"]):
        if f not in ("10-Q", "10-K", "NT 10-Q", "NT 10-K"):
            continue
        fd = dt.date.fromisoformat(fd)
        if not (WINDOW[0] <= fd <= WINDOW[1]):
            continue
        rd = dt.date.fromisoformat(rd) if rd else None
        yield f, fd, rd


def analyze(subs):
    stats = defaultdict(lambda: defaultdict(list))
    nt = defaultdict(int)
    companies = defaultdict(set)
    nt_companies = defaultdict(set)
    for s in subs:
        tier = filer_tier(s.get("category"))
        g = s["group"]
        for form, fd, rd in filings(s):
            if form.startswith("NT"):
                base = form[3:]
                nt[(g, base)] += 1
                nt[(g, base, tier)] += 1
                nt_companies[(g, base)].add(s["cik"])
                continue
            if rd is None:
                continue
            lag = (fd - rd).days
            if lag < 0 or lag > 400:
                continue
            dl = deadline(form, rd, tier)
            slack = business_days_between(fd, dl)  # business days left at filing; negative = after deadline
            for key in [(g, form), (g, form, tier)]:
                stats[key]["lag"].append(lag)
                stats[key]["slack"].append(slack)
            companies[(g, form)].add(s["cik"])
    companies["_nt"] = nt_companies
    return stats, nt, companies


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def summarize(stats, nt, companies):
    rows = []
    for key, v in sorted(stats.items(), key=lambda kv: kv[0]):
        lag, slack = v["lag"], v["slack"]
        n = len(lag)
        g, form = key[0], key[1]
        tier = key[2] if len(key) == 3 else "all"
        nt_n = nt[(g, form, tier)] if tier != "all" else nt[(g, form)]
        rows.append({
            "group": g, "form": form, "tier": tier, "filings": n,
            "companies": len(companies[(g, form)]) if tier == "all" else None,
            "median_days_after_period_end": median(lag),
            "pct_filed_last_2_business_days": round(100 * sum(1 for x in slack if 0 <= x <= 1) / n, 1),
            "pct_filed_on_deadline_day": round(100 * sum(1 for x in slack if x == 0) / n, 1),
            "pct_filed_after_deadline": round(100 * sum(1 for x in slack if x < 0) / n, 1),
            "nt_notices": nt_n,
            "nt_per_100_filings": round(100 * nt_n / n, 1),
            "pct_companies_with_any_nt": (round(100 * len(companies["_nt"][(g, form)] & companies[(g, form)])
                                          / len(companies[(g, form)]), 1) if tier == "all" else None),
        })
    return rows


def main():
    subs = load()
    stats, nt, companies = analyze(subs)
    rows = summarize(stats, nt, companies)
    RES.mkdir(exist_ok=True)
    with open(RES / "by_category.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    head = {f"{r['group']}|{r['form']}|{r['tier']}": r for r in rows}
    for g in ("biotech_pharma", "software"):
        non, tot = head[f"{g}|10-Q|non"]["filings"], head[f"{g}|10-Q|all"]["filings"]
        head[f"{g}|10-Q|non_share"] = {"pct_of_10q_from_non_accelerated": round(100 * non / tot, 1)}
    summary = {
        "window": [str(WINDOW[0]), str(WINDOW[1])],
        "companies_with_submissions": len(subs),
        "rows": head,
    }
    (RES / "summary.json").write_text(json.dumps(summary, indent=1))
    for r in rows:
        if r["tier"] == "all" or r["group"] == "biotech_pharma":
            print(r)


if __name__ == "__main__":
    main()
