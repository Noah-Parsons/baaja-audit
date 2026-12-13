# Statute-to-dataset crosswalk

One row per pairing of a provision with a dataset that can test it. Planned columns:

| column | content |
|---|---|
| `crosswalk_id` | stable identifier (`CW-B1-nn` = Division B, Title I) |
| `unit_id` | provision, from `index/units.csv` |
| `citation` | human-readable citation |
| `section_heading` | heading of the BAAJA section |
| `claim` | the testable premise, stated as a proposition |
| `claim_source` | where the premise is stated (findings section, committee report, sponsor statement, CRS) |
| `dataset` | dataset name |
| `dataset_version` | versioned release (PUDL data release tag, EIA vintage, retrieval date) |
| `table_or_field` | PUDL table name or source field |
| `test` | the comparison or estimate that bears on the claim |
| `counts_against` | the result, fixed in advance, that would count against the claim |
| `preregistration` | path to the pre-registration file |
| `status` | `planned`, `preregistered`, `run`, `reported` |
| `testable` | `yes`, `baseline_only` (premise testable now, effect only later), or `no` (no public record exists) |
| `note` | limits on coverage or interpretation |

`claim_source` is `stated in the Act` only where the Act itself states the premise (as in the
findings at s. 2107(a)(1)); otherwise `implicit in provision`, meaning the premise is what the
provision must assume to make sense. Implicit premises should be matched to a stated source
(committee report, sponsor statement, CRS analysis) before a result is published as a test of
what Congress claimed.

`counts_against` entries marked "draft" are proposals; the binding criterion is the one fixed in
the pre-registration.

## Files

- `transmission.csv`: Division B, Title I (ss. 2101–2118), 21 rows.
- `nepa.csv`: Division A, Title I (ss. 1101–1134), 17 rows. Rows using the EPA EIS database or the
  Federal Permitting Dashboard need a manual export from those sites (both block automated access).

Provisions marked `testable = no` stay in the crosswalk with the reason, so the
monograph accounts for every provision.
