"""Build the provision index for the Bipartisan American Affordability and
Jobs Act of 2026 (H.R. 2347, enrolled) from the GovInfo bill XML.

Usage: python -I build_index.py <enrolled.xml> <output_dir>

Outputs (CSV, UTF-8):
  units.csv        every structural unit, division down to subitem
  definitions.csv  every defined term, with its scope and definition text
  deadlines.csv    every time-limited obligation found in the text
  mechanisms.csv   candidate procedural mechanisms, by category (heuristic)
  sections.csv     one row per section of the Act, with counts
"""
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

LEVELS = ["division", "title", "subtitle", "part", "subpart", "chapter",
          "subchapter", "section", "subsection", "paragraph",
          "subparagraph", "clause", "subclause", "item", "subitem"]
SUBSECTION_LEVELS = LEVELS[LEVELS.index("subsection"):]


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def text_of(e):
    return norm(" ".join(e.itertext()))


def own_text(e):
    """Text belonging to this unit itself (enum, header, text, chapeau),
    excluding the text of child units and quoted blocks."""
    parts = []
    for c in e:
        if c.tag in LEVELS or c.tag == "quoted-block":
            if c.tag == "quoted-block":
                parts.append("[quoted block]")
            continue
        if c.tag in ("enum", "header"):
            continue
        parts.append(text_of(c))
    return norm(" ".join(parts))


def enum_of(e):
    en = e.find("enum")
    return norm(en.text if en is not None else "")


def header_of(e):
    h = e.find("header")
    return text_of(h) if h is not None else ""


def xrefs_outside_quotes(e):
    """external-xref elements in e that are not inside a quoted-block,
    in document order."""
    out = []

    def rec(x):
        for c in x:
            if c.tag == "quoted-block":
                continue
            if c.tag == "external-xref":
                out.append(c)
            rec(c)
    rec(e)
    return out


def usc_refs(e):
    """U.S.C. / Public Law citations in a unit's own text (children excluded)."""
    refs = []
    for c in e:
        if c.tag in LEVELS or c.tag == "quoted-block":
            continue
        for x in ([c] if c.tag == "external-xref" else []) + xrefs_outside_quotes(c):
            cite = x.get("parsable-cite", "")
            if cite and cite not in refs:
                refs.append(cite)
    return refs


def amended_target(qb, stack):
    """Best guess at the statute a quoted block is inserted into: the last
    cross-reference preceding the block in its amending instruction, looking
    outward through enclosing units until one is found."""
    for anc in reversed(stack):
        found = []
        for x in anc.iter():
            if x is qb:
                break
            if x.tag == "external-xref" and x.get("legal-doc") in ("usc", "usc-chapter", "public-law"):
                found.append(x)
        # drop xrefs that sit inside other quoted blocks
        inside = set()
        for q in anc.iter("quoted-block"):
            if q is qb:
                continue
            inside.update(id(y) for y in q.iter("external-xref"))
        found = [x for x in found if id(x) not in inside]
        if found:
            return found[-1].get("parsable-cite", "")
    return ""


class Walker:
    def __init__(self):
        self.units = []

    def walk(self, e, ctx, parent=None, qb_host=None, qb_depth=0,
             stack=(), qb_target=""):
        stack = stack + (e,)
        for c in e:
            if c.tag == "quoted-block":
                host = parent["citation"] if parent else qb_host or ""
                target = amended_target(c, stack) or qb_target
                self.walk(c, dict(ctx, section=None, sub=[]), parent=None,
                          qb_host=host, qb_depth=qb_depth + 1, stack=stack,
                          qb_target=target)
                continue
            if c.tag not in LEVELS:
                # descend through non-structural wrappers (e.g. toc, text)
                if c.tag not in ("toc", "enum", "header"):
                    self.walk(c, ctx, parent, qb_host, qb_depth, stack,
                              qb_target)
                continue
            n = dict(ctx)
            n["sub"] = list(ctx.get("sub", []))
            en = enum_of(c).rstrip(".")
            if c.tag == "division":
                n["division"] = en
            elif c.tag == "title":
                n["title"] = en
                n["subtitle"] = ""
            elif c.tag == "subtitle":
                n["subtitle"] = en
            elif c.tag in ("part", "subpart", "chapter", "subchapter"):
                n[c.tag] = en
            elif c.tag == "section":
                n["section"] = en
                n["sub"] = []
            else:
                n["sub"] = n["sub"] + [en]
            citation = self.cite(c.tag, n)
            if qb_depth:
                inner = citation.replace("Sec. ?", "")
                citation = (f"{qb_host} inserts "
                            + (f"[{qb_target}] " if qb_target else "")
                            + (inner if inner else citation))
            u = {
                "unit_id": "",
                "level": c.tag,
                "division": n.get("division", "") if not qb_depth else "",
                "title": n.get("title", "") if not qb_depth else "",
                "subtitle": n.get("subtitle", "") if not qb_depth else "",
                "section": n.get("section") or "",
                "enum": en,
                "citation": citation,
                "header": header_of(c),
                "in_quoted_block": "yes" if qb_depth else "no",
                "quoted_block_host": qb_host or "",
                "amended_target": qb_target if qb_depth else "",
                "usc_refs": "; ".join(usc_refs(c)),
                "own_text": own_text(c),
                "full_text": text_of(c),
                "xml_id": c.get("id", ""),
            }
            self.units.append(u)
            self.walk(c, n, u, qb_host, qb_depth, stack, qb_target)

    @staticmethod
    def cite(tag, n):
        if tag == "division":
            return f"Div. {n['division']}"
        div = f"Div. {n['division']}, " if n.get("division") else ""
        if tag == "title":
            return f"{div}Title {n['title']}"
        if tag == "subtitle":
            return f"{div}Title {n.get('title','')}, Subtitle {n['subtitle']}"
        if tag in ("part", "subpart", "chapter", "subchapter"):
            return f"{tag.capitalize()} {n[tag]}"
        sec = n.get("section") or "?"
        return f"Sec. {sec}" + "".join(n.get("sub", []))


