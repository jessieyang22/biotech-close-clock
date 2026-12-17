import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import analyze as a  # noqa: E402


def test_filer_tier():
    assert a.filer_tier("Large accelerated filer") == "large"
    assert a.filer_tier("Accelerated filer<br>Smaller reporting company") == "accel"
    assert a.filer_tier("Non-accelerated filer<br>Smaller reporting company") == "non"
    assert a.filer_tier(None) == "non"


def test_deadline_rolls_weekend_and_holiday():
    # Q3 2025 10-Q, non-accelerated: Sep 30 + 45 = Nov 14 2025 (Friday)
    assert a.deadline("10-Q", dt.date(2025, 9, 30), "non") == dt.date(2025, 11, 14)
    # Q1 2026, large: Mar 31 + 40 = May 10 2026 (Sunday) -> May 11
    assert a.deadline("10-Q", dt.date(2026, 3, 31), "large") == dt.date(2026, 5, 11)
    # FY2025 10-K, non-accelerated: Dec 31 + 90 = Mar 31 2026 (Tuesday)
    assert a.deadline("10-K", dt.date(2025, 12, 31), "non") == dt.date(2026, 3, 31)


def test_business_days_between():
    fri = dt.date(2025, 11, 14)
    assert a.business_days_between(fri, fri) == 0
    assert a.business_days_between(dt.date(2025, 11, 13), fri) == 1
    assert a.business_days_between(dt.date(2025, 11, 7), fri) == 4  # Nov 11 Veterans Day is skipped
    assert a.business_days_between(dt.date(2025, 11, 17), fri) == -1


def test_analyze_synthetic():
    sub = {"cik": "1", "group": "g", "category": "Non-accelerated filer",
           "form": ["10-Q", "10-Q", "NT 10-Q", "8-K"],
           "filingDate": ["2025-11-14", "2025-08-01", "2025-11-14", "2025-11-14"],
           "reportDate": ["2025-09-30", "2025-06-30", "2025-09-30", ""]}
    stats, nt, comp = a.analyze([sub])
    rows = {(r["group"], r["form"], r["tier"]): r for r in a.summarize(stats, nt, comp)}
    r = rows[("g", "10-Q", "all")]
    assert r["filings"] == 2 and r["nt_notices"] == 1
    assert r["pct_filed_on_deadline_day"] == 50.0
    assert r["median_days_after_period_end"] == (45 + 32) / 2


def test_readme_numbers_match_results():
    """Every number in the README headline block must equal results/summary.json."""
    summary = json.loads((ROOT / "results" / "summary.json").read_text())["rows"]
    readme = (ROOT / "README.md").read_text()
    block = readme.split("<!-- headline-start -->")[1].split("<!-- headline-end -->")[0]
    checks = re.findall(r"<!-- check ([^=]+)=([\d.,]+) -->", block)
    assert len(checks) >= 6, "too few checked numbers in README headline block"
    visible = re.sub(r"<!--.*?-->", "", block)
    for key, val in checks:
        row_key, field = key.rsplit("|", 1)
        assert float(summary[row_key][field]) == float(val.replace(",", "")), (key, val, summary[row_key][field])
        assert val in visible, f"{val} ({key}) not shown in README text"
