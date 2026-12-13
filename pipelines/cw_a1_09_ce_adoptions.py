"""CW-A1-09: baseline use of NEPA s. 109 categorical-exclusion adoption, 2023-06-03 to 2026-12-02.

Pre-registration: preregistration/CW-A1-09.md (descriptive baseline)
Usage: python cw_a1_09_ce_adoptions.py <results_dir>
Standard library only.
"""
import collections
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://www.federalregister.gov/api/v1/documents.json"
START, END = "2023-06-03", "2026-12-02"
QUERIES = ['"adoption of categorical exclusion"', '"adopt categorical exclusion"',
           '"categorical exclusion" "section 109"']
FIELDS = ["document_number", "publication_date", "type", "title", "agencies", "html_url", "abstract"]
RULE = re.compile(r"(?=.*\badopt(s|ed|ion)?\b)(?=.*\bcategorical exclusions?\b)", re.I)


def fetch(term):
    docs, page = [], 1
    while True:
        params = [("conditions[term]", term), ("conditions[publication_date][gte]", START),
                  ("conditions[publication_date][lte]", END), ("per_page", "100"),
                  ("page", str(page)), ("order", "oldest")] + [("fields[]", f) for f in FIELDS]
        url = API + "?" + urllib.parse.urlencode(params)
        data = json.load(urllib.request.urlopen(url, timeout=60))
        docs.extend(data.get("results", []))
        if not data.get("next_page_url"):
            return docs, data.get("count", len(docs))
        page += 1
        time.sleep(0.5)


def agency(doc):
    ags = [a.get("name") or a.get("raw_name") for a in doc.get("agencies") or []]
    ags = [a for a in ags if a]
    return ags[-1] if ags else "(none listed)"


def main(results_dir):
    out = Path(results_dir)
    out.mkdir(parents=True, exist_ok=True)
    found, counts = {}, {}
    for q in QUERIES:
        docs, n = fetch(q)
        counts[q] = n
        for d in docs:
            found[d["document_number"]] = d
    rows = []
    for d in sorted(found.values(), key=lambda d: d["publication_date"]):
        rows.append({"document_number": d["document_number"], "publication_date": d["publication_date"],
                     "type": d["type"], "agency": agency(d), "title": d["title"],
                     "adoption_notice": "yes" if RULE.search(d["title"] or "") else "no",
                     "url": d["html_url"]})
    with open(out / "cw_a1_09_documents.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    adopt = [r for r in rows if r["adoption_notice"] == "yes"]
    by_year = collections.Counter(r["publication_date"][:4] for r in adopt)
    by_agency = collections.Counter(r["agency"] for r in adopt)
    summary = {"window": [START, END], "query_counts": counts, "documents_found": len(rows),
               "adoption_notices": len(adopt), "by_year": dict(sorted(by_year.items())),
               "distinct_adopting_agencies": len(by_agency), "by_agency": dict(by_agency.most_common()),
               "retrieved": time.strftime("%Y-%m-%d")}
    with open(out / "cw_a1_09_results.json", "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
