"""CW-B1-05a: re-run of CW-B1-05 with summary rows removed.

Pre-registration: preregistration/CW-B1-05a.md (not blind; see there)
Usage: python cw_b1_05a_hv_line_miles.py <data_dir> <results_dir>
"""
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

RELEASE = "v2026.11.0"
TABLE = "out_ferc1__yearly_transmission_lines_sched422"
URL = f"https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/{RELEASE}/{TABLE}.parquet"
SUMMARY = re.compile(r"^\s*(total|sub-?total|summary|sum\b|lines? listed above|towers? ?& ?poles|towers?\b|poles\b)", re.I)
SEED = 20261203
PERIODS = {"1996-2005": (1996, 2005), "2006-2015": (2006, 2015), "2016-2025": (2016, 2025),
           "2016-2020": (2016, 2020), "2021-2025": (2021, 2025)}
YEARS = list(range(1994, 2026))


def clean(df):
    is_summary = df["start_point"].fillna("").str.match(SUMMARY)
    bad_kv = df["operating_voltage_kv"] > 1100
    bad_len = (df["transmission_line_length_miles"] <= 0) | (df["transmission_line_length_miles"] > 1000)
    excluded = {"summary_start_point": int(is_summary.sum()),
                "voltage_over_1100": int(bad_kv.sum()),
                "length_out_of_range": int(bad_len.sum()),
                "any": int((is_summary | bad_kv | bad_len).sum())}
    return df[~(is_summary | bad_kv | bad_len)], excluded


def analyse(d, kv):
    d = d[d["operating_voltage_kv"] >= kv]
    reporters = d.groupby("utility_id_pudl")["report_year"].apply(set)
    panel_ids = [u for u, ys in reporters.items() if set(range(1996, 2026)) <= ys]
    out = {"kv": kv, "balanced_panel_utilities": len(panel_ids)}
    for name, sub in (("all", d), ("panel", d[d["utility_id_pudl"].isin(panel_ids)])):
        stock = sub.groupby("report_year")["transmission_line_length_miles"].sum().reindex(YEARS)
        adds = stock.diff()
        means = {k: round(float(adds.loc[a:b].mean()), 1) for k, (a, b) in PERIODS.items()}
        others = pd.concat([adds.loc[2016:2020], adds.loc[2022:2025]])
        step = float(adds.loc[2021] - others.mean())
        out[name] = {
            "stock": {int(y): round(float(v), 1) for y, v in stock.items() if pd.notna(v)},
            "net_additions": {int(y): round(float(v), 1) for y, v in adds.items() if pd.notna(v)},
            "period_mean_net_additions": means,
            "step_2021": round(step, 1),
            "step_effect_on_decade_mean": round(step / 10, 1),
            "decade_difference": round(means["2016-2025"] - means["2006-2015"], 1),
        }
    return out


def main(data_dir, results_dir):
    data_dir, results_dir = Path(data_dir), Path(results_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"{TABLE}.parquet"
    if not path.exists():
        urllib.request.urlretrieve(URL, path)
    cols = ["report_year", "utility_id_pudl", "utility_name_ferc1", "start_point", "end_point",
            "operating_voltage_kv", "transmission_line_length_miles", "record_id"]
    df = pd.read_parquet(path, columns=cols).dropna(
        subset=["operating_voltage_kv", "transmission_line_length_miles", "utility_id_pudl"])
    kept, excluded = clean(df)
    report = {"release": RELEASE, "table": TABLE, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "rows": len(df), "excluded": excluded,
              "kv345": analyse(kept, 345), "kv500": analyse(kept, 500)}
    sample = kept[kept["operating_voltage_kv"] >= 345].sample(n=50, random_state=SEED)
    sample[cols].to_csv(results_dir / "cw_b1_05a_sample_for_hand_check.csv", index=False)
    with open(results_dir / "cw_b1_05a_results.json", "w") as f:
        json.dump(report, f, indent=1)
    print("excluded:", excluded)
    for k in ("kv345", "kv500"):
        r = report[k]
        print(k, "panel utilities:", r["balanced_panel_utilities"])
        for s in ("all", "panel"):
            print("  ", s, r[s]["period_mean_net_additions"],
                  "| decade diff:", r[s]["decade_difference"], "| 2021 step effect:", r[s]["step_effect_on_decade_mean"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
