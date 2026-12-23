"""Bill of materials from the generator's part record (../kicad/intent.json).

    python3 bom.py ../kicad/intent.json ../debugboard-revB2-bom.csv

One row per (value, footprint, LCSC, fitted), with the maker and maker part number from parts.py
so any assembler can source the parts. DNP rows are listed so the pads are known, with Qty 0.
Test points and mounting holes (not in the BOM) are left out.

fab.py also calls assembly_rows() for the assembler-neutral BOM in ../fab (PCBWay's column names).
"""
import csv
import json
import re
import sys

from parts import PARTS, GENERIC, DEVKIT_SOCKET, DEVKIT_NOTE

THT_FP = ("PinHeader", "BoxHeader", "TerminalBlock", "DevKitC-1_Socket")


def natural(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def kind(fp):
    return "THT" if any(k in fp for k in THT_FP) else "SMD"


def groups(src):
    """[(value, footprint, lcsc, notes, fitted, refs)] in a stable order: fitted first, by reference."""
    parts = json.load(open(src))["parts"]
    rows = {}
    for ref, p in parts.items():
        if not p["in_bom"]:
            continue
        f = p["fields"]
        lcsc = f.get("LCSC", "")
        if ref == "U1":
            lcsc = DEVKIT_SOCKET
        key = (p["value"], p["fp"].split(":")[-1], lcsc, f.get("MPN", ""), not p["dnp"])
        rows.setdefault(key, []).append(ref)
    out = []
    for (value, fp, lcsc, notes, fitted), refs in rows.items():
        refs.sort(key=natural)
        out.append((value, fp, lcsc, notes, fitted, refs))
    out.sort(key=lambda r: (not r[4], natural(r[5][0])))
    return out


def maker(lcsc, fp):
    """(manufacturer, part number, description) for a row."""
    if lcsc in PARTS:
        return PARTS[lcsc]
    return ("any", "", GENERIC.get(fp, ""))


def per_board(refs):
    """Physical parts per board: U1 is two 1x22 female headers."""
    return sum(2 if r == "U1" else 1 for r in refs)


def main(src, out):
    table = []
    for value, fp, lcsc, notes, fitted, refs in groups(src):
        mk, mpn, desc = maker(lcsc, fp)
        if refs == ["U1"]:
            notes = DEVKIT_NOTE
        table.append({"Qty": per_board(refs) if fitted else 0, "Value": value, "Designators": " ".join(refs),
                      "Footprint": fp, "Type": kind(fp), "Manufacturer": mk, "MPN": mpn,
                      "LCSC": lcsc or "any", "Description": desc, "Notes": notes,
                      "Fitted": "yes" if fitted else "no (DNP pad)"})
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    fitted = sum(r["Qty"] for r in table)
    print(f"wrote {out}: {len(table)} lines, {fitted} fitted parts")


def assembly_rows(src):
    """Rows for an assembler's BOM, PCBWay's template columns. Every fitted part is assembled,
    through-hole connectors included (Type THT, with a note). U1 is listed as its two sockets U1A
    (DevKit pads 1-22) and U1B (pads 23-44), as in the centroid file. DNP pads are left out, so every
    designator here has a line in the centroid file (an assembler rejects or warns about BOM parts
    with no position); the full BOM still lists them."""
    rows = []
    item = 0
    for value, fp, lcsc, notes, fitted, refs in groups(src):
        mk, mpn, desc = maker(lcsc, fp)
        t = kind(fp)
        if not fitted:
            continue
        if refs == ["U1"]:
            refs = ["U1A", "U1B"]
            note = ("Two 1x22 female headers (U1A, U1B), 22.86 mm apart, for a plug-in ESP32-S3-DevKitC-1 "
                    "(not supplied). Through-hole: please fit and solder")
        elif t == "THT":
            note = "Through-hole: please fit and solder"
        else:
            note = ""
        item += 1
        rows.append({"Item #": item, "Designator": ",".join(refs), "Qty": per_board(refs),
                     "Manufacturer": mk, "Mfg Part #": mpn,
                     "Description / Value": f"{value}: {desc}" if desc and value not in desc else (desc or value),
                     "Package/Footprint": fp, "Type": t, "Your Instructions / Notes": note,
                     "LCSC Part #": lcsc})
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:3])
