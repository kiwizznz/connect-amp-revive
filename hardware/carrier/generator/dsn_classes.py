"""Moves the power nets into the DSN's Power class (0.4 mm tracks) before Freerouting.
KiCad 7's Python API can't assign net-class patterns, so the DSN is patched instead.

    python3 dsn_classes.py board.dsn
"""
import re
import sys

POWER = ["+3V3", "+5V", "+5V_HDR", '"Net-(D1-A)"', '"Net-(D3-A)"']
p = sys.argv[1]
s = open(p).read()
a = s.index("(class kicad_default")
b = s.index("(circuit", a)
head = s[a:b]
for n in POWER:
    head = re.sub(r"(?<=[\s])" + re.escape(n) + r"(?=[\s])", "", head)
s = s[:a] + head + s[b:]
# GND stays in the routing so the router ties every fan-out via together (the pours come on top)
s = s.replace("(class Power\n", "(class Power " + " ".join(POWER) + "\n", 1)
# pre-routes (GND fan-out, USB-C fan-out) are fixed: the router builds on them
s = s.replace("(type route)", "(type fix)")
open(p, "w").write(s)
print("power nets moved to class Power")
