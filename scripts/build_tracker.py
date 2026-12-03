"""Build the BAAJA implementation deadline tracker.

Every obligation, effective date and claims window that the Act dates from its
enactment (3 December 2026), with the responsible body and the required action
written from the statutory text. Each row is tied to its unit in index/units.csv.

Usage: python -I build_tracker.py <index_dir> <tracker_dir>

Outputs: tracker/deadlines.csv, tracker/deadlines.json
Status is kept in tracker/status.csv (hand-maintained: id, status, date, evidence_url,
note) and merged in, so rebuilding never overwrites a recorded status.
"""
import csv
import datetime as dt
import json
import sys
from pathlib import Path

ENACTED = dt.date(2026, 12, 3)

# kinds
AG = "agency action"
RULE = "rulemaking"
RPT = "report to Congress"
FILE = "filing by regulated entities"
EFF = "effective date"
CLM = "claims window opens"

# (citation in index/units.csv, amount, unit, responsible, action, kind, recurrence, note)
ROWS = [
    ("Sec. 1103(2) inserts [usc/42/4333] (b)", 180, "days", "Every federal agency",
     "Revise its regulations, guidance, procedures and policies as needed to implement NEPA as amended by BAAJA.",
     AG, "", "NEPA s. 103(b)"),
    ("Sec. 1108 inserts [usc/42/4336c] Sec. 109(a)(1)", 30, "days", "Every federal agency",
     "Notify the Council on Environmental Quality of all its categorical exclusions, stating whether each was created administratively, established by Congress, or adopted from another agency.",
     AG, "", "NEPA s. 109(a)(1)"),
    ("Sec. 1121(a) inserts [usc/42/4347] Sec. 209(b)(1)(A)", 60, "days", "CEQ Chairman (with the CIO Council, OMB, the Permitting Council and key permitting agencies)",
     "Develop and publish data standards for federal environmental review and authorization data.",
     AG, "updated iteratively", "NEPA s. 209(b)(1)(A)"),
    ("Sec. 1121(a) inserts [usc/42/4347] Sec. 209(b)(2)(A)", 120, "days", "CEQ Chairman",
     "Publish guidance on how agencies are to implement the data standards and the minimum functional requirements (application data sharing, automated project screening and others).",
     AG, "", "NEPA s. 209(b)(2)(A)"),
    ("Sec. 1121(a) inserts [usc/42/4347] Sec. 209(c)(1)(A)", 90, "days", "Head of each key permitting agency",
     "Compare existing systems with the data standards and functional requirements, report the findings and estimated completion dates to the CEQ Chairman, and submit an implementation plan.",
     AG, "", "NEPA s. 209(c)(1)(A)"),
    ("Sec. 1121(a) inserts [usc/42/4347] Sec. 209(c)(1)(B)", 180, "days", "Head of each key permitting agency",
     "Begin implementing the published data standards and minimum functional requirements.",
     AG, "", "NEPA s. 209(c)(1)(B)"),
    ("Sec. 1121(a) inserts [usc/42/4347] Sec. 209(d)(3)(A)", 1, "years", "CEQ Chairman",
     "Oversee a pilot of shared services for environmental reviews and authorizations, including the authorization portal.",
     AG, "", "NEPA s. 209(d)(3)(A)"),
    ("Sec. 1304 inserts [usc/16/1536] Sec. 7A(b)(3)(A)", 270, "days", "Secretary (Interior or Commerce, as under the ESA)",
     "Issue a proposed rule establishing the programme for States to assume section 7 consultation responsibilities.",
     RULE, "", "ESA s. 7A(b)(3)(A)"),
    ("Sec. 1308(b)", 1, "years", "National Fish and Wildlife Foundation",
     "Establish the Coastal State Fund grant programme (subject to appropriations).",
     AG, "", ""),
    ("Sec. 1402(c)(6)(A)", 280, "days", "Project applicants (courts)",
     "First date on which a disparate-treatment claim under section 1402 may be filed for an authorization requiring an EIS or EA.",
     CLM, "", ""),
    ("Sec. 1402(c)(6)(B)", 180, "days", "Project applicants (courts)",
     "First date on which a disparate-treatment claim under section 1402 may be filed for an authorization not requiring an EIS or EA.",
     CLM, "", ""),
    ("Sec. 1502(c)", 180, "days", "Nuclear Regulatory Commission",
     "Issue or revise regulations for licensing uranium enrichment facilities under section 1502.",
     RULE, "", ""),
    ("Sec. 1601(a)(1)(B) inserts [usc/42/7619] (B)(i)", 270, "days", "EPA Administrator",
     "Publish proposed revisions to the exceptional-events regulations: lower States' burden, clarify that prescribed fires can qualify, and set a petition review procedure.",
     RULE, "", "Clean Air Act s. 319"),
    ("Sec. 1602(a)(7)(A) inserts [usc/42/9604] (A)", 2, "years", "EPA Inspector General",
     "Review or audit the use of brownfields funds, grants and loans.",
     AG, "every 2 years", "CERCLA s. 104(k)"),
    ("Sec. 1602(c)(3)(A)", 2, "years", "EPA Administrator",
     "Report to House Energy and Commerce and Senate EPW on whether a brownfields loan programme would be feasible and useful.",
     RPT, "", ""),
    ("Sec. 1602(c)(5)(A)", 1, "years", "EPA Administrator",
     "Issue guidance to help agencies authorise and review brownfield-site projects more efficiently.",
     AG, "", ""),
    ("Sec. 2101(f)(6)(A)", 18, "months", "Lead agency (FERC or Interior, under FPA s. 216(h)(2) as amended)",
     "Issue any regulations needed to implement FPA s. 216(h), coordination of federal authorizations for transmission (deadline reset from the 2005 Act).",
     RULE, "", "FPA s. 216(h)(7)(A)"),
    ("Sec. 2101(f)(6)(B)", 18, "months", "Lead agency and heads of all federal agencies that issue authorizations",
     "Enter into a memorandum of understanding for timely, coordinated review and permitting of transmission facilities (deadline reset from the 2005 Act).",
     AG, "", "FPA s. 216(h)(7)(B)(i)"),
    ("Sec. 2103 inserts [usc/16/824] Sec. 224(a)", 1, "years", "Secretary of Energy (with affected States and Tribes)",
     "Conduct a study of transmission capacity constraints and congestion.",
     AG, "every 3 years", "FPA s. 224(a)"),
    ("Sec. 2103 inserts [usc/16/824] Sec. 225(c)", 180, "days", "FERC",
     "Issue a rule requiring regional and joint interregional transmission planning processes.",
     RULE, "", "FPA s. 225(c)"),
    ("Sec. 2103 inserts [usc/16/824] Sec. 225(e)(1)", 2, "years", "Transmission planning regions",
     "Submit their regional and joint interregional planning processes to FERC.",
     FILE, "planning cycles at least every 4 years", "FPA s. 225(e)(1)"),
    ("Sec. 2104 inserts [usc/16/824] Sec. 226(b)(1)", 1, "years", "FERC",
     "Issue a rule letting State commissions refer a utility to FERC for investigation of its local transmission planning.",
     RULE, "", "FPA s. 226(b)(1)"),
    ("Sec. 2106 inserts [usc/16/824] Sec. 228(a)", 18, "months", "FERC",
     "Issue a rule requiring each Transmission Organization to file a consolidated interconnection and regional planning process with a 20-year horizon.",
     RULE, "", "FPA s. 228(a)"),
    ("Sec. 2106 inserts [usc/16/824] Sec. 228(b)(1)", 2, "years", "Transmission Organizations (RTOs and ISOs)",
     "File the consolidated interconnection and regional planning process with FERC.",
     FILE, "conducted at least every 2 years", "FPA s. 228(b)(1)"),
    ("Sec. 2107(a)(3)(A)", 90, "days", "FERC",
     "Revise the 1994 transmission pricing policy statement for computational load (data centre) customers and issue a notice of proposed rulemaking on their transmission rates.",
     RULE, "", "Final rule due 1 year after the proposed rule (s. 2107(a)(3)(B))"),
    ("Sec. 2108(c) inserts [usc/16/824] Sec. 230(b)", 18, "months", "Transmission Organizations",
     "Market rules that keep qualifying behind-the-meter distributed energy aggregations out of wholesale markets cease to be just and reasonable.",
     EFF, "", "FPA s. 230(b)"),
    ("Sec. 2108(c) inserts [usc/16/824] Sec. 230(c)(1)", 18, "months", "Transmission Organizations",
     "Listed practices (stricter metering or telemetry, energy-market participation as a precondition for capacity, forced joint participation) cease to be just and reasonable.",
     EFF, "", "FPA s. 230(c)(1)"),
    ("Sec. 2108(c) inserts [usc/16/824] Sec. 230(d)(1)", 180, "days", "Transmission Organizations that administer wholesale markets",
     "File proposed rates, terms and conditions allowing qualifying behind-the-meter distributed energy aggregations into their markets.",
     FILE, "", "FPA s. 230(d)(1)"),
    ("Sec. 2108(c) inserts [usc/16/824] Sec. 230(f)(3)(A)", 180, "days", "Transmission Organizations",
     "File tariff revisions on settlement, metering and telemetry so that energy, capacity or services paid for under State programmes are not paid again in wholesale markets.",
     FILE, "", "FPA s. 230(f)(3)(A)"),
    ("Sec. 2108(e)(2)", 180, "days", "Secretary of Energy",
     "Run a programme supporting a voluntary streamlined permitting and inspection process for distributed energy systems (rooftop solar, batteries, EV chargers).",
     AG, "", ""),
    ("Sec. 2109 inserts [usc/16/824] Sec. 232(e)(1)", 1, "years", "FERC",
     "Issue an order or rule implementing the grid-enhancing technologies requirements.",
     RULE, "", "FPA s. 232(e)(1)"),
    ("Sec. 2110(a)", 1, "years", "FERC",
     "Begin a rulemaking to revise the pro forma Large Generator Interconnection Procedures to require sharing and use of computing, AI and automation in queue processing.",
     RULE, "", ""),
    ("Sec. 2111(a) inserts [usc/16/824] Sec. 233(d)(2)", 1, "years", "FERC",
     "Issue at least one rule or order on access to grid data.",
     RULE, "", "FPA s. 233(d)(2)"),
    ("Sec. 2111(b)(1)", 1, "years", "FERC and Secretary of Energy",
     "Publish a reference specification of the data needed to fully automate interconnection studies.",
     AG, "", ""),
    ("Sec. 2112 inserts [usc/16/824] Sec. 234(a)(2)(A)", 1, "years", "Administrator of each federal power marketing administration",
     "Develop an initial staff compensation plan (with OPM; subject to approval by the Secretary of Energy).",
     AG, "", "FPA s. 234(a)(2)(A)"),
    ("Sec. 2114(b)", None, "", "EIA Administrator",
     "Revise Form EIA-861 to report computational load sites (data centres) separately.",
     AG, "", "Due 90 days before the first 1 April after enactment"),
    ("Sec. 2117(b)(1)", 180, "days", "Secretary of Energy",
     "Establish the Data Center Community Assistance Program.",
     AG, "", ""),
    ("Sec. 2117(c)(1)", 180, "days", "Secretary of Energy",
     "Publish a plain-English Data Center Community Toolkit for local officials.",
     AG, "", ""),
    ("Sec. 2213(c)(1)", 180, "days", "Secretaries of the Interior and of Agriculture",
     "Each develop or adopt categorical exclusions for low-disturbance activities for renewable energy projects.",
     AG, "", ""),
    ("Sec. 2213(e)(2) inserts [usc/43/3002] (f)", 2, "years", "BLM National Renewable Energy Coordination Office",
     "Issue renewable energy project review standards for regional coordination offices.",
     AG, "", ""),
    ("Sec. 2214(b)", 180, "days", "Secretaries of the Interior and of Agriculture",
     "Each develop or adopt categorical exclusions for transmission and distribution work in approved corridors and on existing facilities.",
     AG, "", ""),
    ("Sec. 2221 inserts [usc/30/1001] Sec. 30(b)(1)", 1, "years", "Secretary concerned (Interior or Agriculture)",
     "Develop a categorical exclusion for geothermal observation test projects.",
     AG, "", "Geothermal Steam Act s. 30(b)(1)"),
    ("Sec. 2224(b)(1)", 60, "days", "Secretary of the Interior",
     "Appoint a Geothermal Ombudsman within BLM.",
     AG, "", ""),
    ("Sec. 2224(c)(1)", 60, "days", "Secretary of the Interior",
     "Establish the Geothermal Permitting Task Force within BLM.",
     AG, "", ""),
    ("Sec. 2227(b)(1)", 5, "years", "Secretary of the Interior",
     "Report to Congress, and publish, on how geothermal cost recovery has affected BLM's programme.",
     RPT, "", ""),
    ("Sec. 2228(a)", 1, "years", "Secretary of the Interior",
     "Identify standard procedures for geothermal leasing and permitting not covered by the BLM Gold Book.",
     AG, "", ""),
    ("Sec. 2231(b)(1)", 270, "days", "FERC (with the Secretary of Energy)",
     "Report to Congress on market barriers to hydropower and recommendations.",
     RPT, "", ""),
    ("Sec. 2233(c)(1)", 90, "days", "FERC",
     "Issue a notice of proposed rulemaking on what counts as substantial alteration, non-substantial alteration and routine maintenance at licensed hydropower projects.",
     RULE, "", "Builds on Docket RM26-3-000"),
    ("Sec. 2234 inserts [usc/16/792] Sec. 38(d)(1)", 180, "days", "FERC",
     "Issue regulations for licensing micro hydrokinetic energy projects.",
     RULE, "", "FPA s. 38(d)(1)"),
    ("Sec. 2234 inserts [usc/16/792] Sec. 38(e)(1)", 5, "years", "FERC",
     "Report to Congress on the impacts of micro hydrokinetic projects.",
     RPT, "", "Due at the earlier of 5 years or when the first 50 licensed projects have operated for 1 year"),
    ("Sec. 2241(1) inserts [usc/42/7171] (1)(B)", 1, "years", "FERC Chairman",
     "Develop and implement an initial compensation plan for FERC staff.",
     AG, "", ""),
    ("Sec. 2252(b)(1)(A)", 2, "years", "Secretaries of the Interior and of Energy",
     "Identify preferred routes on the outer Continental Shelf for offshore transmission cables.",
     AG, "", ""),
    ("Sec. 2252(c)(2)(A)", 2, "years", "Secretary of the Interior",
     "Issue a final rule on federal authorizations for offshore transmission facilities.",
     RULE, "", ""),
]


