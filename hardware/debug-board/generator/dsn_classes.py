"""Moves the power and high-voltage nets into their DSN classes (design.NET_CLASSES) before Freerouting, and marks the
pre-routed copper (USB-C fan-out, GND fan-out vias) as fixed. KiCad 7's Python API can't assign
net-class patterns, so the exported DSN is patched instead.

    python3 dsn_classes.py board.dsn
    python3 dsn_classes.py board.dsn --keep-routes   (a second, finishing router pass: the earlier
                                                     pass's wires stay movable; locked tracks stay fixed)
"""
import re
import sys

from design import NET_CLASSES


def q(n):
    return f'"{n}"' if any(ch in n for ch in "()") else n


CLASSES = {c: [q(n) for n in nets] for c, (_, _, nets) in NET_CLASSES.items()}

p = sys.argv[1]
s = open(p).read()
a = s.index("(class kicad_default")
b = s.index("(circuit", a)
head = s[a:b]
for nets in CLASSES.values():
    for n in nets:
        head, k = re.subn(r"(?<=[\s])" + re.escape(n) + r"(?=[\s])", "", head)
        assert k == 1, n
s = s[:a] + head + s[b:]
for cname, nets in CLASSES.items():
    tag = f"(class {cname}\n"
    assert s.count(tag) == 1, cname
    s = s.replace(tag, f"(class {cname} " + " ".join(nets) + "\n", 1)
# GND stays in the routing so the router ties every fan-out via together (the pours come on top)
if "--keep-routes" not in sys.argv:
    s = s.replace("(type route)", "(type fix)")
open(p, "w").write(s)
print("power nets moved to classes", ", ".join(CLASSES))
