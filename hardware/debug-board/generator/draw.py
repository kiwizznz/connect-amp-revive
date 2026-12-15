"""Drawing helpers that also record what each connection is meant to be.

Every call that draws a wire, label or power symbol also records the intended
connectivity (union-find over part pins, wire nodes and net names). After KiCad
exports its netlist, netcheck.py compares KiCad's nets with this intent, so a wire
that misses a pin, or two nets that touch by accident, show up as errors.
"""
import json
import math

import kisch
from kisch import rot

_parent = {}
PARTS = []
NC = set()
ROLES = {}
COUNT = {}
RESERVED = set()     # refs given by hand somewhere; the auto-numbering skips them
FIXED_REFS = {}      # role -> reference, so the main parts keep their names from revision to revision
USED = set()
POWER_SYMS = {"GND", "+5V", "+3V3"}


def _find(k):
    _parent.setdefault(k, k)
    while _parent[k] != k:
        _parent[k] = _parent[_parent[k]]
        k = _parent[k]
    return k


def union(a, b):
    if a is None or b is None:
        return
    ra, rb = _find(a), _find(b)
    if ra != rb:
        _parent[ra] = rb


def pinkey(ref, num):
    return ("pin", ref, str(num))


def netkey(name):
    return ("net", name)


class Node:
    n = 0

    def __init__(self, xy):
        Node.n += 1
        self.key = ("node", Node.n)
        self.xy = (round(xy[0], 2), round(xy[1], 2))
        _find(self.key)


def _is_pinref(item):
    return isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], kisch.Placed)


def xy_of(item):
    if isinstance(item, Node):
        return item.xy
    if _is_pinref(item):
        return item[0].pin(item[1])
    return (round(item[0], 2), round(item[1], 2))


def key_of(item):
    if isinstance(item, Node):
        return item.key
    if _is_pinref(item):
        return pinkey(item[0].ref, item[1])
    return None


def outward(part, num):
    """Unit vector (screen) pointing away from the symbol body at this pin."""
    p = part.pins[str(num)]
    a = math.radians(p["ang"])
    dx, dy = rot(-math.cos(a), -math.sin(a), part.r)
    return (int(round(dx)), int(round(dy)))


def label_ang(d):
    return {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[d]


def side_name(d):
    return {(1, 0): "right", (-1, 0): "left", (0, -1): "up", (0, 1): "down"}[d]


class Sheet(kisch.Sheet):
    # ---------------------------------------------------------------- parts
    def P(self, lib, prefix, value, fp, x, y, r=0, dnp=False, lcsc=None, mpn=None, ref=None,
          ref_at=None, val_at=None, role=None, in_bom=True, extra=None):
        if ref is None and role in FIXED_REFS:
            ref = FIXED_REFS[role]
        if ref is None:
            while True:
                COUNT[prefix] = COUNT.get(prefix, 0) + 1
                ref = f"{prefix}{COUNT[prefix]}"
                if ref not in RESERVED and ref not in USED:
                    break
        assert ref not in USED, f"reference {ref} used twice"
        USED.add(ref)
        fields = {}
        if lcsc:
            fields["LCSC"] = lcsc
        if mpn:
            fields["MPN"] = mpn
        if extra:
            fields.update(extra)
        p = self.part(lib, ref, value, fp, x, y, r, dnp, fields, ref_at, val_at)
        p.in_bom = in_bom
        # pins stacked at one spot (module GND, USB-C VBUS/GND) are joined by KiCad
        spots = {}
        for num, pd in p.pins.items():
            spots.setdefault((pd["x"], pd["y"]), []).append(num)
        for nums in spots.values():
            for n in nums[1:]:
                union(pinkey(ref, nums[0]), pinkey(ref, n))
        for num in p.pins:
            _find(pinkey(ref, num))
        PARTS.append(p)
        if role:
            assert role not in ROLES, role
            ROLES[role] = ref
        return p

    # ---------------------------------------------------------------- connections
    def N(self, xy, j=False):
        n = Node(xy)
        if j:
            self.junction(n.xy)
        return n

    def W(self, *items):
        """Wire through the items in order (pins, nodes or bare bend points); joins all
        pins and nodes among them."""
        self.wire(*[xy_of(i) for i in items])
        keys = [key_of(i) for i in items if key_of(i) is not None]
        for k in keys[1:]:
            union(keys[0], k)

    def T(self, a, b):
        """Two items that sit on the same spot (e.g. a pin on a wire end): join them, no wire."""
        assert xy_of(a) == xy_of(b), (xy_of(a), xy_of(b))
        union(key_of(a), key_of(b))

    def L(self, item, net, ang=0):
        self.label(xy_of(item), net, ang)
        union(key_of(item), netkey(net))

    def PW(self, item, name, side=None):
        side = side or {"GND": "down"}.get(name, "up")
        self.power(xy_of(item), name, side)
        if name != "PWR_FLAG":
            union(key_of(item), netkey(name))

    def NCP(self, part, num, note=None):
        xy = part.pin(num)
        self.nc(xy)
        NC.add(pinkey(part.ref, num))
        if note:
            self.text((xy[0] + 2.54, xy[1] - 0.9), note, 1.27)

    def stub(self, part, num, net, L=5.08, ang=None, side=None):
        """Short wire straight out of a pin, ending in a label or power symbol."""
        x, y = part.pin(num)
        d = outward(part, num)
        e = (round(x + d[0] * L, 2), round(y + d[1] * L, 2))
        if L:
            self.wire((x, y), e)
        if net in POWER_SYMS:
            if side is None:
                side = "down" if net == "GND" else "up"
            self.power(e, net, side)
        else:
            self.label(e, net, label_ang(d) if ang is None else ang)
        union(pinkey(part.ref, num), netkey(net))
        return e


# ---------------------------------------------------------------- intent export
def export(path_intent, path_roles):
    groups = {}
    for k in list(_parent):
        groups.setdefault(_find(k), []).append(k)
    out = []
    covered = set()
    for root, members in groups.items():
        pins = sorted([m[1], m[2]] for m in members if m[0] == "pin")
        nets = sorted({m[1] for m in members if m[0] == "net"})
        if len(nets) > 1:
            raise SystemExit(f"intent error: nets {nets} joined")
        if not pins:
            continue
        for r, n in pins:
            covered.add((r, n))
        out.append({"net": nets[0] if nets else None, "pins": pins})
    nc = sorted([k[1], k[2]] for k in NC)
    loose = []
    for p in PARTS:
        for num in p.pins:
            k = (p.ref, num)
            grp = [g for g in out if [p.ref, num] in g["pins"]]
            alone = grp and len(grp[0]["pins"]) == 1 and grp[0]["net"] is None
            if alone and [p.ref, num] not in nc:
                loose.append(f"{p.ref}.{num}")
    if loose:
        raise SystemExit("intent error: pins with no connection and no NC flag: " + ", ".join(loose))
    out = [g for g in out if not (len(g["pins"]) == 1 and g["net"] is None)]
    parts = {p.ref: {"lib": p.lib_id, "value": p.value, "dnp": p.dnp, "fields": p.fields,
                     "in_bom": getattr(p, "in_bom", True), "fp": p.fp} for p in PARTS}
    json.dump({"groups": out, "nc": nc, "parts": parts}, open(path_intent, "w"), indent=1)
    json.dump(ROLES, open(path_roles, "w"), indent=1, sort_keys=True)
    return len(out)
