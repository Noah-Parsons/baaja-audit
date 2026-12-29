"""CW-A1-07x (exploratory, NOT pre-registered): recover missing scoping closing dates from notice text.

The pre-registered test (cw_a1_07_scoping_periods.py) was inconclusive because 46.9% of notices have
no `comments_close_on` in the Federal Register API. This script asks whether the result changes when
closing dates are read from the notices' own text. It was written after the pre-registered result was
known, so its findings are exploratory and are reported as such.

Steps:
  1. Read results/cw_a1_07_notices.csv (output of the pre-registered pipeline).
  2. Drop notices whose title marks them as not opening a new scoping period (withdrawals,
     rescissions, cancellations, terminations, notices of availability, extensions, reopenings).
  3. For notices with no API closing date, download the text from GovInfo and extract the
     deadline: a date in a comment/scoping sentence (DATES section preferred), else a stated
     "N-day scoping/comment period".
  4. Validate the extractor against notices that DO have an API closing date: a 60-notice tuning
     sample (seed 20261219, used while writing the rules) and a 60-notice holdout (seed 7, scored
     once, rules not changed afterwards).

Usage: python cw_a1_07x_recovered_dates.py <results_dir> <cache_dir>
Standard library only. The cache directory (e.g. data/cw_a1_07_text) is not committed.
"""
import collections
import csv
import datetime as dt
import html as htmllib
import json
import random
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import re
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b({MONTHS})\.?\s+(\d{{1,2}}),?\s+(\d{{4}})")
CUE = re.compile(r"comment|scoping", re.I)
DEADLINE = re.compile(r"on or before|no later than|received by|receive[sd]? (them )?(by|on)|postmarked by|\bby\b|close[sd]?|deadline|until|through|ends? on|end of", re.I)
NDAYS = re.compile(r"(\d{1,3}|thirty|forty-five|sixty|forty|ninety|fifteen)[- ]day (public )?(scoping|comment)( and comment)? period|(scoping|comment) period (of|lasting|will last|for) (\d{1,3}|thirty|forty-five|sixty|forty|ninety|fifteen) (calendar )?days", re.I)
WORDS = {"fifteen":15,"thirty":30,"forty":40,"forty-five":45,"sixty":60,"ninety":90}
EXCLUDE_TITLE = re.compile(r"withdraw|rescind|rescission|cancel|terminat|notice of availability|extension of|reopen", re.I)

