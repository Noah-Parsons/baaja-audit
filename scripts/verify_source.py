"""Confirm that the Senate-passed engrossed amendment and the enrolled bill
carry the same text, word for word.

Usage: python -I verify_source.py <eas.xml> <enr.xml>
Exits 0 if identical, 1 otherwise (printing the first differences).
"""
import difflib
import re
import sys
import xml.etree.ElementTree as ET


def words(root):
    out = []
    for s in root.iter("section"):
        out.extend(re.sub(r"\s+", " ", " ".join(s.itertext())).split())
    return out


def main(eas_path, enr_path):
    eas = ET.parse(eas_path).getroot().find("engrossed-amendment-body").find("amendment")
    enr = ET.parse(enr_path).getroot().find("legis-body")
    a, b = words(eas), words(enr)
    print(f"engrossed amendment: {len(a)} words; enrolled: {len(b)} words")
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
           if o[0] != "equal"]
    if not ops:
        print("identical")
        return 0
    for tag, i1, i2, j1, j2 in ops[:20]:
        print(tag, " ".join(a[i1:i2]), "->", " ".join(b[j1:j2]))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
