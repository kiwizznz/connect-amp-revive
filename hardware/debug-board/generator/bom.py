"""Bill of materials from the generator's part record (../kicad/intent.json).

    python3 bom.py ../kicad/intent.json ../debugboard-revB-bom.csv

One row per (value, footprint, LCSC, MPN, fitted). DNP rows are listed so the pads are
known, with Qty 0. Test points and mounting holes (not in the BOM) are left out.
"""
import csv
import json
import re
import sys


def natural(ref):
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def main(src, out):
    parts = json.load(open(src))["parts"]
    rows = {}
    for ref, p in parts.items():
        if not p["in_bom"]:
            continue
        f = p["fields"]
        key = (p["value"], p["fp"].split(":")[-1], f.get("LCSC", ""), f.get("MPN", ""), not p["dnp"])
        rows.setdefault(key, []).append(ref)
    table = []
    for (value, fp, lcsc, mpn, fitted), refs in rows.items():
        refs.sort(key=natural)
        table.append({"Qty": len(refs) if fitted else 0, "Value": value, "Designators": " ".join(refs),
                      "Footprint": fp, "LCSC": lcsc or "pick at order time", "MPN / notes": mpn,
                      "Fitted": "yes" if fitted else "no (DNP pad)"})
    table.sort(key=lambda r: (r["Fitted"] != "yes", natural(r["Designators"].split()[0])))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    fitted = sum(r["Qty"] for r in table)
    print(f"wrote {out}: {len(table)} lines, {fitted} fitted parts")


if __name__ == "__main__":
    main(*sys.argv[1:3])
