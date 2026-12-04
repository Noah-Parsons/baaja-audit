# Result: CW-B1-05a

Run 2026-12-03 against PUDL v2026.11.0 (`out_ferc1__yearly_transmission_lines_sched422`, SHA-256 `a076d231d0b91a80…`), as
pre-registered in `preregistration/CW-B1-05a.md`.

**This test is not blind.** Its rules were fixed after the CW-B1-05 figures had been seen.

**Outcome: counts for the claim.** In the balanced panel of 77 utilities, mean annual net additions
of 345 kV+ line-miles fell from 788.0 in 2006–2015 to 271.0 in 2016–2025.
All reporters show the same direction. Neither inconclusive condition was met.

## Figures (mean annual net additions, 345 kV+ line-miles, pre-registered measure)

| | 1996–2005 | 2006–2015 | 2016–2025 | 2016–2020 | 2021–2025 |
|---|---:|---:|---:|---:|---:|
| balanced panel | 190.6 | 788.0 | 271.0 | 27.0 | 515.0 |
| all reporters | 148.8 | 727.3 | 569.7 | 676.6 | 462.7 |

500 kV+ sensitivity (balanced panel, 39 utilities): 176.1 to 66.3; same direction.

## Inconclusive checks

- **Sample check: passed, at the threshold.** Of 50 sampled 345 kV+ rows (seed 20261203;
  `results/cw_b1_05a_sample_for_hand_check.csv`), 2 were judged possible summary rows on a
  conservative reading: Delmarva 1994, start point "500 KV Lines" with no end point; PSE&G 2013, no
  start or end point. One row of ditto marks (Duke Energy Indiana 2003) was judged a second circuit.
  The rule was "more than 2", so the check passes, narrowly.
- **Format break: passed.** In the panel, the 2021 step moves the 2016–2025 mean by
  130.7 line-miles a year, against a decade difference of -517.0.

## Limitations

1. **Measure.** The pre-registered column, `transmission_line_length_miles`, covers lines on
   stand-alone structures. Lines sharing structures are reported in
   `transmission_line_and_structures_length_miles`, which holds 11–17 percent of 345 kV+ mileage,
   a share that rose over the period. An exploratory re-run on both columns combined (not
   pre-registered; `results/cw_b1_05a_exploratory_combined_length.json`) gives the same direction
   and a larger gap:

   | combined length (exploratory) | 2006–2015 | 2016–2025 |
   |---|---:|---:|
   | balanced panel | 867.1 | 304.0 |
   | all reporters | 1,177.3 | 786.9 |

2. **Coverage.** FERC Form 1 respondents only: most public power, federal power marketing
   administrations and cooperatives are excluded.
3. **Net, not gross.** Net additions combine new lines, retirements, rebuilds and changes in how
   respondents list lines. A slowdown in net additions is consistent with, but not proof of, a
   slowdown in construction.
4. **2016–2020 in the panel.** Panel additions are near zero in 2016–2020 (27.0) and recover after the 2021 XBRL
   change (515.0). The format-break rule was passed, but the pattern is worth a closer look.
5. **Scope.** Regional versus interregional lines cannot be distinguished in these data; the
   provision's interregional premise remains untested.
6. **Exclusions.** 125,119 rows were excluded (summary start points 10,993;
   voltage over 1,100 kV 3,204; length out of range 115,587, mostly zero-length rows whose
   mileage sits in the other column).

**Deviations.** None from the pre-registered procedure. The combined-length analysis is additional
and exploratory.