def add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    # clamp to month end
    for day in (d.day, 30, 29, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue


def due(amount, unit, citation):
    if citation == "Sec. 2114(b)":
        first_april = dt.date(ENACTED.year + (ENACTED >= dt.date(ENACTED.year, 4, 1)), 4, 1)
        return first_april - dt.timedelta(days=90)
    if unit == "days":
        return ENACTED + dt.timedelta(days=amount)
    if unit == "months":
        return add_months(ENACTED, amount)
    if unit == "years":
        return add_months(ENACTED, 12 * amount)
    raise ValueError(unit)


def main(index_dir, tracker_dir):
    csv.field_size_limit(sys.maxsize)
    units = {u["citation"]: u for u in csv.DictReader(open(Path(index_dir) / "units.csv", encoding="utf-8"))}
    sections = {s["section"]: s for s in csv.DictReader(open(Path(index_dir) / "sections.csv", encoding="utf-8"))}
    out = Path(tracker_dir)
    out.mkdir(parents=True, exist_ok=True)
    status = {}
    sp = out / "status.csv"
    if sp.exists():
        for r in csv.DictReader(open(sp, encoding="utf-8")):
            status[r["id"]] = r
    rows = []
    for cit, amount, unit, who, what, kind, recur, note in ROWS:
        u = units[cit]  # KeyError here means the citation drifted from the index
        sec = u["section"] if u["in_quoted_block"] == "no" else u["quoted_block_host"].split("(")[0].replace("Sec. ", "").split(" ")[0]
        d = due(amount, unit, cit)
        rid = "DL-" + sec + "-" + str(len([r for r in rows if r["baaja_section"] == sec]) + 1)
        st = status.get(rid, {})
        rows.append({
            "id": rid,
            "due_date": d.isoformat(),
            "period": f"{amount} {unit} after enactment" if amount else note,
            "responsible": who,
            "action": what,
            "kind": kind,
            "recurrence": recur,
            "baaja_section": sec,
            "section_heading": sections[sec]["header"],
            "division": sections[sec]["division"],
            "title": sections[sec]["title"],
            "citation": cit,
            "provision_in_amended_law": note if amount else "",
            "unit_id": u["unit_id"],
            "status": st.get("status", "not yet due"),
            "status_date": st.get("date", ""),
            "evidence_url": st.get("evidence_url", ""),
            "status_note": st.get("note", ""),
            "statutory_text": u["full_text"],
        })
    rows.sort(key=lambda r: (r["due_date"], r["baaja_section"]))
    with open(out / "deadlines.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    meta = {
        "act": "Bipartisan American Affordability and Jobs Act of 2026",
        "vehicle": "H.R. 2347, 119th Congress (introduced as S. 5653)",
        "enacted": ENACTED.isoformat(),
        "source": "https://www.govinfo.gov/content/pkg/BILLS-119hr2347enr/xml/BILLS-119hr2347enr.xml",
        "generated": dt.date.today().isoformat(),
        "count": len(rows),
    }
    with open(out / "deadlines.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "deadlines": rows}, f, indent=1, ensure_ascii=False)
    if not sp.exists():
        with open(sp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "status", "date", "evidence_url", "note"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
