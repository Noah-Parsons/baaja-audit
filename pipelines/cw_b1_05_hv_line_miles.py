"""CW-B1-05: has the addition of 345 kV+ line-miles by FERC Form 1 utilities slowed?

Pre-registration: preregistration/CW-B1-05.md
Usage: python cw_b1_05_hv_line_miles.py <data_dir> <results_dir>
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

RELEASE = "v2026.11.0"
TABLE = "out_ferc1__yearly_transmission_lines_sched422"
URL = f"https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/{RELEASE}/{TABLE}.parquet"
DECADES = [(1996, 2005), (2006, 2015), (2016, 2025)]


def series(df, years):
    stock = df.groupby("report_year")["transmission_line_length_miles"].sum().reindex(years)
    return stock, stock.diff()


def run(lines, kv, label, report):
    d = lines[lines["operating_voltage_kv"] >= kv]
    years = list(range(1994, 2026))
    raw_total = d.groupby("report_year")["transmission_line_length_miles"].apply(lambda s: s[s > 0].sum())
    bad = d[(d["transmission_line_length_miles"] > 1000)]
    bad_share = (bad.groupby("report_year")["transmission_line_length_miles"].sum()
                 / raw_total).fillna(0)
    d = d[(d["transmission_line_length_miles"] > 0) & (d["transmission_line_length_miles"] <= 1000)]
    reporters = d.groupby("utility_id_pudl")["report_year"].apply(set)
    panel_ids = [u for u, ys in reporters.items() if set(range(1996, 2026)) <= ys]
    out = {"kv": kv, "rows_dropped_over_1000mi": int(len(bad)),
           "max_share_dropped_any_year": float(bad_share.max()),
           "balanced_panel_utilities": len(panel_ids)}
    for name, sub in (("all", d), ("panel", d[d["utility_id_pudl"].isin(panel_ids)])):
        stock, adds = series(sub, years)
        out[name] = {
            "stock": {int(y): round(float(v), 1) for y, v in stock.items() if pd.notna(v)},
            "net_additions": {int(y): round(float(v), 1) for y, v in adds.items() if pd.notna(v)},
            "decade_mean_net_additions": {f"{a}-{b}": round(float(adds.loc[a:b].mean()), 1)
                                          for a, b in DECADES},
        }
    report[label] = out


def main(data_dir, results_dir):
    data_dir, results_dir = Path(data_dir), Path(results_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{TABLE}.parquet"
    if not path.exists():
        urllib.request.urlretrieve(URL, path)
    df = pd.read_parquet(path, columns=["report_year", "utility_id_pudl", "operating_voltage_kv",
                                        "transmission_line_length_miles"])
    report = {"release": RELEASE, "table": TABLE,
              "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "rows": len(df)}
    df = df.dropna(subset=["operating_voltage_kv", "transmission_line_length_miles", "utility_id_pudl"])
    run(df, 345, "kv345", report)
    run(df, 500, "kv500", report)
    with open(results_dir / "cw_b1_05_results.json", "w") as f:
        json.dump(report, f, indent=1)
    for k in ("kv345", "kv500"):
        r = report[k]
        print(k, "panel utilities:", r["balanced_panel_utilities"], "| dropped rows:", r["rows_dropped_over_1000mi"],
              "| max share dropped:", round(r["max_share_dropped_any_year"], 4))
        for s in ("all", "panel"):
            print("  ", s, r[s]["decade_mean_net_additions"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
