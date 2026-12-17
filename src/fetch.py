"""Pull public SEC EDGAR data for the study.

1. Company lists by SIC code from EDGAR's company browse (atom output).
2. One submissions JSON per company from data.sec.gov (form, filing date, report date, filer category).

Polite client: generic User-Agent, about 5 requests per second, disk cache in data/raw/.
"""
import json
import pathlib
import re
import sys
import time

import requests

UA = "research-bot admin@example.com"
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
GROUPS = {
    "biotech_pharma": ["2834", "2835", "2836"],
    "software": ["7372"],
}

_s = requests.Session()
_s.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
_last = [0.0]


def get(url):
    wait = 0.2 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(4):
        try:
            r = _s.get(url, timeout=60)
            r.content  # force the full body so broken reads retry here
        except requests.RequestException:
            _last[0] = time.time()
            time.sleep(2 + 3 * attempt)
            continue
        _last[0] = time.time()
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 + 3 * attempt)
            continue
        return r
    return r


def list_sic(sic):
    """Every company EDGAR lists under one SIC code (state = any)."""
    out = RAW / f"sic_{sic}.json"
    if out.exists():
        return json.loads(out.read_text())
    rows, start = [], 0
    while True:
        url = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
               f"&SIC={sic}&owner=include&count=100&start={start}&output=atom")
        t = get(url).text
        found = re.findall(r"<company-info>(.*?)</company-info>", t, re.S)
        for blk in found:
            cik = re.search(r"<cik>(\d+)</cik>", blk).group(1)
            name = re.search(r"\s<name>([^<]*)</name>", re.sub(r"<formerly-names>.*?</formerly-names>", "", blk, flags=re.S))
            rows.append({"cik": cik, "name": name.group(1).strip() if name else "", "sic": sic})
        if len(found) < 100:
            break
        start += 100
    out.write_text(json.dumps(rows))
    return rows


def submissions(cik):
    out = RAW / "subs" / f"CIK{int(cik):010d}.json"
    if out.exists():
        return json.loads(out.read_text())
    r = get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
    if r.status_code != 200:
        return None
    d = r.json()
    recent = d.get("filings", {}).get("recent", {})
    keep = {
        "cik": cik,
        "category": d.get("category"),
        "sic": d.get("sic"),
        "fiscalYearEnd": d.get("fiscalYearEnd"),
        "form": recent.get("form", []),
        "filingDate": recent.get("filingDate", []),
        "reportDate": recent.get("reportDate", []),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(keep))
    return keep


def main():
    companies = []
    for group, sics in GROUPS.items():
        for sic in sics:
            for row in list_sic(sic):
                row["group"] = group
                companies.append(row)
    (RAW / "companies.json").write_text(json.dumps(companies))
    print(f"{len(companies)} companies listed", file=sys.stderr)
    for i, c in enumerate(companies):
        submissions(c["cik"])
        if i % 200 == 0:
            print(f"  {i}/{len(companies)}", file=sys.stderr)


if __name__ == "__main__":
    main()
