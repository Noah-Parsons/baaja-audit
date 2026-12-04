# Pre-registration: CW-B1-05a

Date fixed: 2026-12-03, approved by the author before the re-run.

**Not blind.** Written after the CW-B1-05 figures were seen (`results/CW-B1-05.md`). Those figures
suggested a slowdown in the balanced panel. The rules below were fixed before this re-run, but the
result cannot be treated as a blind test, and the write-up will say so.

1. **Provision and claim.** As in CW-B1-05: BAAJA s. 2103 (FPA s. 225(c)); the rate at which
   FERC-jurisdictional utilities add 345 kV+ line-miles has slowed.
2. **Data.** PUDL v2026.11.0, `out_ferc1__yearly_transmission_lines_sched422`, report years 1994–2025.
3. **Rows excluded.**
   - `start_point` begins (case-insensitive, after leading spaces) with: total, subtotal, sub-total,
     summary, sum, "line listed above", "lines listed above", towers, poles, or "towers & poles".
   - `operating_voltage_kv` above 1,100.
   - `transmission_line_length_miles` of 0 or less, or above 1,000.
4. **Test.** `pipelines/cw_b1_05a_hv_line_miles.py`. As in CW-B1-05: stock and year-over-year net
   additions of 345 kV+ line-miles, for (a) all reporters and (b) the balanced panel of utilities
   reporting 345 kV+ lines in every year 1996–2025; decade means for 1996–2005, 2006–2015 and
   2016–2025; 500 kV+ as a sensitivity check. Added: means for 2016–2020 and 2021–2025 reported
   separately, because Form 1 moved from DBF to XBRL in report year 2021.
5. **Counts against the claim.** In (b), mean annual net additions in 2016–2025 are at least as
   large as in 2006–2015.
6. **Counts for the claim.** In (b), mean annual net additions in 2016–2025 are smaller than in
   2006–2015.
7. **Inconclusive.** Either:
   - **Sample check.** A random sample of 50 remaining 345 kV+ rows (pandas `sample`, `random_state`
     20261203, drawn from all report years) contains more than 2 summary rows on hand inspection; or
   - **Format break.** In (b), the 2021 step is defined as net additions in 2021 minus the mean of
     net additions in 2016–2020 and 2022–2025. Its effect on the 2016–2025 decade mean is one tenth
     of that step. If the absolute value of that effect exceeds the absolute difference between the
     2006–2015 and 2016–2025 means, the break could account for the difference, and the result is
     inconclusive.
8. **Deviations.** (recorded after the run)
