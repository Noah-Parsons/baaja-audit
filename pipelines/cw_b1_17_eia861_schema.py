"""CW-B1-17: does EIA-861 (as published in PUDL) identify data-centre load?

Pre-registration: preregistration/CW-B1-17.md
Usage: python cw_b1_17_eia861_schema.py <data_dir> <results_dir>
Downloads every core_eia861__ table from the pinned PUDL release into <data_dir>
(skipping files already present), then writes the search results to <results_dir>.
"""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

RELEASE = "v2026.11.0"
BUCKET = "https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop"
TERMS = ["data cent", "datacent", "data_cent", "computational", "crypto", "server",
         "hyperscal", "colocation", "bitcoin", "mining"]
RX = re.compile("|".join(re.escape(t) for t in TERMS), re.I)


def list_tables():
    url = f"{BUCKET}?list-type=2&prefix={RELEASE}/core_eia861__&max-keys=1000"
    xml = urllib.request.urlopen(url, timeout=60).read().decode()
    return sorted(k for k in re.findall(r"<Key>([^<]+)</Key>", xml) if k.endswith(".parquet"))


def fetch(key, data_dir):
    path = data_dir / Path(key).name
    if not path.exists():
        urllib.request.urlretrieve(f"{BUCKET}/{key}", path)
    return path


def main(data_dir, results_dir):
    data_dir, results_dir = Path(data_dir), Path(results_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    report = {"release": RELEASE, "terms": TERMS, "tables": [], "matches": [], "failed": []}
    for key in list_tables():
        name = Path(key).stem
        try:
            path = fetch(key, data_dir)
            df = pd.read_parquet(path)
        except Exception as e:  # recorded as inconclusive, per pre-registration
            report["failed"].append({"table": name, "error": str(e)})
            continue
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        report["tables"].append({"table": name, "rows": len(df), "columns": list(df.columns), "sha256": sha})
        for col in df.columns:
            if RX.search(col):
                report["matches"].append({"table": name, "where": "column name", "column": col, "value": col})
            s = df[col]
            if s.dtype == object or str(s.dtype) in ("string", "category"):
                vals = pd.Series(s.dropna().astype(str).unique())
                for v in vals[vals.str.contains(RX)]:
                    report["matches"].append({"table": name, "where": "value", "column": col, "value": v})
        if name == "core_eia861__yearly_sales":
            report["sales_customer_classes"] = sorted(map(str, df["customer_class"].dropna().unique()))
            report["sales_years"] = [int(df["report_date"].min().year), int(df["report_date"].max().year)]
    with open(results_dir / "cw_b1_17_results.json", "w") as f:
        json.dump(report, f, indent=1, default=str)
    print(f"tables read: {len(report['tables'])}; failed: {len(report['failed'])}; matches: {len(report['matches'])}")
    print("sales customer classes:", report.get("sales_customer_classes"), report.get("sales_years"))
    for m in report["matches"]:
        print(m)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
