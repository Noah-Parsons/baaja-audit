# BAAJA audit

[![DOI](https://zenodo.org/badge/github/1482807290.svg)](https://doi.org/10.5281/zenodo.24805554)

An independent, provision-by-provision audit of the Bipartisan American Affordability
and Jobs Act of 2026 (H.R. 2347, 119th Congress; introduced as S. 5653), signed into
law on 3 December 2026.

The audit has three parts:

1. **Index.** Every division, title, section, definition, time limit and procedural
   mechanism in the enacted text, each with a stable identifier and citation.
2. **Implementation tracker.** Every obligation, effective date and claims window the Act
   counts from its enactment, with the body responsible, the action required and its status.
   Published from `docs/` with GitHub Pages.
3. **Tests.** Every provision whose justification rests on a testable claim about grid
   development, permitting timelines or regulatory compliance is checked against public
   records. Each test is pre-registered before it is run, and every result is published,
   including inconclusive ones.

The audit tests the Act's factual premises. It does not recommend for or against the law.

## Status (as of 19 December 2026)

| part | state |
|---|---|
| Index | complete: 84 sections, 3,189 units, 241 definitions, 267 time periods |
| Tracker | complete: 53 dated obligations, the first due 1 January 2027 |
| Crosswalk | Division B, Title I (transmission, ss. 2101–2118): 21 rows. Division A, Title I (NEPA, ss. 1101–1134): 17 rows, 7 testable, 4 baseline only, 6 untestable |
| Tests run | CW-B1-17 (EIA-861 has no data-centre field): counts for the claim. CW-B1-05 (345 kV+ line-miles): inconclusive, summary rows in FERC schedule 422. CW-B1-05a (re-run with summary rows removed; not blind): counts for the claim. CW-A1-09 (categorical-exclusion adoptions, descriptive baseline): 42 notices since June 2023. CW-A1-07 (scoping comment periods after notices of intent, 2016–2026): inconclusive, 46.9% of notices lack a closing date; of those with one, 24.6% fall within 45–60 days (median 31). Exploratory recovery of dates from notice text (not pre-registered): 23.9% |

## Layout

| path | content |
|---|---|
| `source/` | enrolled and Senate-passed XML from GovInfo, with checksums (`SOURCES.md`) |
| `scripts/` | `verify_source.py` (versions identical), `build_index.py` (builds `index/`), `build_tracker.py` (builds `docs/`) |
| `index/` | sections, units, definitions, time periods, candidate mechanisms (see `index/README.md`) |
| `docs/` | the public deadline tracker: `index.html`, `deadlines.csv`, `deadlines.json`, and `status.csv` (hand-maintained) |
| `crosswalk/` | statute-to-dataset crosswalk (schema in `crosswalk/README.md`) |
| `preregistration/` | one file per test, fixed before analysis |
| `pipelines/` | test code, pinned to PUDL data release v2026.11.0 |
| `results/` | one write-up and one JSON output per test run |

## Reproduce

```
python -I scripts/verify_source.py source/hr2347eas.xml source/hr2347enr.xml
python -I scripts/build_index.py source/hr2347enr.xml index
python -I scripts/build_tracker.py index docs
pip install -r requirements.txt
python pipelines/cw_b1_17_eia861_schema.py data/v2026.11.0 results
python pipelines/cw_b1_05_hv_line_miles.py data/v2026.11.0 results
python pipelines/cw_b1_05a_hv_line_miles.py data/v2026.11.0 results
python -I pipelines/cw_a1_09_ce_adoptions.py results
python -I pipelines/cw_a1_07_scoping_periods.py results
python -I pipelines/cw_a1_07x_recovered_dates.py results data/cw_a1_07_text
```

The index and tracker need only the Python standard library. The pipelines download the
PUDL tables they use from Catalyst Cooperative's public bucket into `data/` (not committed).
The CW-A1-07 pipelines query the Federal Register API and GovInfo; notice texts are cached in
`data/cw_a1_07_text/`.

## Updating the tracker

Record a status in `docs/status.csv` (`id`, `status`, `date`, `evidence_url`, `note`), for
example `DL-1108-1,met,2027-01-02,https://...,CEQ notice published`, then rebuild with
`build_tracker.py`. A status is recorded only with a public source. Row IDs are stable as long
as the order of `ROWS` in `build_tracker.py` is not changed; add new rows at the end.

## Licence

Code: MIT. Derived data in `index/`, `docs/`, `crosswalk/` and `results/`: CC BY 4.0. PUDL data
are CC BY 4.0 (Catalyst Cooperative). The statute text in `source/` is a work of the United
States Government and is in the public domain.

## Author

Noah Parsons (ORCID 0009-0000-7224-6040). Independent work; not a product of Catalyst
Cooperative or any other organisation.