def assign_ids(units):
    """Stable IDs: H.R. 2347 act provisions get 'BAAJA-<citation>';
    inserted (quoted-block) text gets 'BAAJA-<host>-INS<k>-<citation>'."""
    seen = {}
    ins_counter = {}
    for u in units:
        cite = re.sub(r"[^A-Za-z0-9()]+", "_", u["citation"]).strip("_")
        if u["in_quoted_block"] == "yes":
            host = re.sub(r"[^A-Za-z0-9()]+", "_", u["quoted_block_host"]).strip("_")
            base = f"BAAJA-{host}-INS-{cite}"
        else:
            base = f"BAAJA-{cite}"
        k = seen.get(base, 0)
        seen[base] = k + 1
        u["unit_id"] = base if k == 0 else f"{base}-{k + 1}"


# ---------------------------------------------------------------- definitions
SCOPE_RE = re.compile(r"\b(?:In|For purposes of|As used in)\s+(?:this|the)\s+"
                      r"(Act|division|title|subtitle|part|chapter|subchapter|"
                      r"section|subsection|paragraph|subparagraph)", re.I)


def definitions(root, units_by_xml):
    rows = []
    parent = {c: p for p in root.iter() for c in p}
    for term in root.iter("term"):
        # nearest structural ancestor
        a = parent.get(term)
        while a is not None and a.tag not in LEVELS:
            a = parent.get(a)
        if a is None:
            continue
        u = units_by_xml.get(a.get("id", ""))
        # scope: look upward for a chapeau like "In this section:"
        scope = ""
        b = a
        while b is not None:
            m = SCOPE_RE.search(own_text(b)) if b.tag in LEVELS else None
            if m:
                scope = m.group(0)
                break
            b = parent.get(b)
        rows.append({
            "term": norm(term.text),
            "unit_id": u["unit_id"] if u else "",
            "citation": u["citation"] if u else "",
            "in_quoted_block": u["in_quoted_block"] if u else "",
            "quoted_block_host": u["quoted_block_host"] if u else "",
            "scope": scope,
            "definition_text": text_of(a),
        })
    return rows


# ------------------------------------------------------------------ deadlines
NUM = (r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
       r"twelve|fifteen|eighteen|twenty|thirty|forty-five|sixty|ninety|"
       r"one hundred(?: and)?(?: twenty| fifty| eighty)?|two hundred|"
       r"three hundred(?: and sixty-five)?)")
