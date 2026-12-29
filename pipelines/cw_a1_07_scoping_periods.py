"""CW-A1-07: scoping comment periods after notices of intent to prepare an EIS, 2016-01-01 to 2026-12-02.

Pre-registration: preregistration/CW-A1-07.md
Usage: python cw_a1_07_scoping_periods.py <results_dir>
Standard library only.

Retrieval: Federal Register API full-text search for "notice of intent" "environmental impact
statement", type NOTICE, one query per calendar year. The pre-registered title rule is then
applied: the title must contain both phrases (case-insensitive).
"""
import collections
import csv
import datetime as dt
import json
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://www.federalregister.gov/api/v1/documents.json"
START, END = "2016-01-01", "2026-12-02"
TERM = '"notice of intent" "environmental impact statement"'
FIELDS = ["document_number", "publication_date", "comments_close_on", "type", "title",
          "agencies", "html_url"]
NOI = re.compile(r"notice of intent", re.I)
EIS = re.compile(r"environmental impact statement", re.I)
SUPP = re.compile(r"\bsupplement(al)?\b", re.I)
BANDS = [("under 30", None, 29), ("30-44", 30, 44), ("45-60", 45, 60), ("61-75", 61, 75),
         ("over 75", 76, None)]


def fetch_year(year):
    lo = max(f"{year}-01-01", START)
    hi = min(f"{year}-12-31", END)
    docs, page = [], 1
    while True:
        params = [("conditions[term]", TERM), ("conditions[type][]", "NOTICE"),
                  ("conditions[publication_date][gte]", lo),
                  ("conditions[publication_date][lte]", hi), ("per_page", "100"),
                  ("page", str(page)), ("order", "oldest")] + [("fields[]", f) for f in FIELDS]
        url = API + "?" + urllib.parse.urlencode(params)
        for attempt in range(4):
            try:
                data = json.load(urllib.request.urlopen(url, timeout=60))
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
        docs.extend(data.get("results", []))
        if not data.get("next_page_url"):
            return docs, data.get("count", len(docs))
        page += 1
        time.sleep(0.5)


def agency(doc):
    ags = [a.get("name") or a.get("raw_name") for a in doc.get("agencies") or []]
    ags = [a for a in ags if a]
    return ags[-1] if ags else "(none listed)"


def band(days):
    for name, lo, hi in BANDS:
        if (lo is None or days >= lo) and (hi is None or days <= hi):
            return name
    raise ValueError(days)


def shares(periods):
    n = len(periods)
    c = collections.Counter(band(p) for p in periods)
    return {"n": n, **{b: round(c[b] / n, 4) if n else None for b, _, _ in BANDS},
            "median": statistics.median(periods) if n else None}


def verdict(share_45_60, share_missing):
    if share_missing > 0.40:
        return "inconclusive (more than 40% lack a closing date)"
    if share_45_60 >= 0.90:
        return "counts against the claim"
    if share_45_60 < 0.75:
        return "counts for the claim"
    return "inconclusive (45-60 share between 75% and 90%)"


def main(results_dir):
    out = Path(results_dir)
    out.mkdir(parents=True, exist_ok=True)
    found, year_counts = {}, {}
    for year in range(int(START[:4]), int(END[:4]) + 1):
        docs, n = fetch_year(year)
        year_counts[year] = {"api_count": n, "retrieved": len(docs)}
        for d in docs:
            found[d["document_number"]] = d

    rows = []
    for d in sorted(found.values(), key=lambda d: (d["publication_date"], d["document_number"])):
        title = d.get("title") or ""
        if not (NOI.search(title) and EIS.search(title)):
            continue
        close = d.get("comments_close_on")
        days = None
        if close:
            days = (dt.date.fromisoformat(close) - dt.date.fromisoformat(d["publication_date"])).days
        rows.append({"document_number": d["document_number"], "publication_date": d["publication_date"],
                     "comments_close_on": close or "", "period_days": "" if days is None else days,
                     "band": "" if days is None else band(days),
                     "supplemental": "yes" if SUPP.search(title) else "no",
                     "agency": agency(d), "title": title, "url": d.get("html_url", "")})

    with open(out / "cw_a1_07_notices.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    def group(rs):
        return [r["period_days"] for r in rs if r["period_days"] != ""]

    primary = [r for r in rows if r["supplemental"] == "no"]
    supp = [r for r in rows if r["supplemental"] == "yes"]
    p_periods = group(primary)
    missing = sum(1 for r in primary if r["period_days"] == "")
    share_missing = missing / len(primary)
    p = shares(p_periods)

    by_year = {}
    for y in sorted({r["publication_date"][:4] for r in primary}):
        ry = [r for r in primary if r["publication_date"][:4] == y]
        by_year[y] = {**shares(group(ry)), "notices": len(ry),
                      "no_closing_date": sum(1 for r in ry if r["period_days"] == "")}
    agencies = collections.Counter(r["agency"] for r in primary)
    by_agency = {}
    for a, n in agencies.most_common():
        ra = [r for r in primary if r["agency"] == a]
        by_agency[a] = {**shares(group(ra)), "notices": n,
                        "no_closing_date": sum(1 for r in ra if r["period_days"] == "")}

    summary = {
        "window": [START, END], "term": TERM, "retrieved": time.strftime("%Y-%m-%d"),
        "api_counts_by_year": year_counts,
        "term_matches": len(found),
        "title_rule_matches": len(rows),
        "primary": {"notices": len(primary), "with_closing_date": len(p_periods),
                    "no_closing_date": missing, "share_no_closing_date": round(share_missing, 4),
                    **p, "min": min(p_periods), "max": max(p_periods)},
        "supplemental": {"notices": len(supp), "no_closing_date": len(supp) - len(group(supp)),
                         **shares(group(supp))},
        "verdict": verdict(p["45-60"], share_missing),
        "by_year": by_year,
        "by_agency": by_agency,
    }
    with open(out / "cw_a1_07_results.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("by_agency",)}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