def sentences(text):
    text = re.sub(r"\[\[Page \d+\]\]", " ", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\b([ap])\.m\.", r"\1m", text)
    return re.split(r"(?<=[.;])\s+(?=[A-Z])", text)

def extract(text, pub):
    pub = dt.date.fromisoformat(pub)
    cands, cands_src = [], []
    for s in sentences(text):
        if not CUE.search(s) or not DEADLINE.search(s):
            continue
        if re.search(r"meeting|hearing|session|open house", s, re.I) and not re.search(r"comments? (must|should|will|are|received)", s, re.I):
            continue
        for m in DATE.finditer(s):
            try:
                d = dt.date(int(m.group(3)), dt.datetime.strptime(m.group(1), "%B").month, int(m.group(2)))
            except ValueError:
                continue
            if 5 <= (d - pub).days <= 200:
                cands.append(d)
                cands_src.append((d, s))
    dated = [d for d, s in cands_src if "DATES:" in s]
    if dated:
        cands = dated
    if cands:
        pick = max(cands) if re.search(r"\bextend", text, re.I) else min(cands)
        return (pick - pub).days, "date"
    for s in sentences(text):
        m = NDAYS.search(s)
        if m:
            tok = (m.group(1) or m.group(7)).lower()
            n = WORDS.get(tok) or int(tok)
            if 5 <= n <= 200:
                return n, "day_count"
    return None, None


BANDS = [("under 30", None, 29), ("30-44", 30, 44), ("45-60", 45, 60), ("61-75", 61, 75),
         ("over 75", 76, None)]


def band(days):
    for name, lo, hi in BANDS:
        if (lo is None or days >= lo) and (hi is None or days <= hi):
            return name


def shares(periods):
    n = len(periods)
    c = collections.Counter(band(p) for p in periods)
    return {"n": n, **{b: round(c[b] / n, 4) if n else None for b, _, _ in BANDS},
            "median": statistics.median(periods) if n else None}


def get_text(row, cache):
    path = cache / f"{row['document_number']}.htm"
    if not path.exists():
        url = (f"https://www.govinfo.gov/content/pkg/FR-{row['publication_date']}/html/"
               f"{row['document_number']}.htm")
        for attempt in range(4):
            try:
                data = urllib.request.urlopen(url, timeout=60).read()
                path.write_bytes(data)
                break
            except Exception:
                if attempt == 3:
                    return None
                time.sleep(5 * (attempt + 1))
        time.sleep(0.3)
    raw = path.read_text(errors="replace")
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", raw))


def score(sample, cache):
    exact = same_band = none = 0
    errors = []
    for r in sample:
        got, how = extract(get_text(r, cache) or "", r["publication_date"])
        true = int(r["period_days"])
        if got is None:
            none += 1
            errors.append({"document_number": r["document_number"], "api": true, "extracted": None})
            continue
        exact += got == true
        same_band += band(got) == band(true)
        if got != true:
            errors.append({"document_number": r["document_number"], "api": true, "extracted": got,
                           "method": how})
    return {"n": len(sample), "exact": exact, "same_band": same_band, "not_extracted": none,
            "errors": errors}


def main(results_dir, cache_dir):
    out, cache = Path(results_dir), Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(out / "cw_a1_07_notices.csv", encoding="utf-8")))

    dated_all = [r for r in rows if r["period_days"]]
    rng = random.Random(20261219)
    tuning = rng.sample(dated_all, 60)
    tuned = {r["document_number"] for r in tuning}
    holdout = random.Random(7).sample([r for r in dated_all if r["document_number"] not in tuned], 60)
    validation = {"tuning_sample": score(tuning, cache), "holdout_sample": score(holdout, cache)}

    primary = [r for r in rows if r["supplemental"] == "no"]
    excluded = [r for r in primary if EXCLUDE_TITLE.search(r["title"])]
    keep = [r for r in primary if not EXCLUDE_TITLE.search(r["title"])]
    out_rows, sources = [], collections.Counter()
    for r in keep:
        if r["period_days"]:
            days, src = int(r["period_days"]), "api"
        else:
            text = get_text(r, cache)
            days, how = extract(text, r["publication_date"]) if text else (None, None)
            src = f"text_{how}" if days is not None else "none"
        sources[src] += 1
        out_rows.append({**{k: r[k] for k in ("document_number", "publication_date", "agency", "title")},
                         "period_days": "" if days is None else days,
                         "band": "" if days is None else band(days), "source": src})
    with open(out / "cw_a1_07x_notices.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    periods = [r["period_days"] for r in out_rows if r["period_days"] != ""]
    api_only = [r["period_days"] for r in out_rows if r["source"] == "api"]
    recovered = [r["period_days"] for r in out_rows if r["source"].startswith("text")]
    by_year = {}
    for y in sorted({r["publication_date"][:4] for r in out_rows}):
        ry = [r["period_days"] for r in out_rows if r["publication_date"][:4] == y and r["period_days"] != ""]
        by_year[y] = shares(ry)
    by_agency = {}
    for a, n in collections.Counter(r["agency"] for r in out_rows).most_common(15):
        ra = [r["period_days"] for r in out_rows if r["agency"] == a and r["period_days"] != ""]
        by_agency[a] = {"notices": n, **shares(ra)}
    missing = sum(1 for r in out_rows if r["period_days"] == "")
    summary = {
        "status": "exploratory, not pre-registered",
        "retrieved": time.strftime("%Y-%m-%d"),
        "primary_notices": len(primary),
        "excluded_by_title": len(excluded),
        "kept": len(out_rows),
        "sources": dict(sources),
        "still_missing": missing,
        "share_still_missing": round(missing / len(out_rows), 4),
        "all_with_period": shares(periods),
        "api_dates_only": shares(api_only),
        "recovered_only": shares(recovered),
        "validation": validation,
        "by_year": by_year,
        "by_agency_top15": by_agency,
    }
    with open(out / "cw_a1_07x_results.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("by_year", "by_agency_top15")},
                     indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