UNIT = r"(?:calendar |business )?(?:days?|months?|years?|weeks?|hours?)"
Q = rf"(?P<n>{NUM})\s*(?:\(\d+\)\s*)?-?\s*(?P<u>{UNIT})"
DEADLINE_RES = [
    # changes to a time limit in existing law: old value -> new value
    ("time_limit_changed", re.compile(
        rf"\bstriking (?:the )?(?:(?P<old>{NUM})\s*-?\s*(?P<oldu>{UNIT})|"
        rf"(?P<olddate>(?:January|February|March|April|May|June|July|August|September|"
        rf"October|November|December) \d{{1,2}}, \d{{4}}))[^;]{{0,90}}? and inserting (?:the )?"
        rf"(?P<n>{NUM})\s*-?\s*(?P<u>{UNIT})(?P<anchor>[^;]{{0,120}})", re.I)),
    ("not_later_than", re.compile(
        rf"\bnot later than (?:the date that is )?(?:{Q}\s+)?"
        rf"(?P<anchor>(?:after|before|following)[^.;:]{{0,160}}|[^.;:]{{0,160}})", re.I)),
    ("date_that_is", re.compile(
        rf"\bthe date that is {Q}(?: and \d+ (?:days?|months?))?\s+(?P<anchor>(?:after|before)[^.;:]{{0,160}})", re.I)),
    ("maximum", re.compile(
        rf"\b(?:not to exceed|shall not exceed|may not exceed|does not exceed|not more than|no more than|"
        rf"a maximum of|beyond|more than) {Q}(?P<anchor>[^.;:]{{0,160}})", re.I)),
    ("minimum", re.compile(
        rf"\b(?:not less than|no less than|a minimum period of|at least) {Q}(?P<anchor>[^.;:]{{0,160}})", re.I)),
    ("within", re.compile(
        rf"\bwithin {Q}(?P<anchor>[^.;:]{{0,160}})", re.I)),
    ("elapsed", re.compile(
        rf"\bafter {Q} (?:have|has) (?:passed|elapsed)(?P<anchor>[^.;:]{{0,160}})", re.I)),
    ("period_of", re.compile(
        rf"\b(?:a|the) (?:period of |)(?P<n>{NUM})\s*(?:\(\d+\)\s*)?-?(?P<u>{UNIT})\s+period"
        rf"(?P<anchor>[^.;:]{{0,160}})", re.I)),
    ("dated", re.compile(
        r"\b(?:on or before|by|before|after|beginning on|until|not later than)\s+"
        r"(?P<anchor>(?:January|February|March|April|May|June|July|August|"
        r"September|October|November|December)\s+\d{1,2},\s+\d{4})", re.I)),
    ("fiscal_years", re.compile(
        r"\bfor (?:each of )?fiscal years? (?P<anchor>\d{4}(?:\s+(?:through|and)\s+\d{4})?)", re.I)),
    # catch-all: any remaining stated time period
    ("other_time_period", re.compile(rf"\b{Q}(?P<anchor>[^.;:]{{0,120}})", re.I)),
]
WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
           "twelve": 12, "fifteen": 15, "eighteen": 18, "twenty": 20,
           "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90,
           "one hundred": 100, "one hundred twenty": 120,
           "one hundred and twenty": 120, "one hundred fifty": 150,
           "one hundred and fifty": 150, "one hundred eighty": 180,
           "one hundred and eighty": 180, "two hundred": 200,
           "three hundred": 300, "three hundred and sixty-five": 365}


def to_int(s):
    if not s:
        return ""
    s = s.lower().strip()
    return int(s) if s.isdigit() else WORDNUM.get(s, s)


def to_days(n, u):
    if not isinstance(n, int) or not u:
        return ""
    u = u.lower()
    if "business" in u:
        return ""
    for k, f in (("day", 1), ("week", 7), ("month", 30.4375), ("year", 365.25), ("hour", 1 / 24)):
        if k in u:
            return round(n * f, 2)
    return ""


def deadlines(units):
    rows = []
    for u in units:
        t = u["own_text"]
        if not t:
            continue
        taken = []  # character spans already indexed in this unit
        for kind, rx in DEADLINE_RES:
            for m in rx.finditer(t):
                span = (m.start(), m.end())
                core = (m.start("n"), m.end("u")) if m.groupdict().get("n") else span
                if any(a <= core[0] < b for a, b in taken):
                    continue
                taken.append(core if kind != "time_limit_changed" else span)
                g = m.groupdict()
                n = to_int(g.get("n"))
                unit = norm(g.get("u") or "")
                s0 = max(t.rfind(". ", 0, m.start()) + 2, 0)
                s1 = t.find(". ", m.end())
                sentence = t[s0: s1 + 1 if s1 != -1 else len(t)]
                rows.append({
                    "unit_id": u["unit_id"],
                    "citation": u["citation"],
                    "in_quoted_block": u["in_quoted_block"],
                    "quoted_block_host": u["quoted_block_host"],
                    "amended_target": u["amended_target"],
                    "pattern": kind,
                    "previous_amount": (to_int(g.get("old")) if g.get("old")
                                        else g.get("olddate") or ""),
                    "previous_unit": norm(g.get("oldu") or ""),
                    "amount": n,
                    "unit": unit,
                    "approx_days": to_days(n, unit),
                    "anchor": norm(g.get("anchor") or ""),
                    "matched_text": norm(m.group(0)),
                    "sentence": norm(sentence),
                })
    return rows


# ----------------------------------------------------------------- mechanisms
MECHANISMS = {
    "judicial_review": r"judicial review|cause of action|civil action|shall be filed|"
                       r"statute of limitations|court of appeals|district court|"
                       r"vacat|remand|injunct|standing",
    "categorical_exclusion": r"categorical(?:ly)? exclu",
    "environmental_review_document": r"environmental impact statement|environmental assessment|"
                                     r"finding of no significant impact|record of decision",
    "lead_agency_coordination": r"lead agency|cooperating agenc|participating agenc|"
                                r"concurrent|coordinat",
    "schedule_or_timetable": r"schedule|timetable|milestone",
    "page_or_length_limit": r"page limit|pages?,? not including|not (?:to )?exceed \d+ pages",
    "rulemaking_or_guidance": r"promulgate|regulations?\b|rulemaking|issue guidance|guidance",
    "report_to_congress": r"submit to (?:the )?(?:Congress|appropriate committees|Committee)|report to Congress",
    "public_notice_or_comment": r"public comment|notice and comment|opportunity for comment|"
                                r"publish in the Federal Register|public notice|make (?:publicly )?available",
    "permit_or_authorization": r"\bpermit\b|authorization|certification|license|right-of-way",
    "consultation": r"consultation|consult with|biological opinion|section 7",
    "historic_preservation_review": r"section 106|historic propert|State historic preservation officer",
    "cost_allocation_or_rates": r"cost allocation|allocate(?:d)? (?:the )?costs?|rates? and charges|tariff",
    "transmission_planning_or_siting": r"transmission (?:planning|facilit|line|project|siting)|"
                                       r"interregional|backstop siting|national interest",
    "leasing": r"\blease|leasing|lease sale",
    "funding_or_appropriation": r"authorized to be appropriated|appropriat|fee\b|fees\b",
    "data_or_dashboard": r"dashboard|database|data\b|publicly available|website",
    "waiver_or_exemption": r"waive|waiver|exempt",
    "dispute_resolution_or_elevation": r"dispute|elevat|resolution process",
    "deadline_enforcement": r"missed deadline|fail(?:s|ed|ure)? to (?:meet|complete|issue|act)",
    "tribal_consultation": r"Indian tribe|tribal",
}
MECH_RES = {k: re.compile(v, re.I) for k, v in MECHANISMS.items()}


def mechanisms(units):
    rows = []
    for u in units:
        if u["level"] in ("division", "title", "subtitle"):
            continue
        t = u["header"] + " — " + u["own_text"]
        for k, rx in MECH_RES.items():
            m = rx.search(t)
            if m:
                rows.append({
                    "unit_id": u["unit_id"],
                    "citation": u["citation"],
                    "in_quoted_block": u["in_quoted_block"],
                    "quoted_block_host": u["quoted_block_host"],
                    "category": k,
                    "trigger": norm(m.group(0)),
                    "header": u["header"],
                    "own_text": u["own_text"],
                })
    return rows


def sections_summary(units, defs, dls, mechs):
    """One row per section of the Act, with everything beneath it (inserted
    text included) attributed to it."""
    import collections

    def act_sec(x):
        if x["in_quoted_block"] == "no":
            return x["section"]
        return x["quoted_block_host"].split("(")[0].replace("Sec. ", "").split(" ")[0]

    uid2sec = {x["unit_id"]: act_sec(x) for x in units
               if x["level"] not in ("division", "title", "subtitle")}

    def count(rows):
        return collections.Counter(uid2sec.get(r["unit_id"], "") for r in rows)

    cu, cd, cdl = count(units), count(defs), count(dls)
    words, cats, tgts = collections.Counter(), collections.defaultdict(set), collections.defaultdict(set)
    for x in units:
        sec = uid2sec.get(x["unit_id"])
        if sec is None:
            continue
        words[sec] += len(x["own_text"].split())
        if x["amended_target"]:
            tgts[sec].add(x["amended_target"])
    for r in mechs:
        cats[uid2sec.get(r["unit_id"], "")].add(r["category"])
    out = []
    for x in units:
        if x["level"] != "section" or x["in_quoted_block"] != "no":
            continue
        n = x["section"]
        out.append({
            "section": n, "division": x["division"], "title": x["title"],
            "subtitle": x["subtitle"], "header": x["header"], "unit_id": x["unit_id"],
            "words": words[n], "units": cu[n], "definitions": cd[n],
            "time_periods": cdl[n], "mechanism_categories": "; ".join(sorted(cats[n])),
            "amends": "; ".join(sorted(tgts[n])), "usc_refs": x["usc_refs"],
        })
    return out


def write(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main(xml_path, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    root = ET.parse(xml_path).getroot()
    body = root.find("legis-body")
    w = Walker()
    w.walk(body, {"division": "", "title": "", "subtitle": "", "sub": []})
    assign_ids(w.units)
    by_xml = {u["xml_id"]: u for u in w.units if u["xml_id"]}
    defs = definitions(body, by_xml)
    dls = deadlines(w.units)
    mechs = mechanisms(w.units)
    write(out / "units.csv", w.units)
    write(out / "definitions.csv", defs)
    write(out / "deadlines.csv", dls)
    write(out / "mechanisms.csv", mechs)
    write(out / "sections.csv", sections_summary(w.units, defs, dls, mechs))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
