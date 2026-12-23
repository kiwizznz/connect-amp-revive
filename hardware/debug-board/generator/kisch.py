"""Small KiCad 7 schematic writer with explicit placement and real wires.

Coordinates are in mm on a 2.54 mm grid, screen orientation (y grows downward).
"""
import copy
import math
import os
import uuid

from design import DATE, REV
from sexp import Sym as S, dump, resolved, pins as sympins

PROJECT = "debugboard"
COMPANY = "connect-amp-revive: ESP32 debug board for the Sonos ZP120 / Connect:Amp"
ROOT_TITLE = f"ESP32 debug board, rev {REV}"


_UN = [0]


def U():
    """Deterministic UUIDs: the same design gives byte-identical files (clean diffs, and the
    PCB's footprint links to the schematic symbols survive a rebuild)."""
    _UN[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"connect-amp-revive/{PROJECT}/{_UN[0]}"))


def eff(size=1.27, hide=False, justify=None, bold=False, italic=False):
    f = [S("font"), [S("size"), size, size]]
    if bold:
        f.append(S("bold"))
    if italic:
        f.append(S("italic"))
    e = [S("effects"), f]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify.split()])
    if hide:
        e.append(S("hide"))
    return e


# ------------------------------------------------------------------ custom symbols
def box_symbol(name, ref, left, right, width=20.32, pitch=2.54, pin_types=None, desc=""):
    """left/right: lists of (number, name) or None (gap). Pins 2.54 apart, length 2.54."""
    pin_types = pin_types or {}
    n = max(len(left), len(right))
    h = (n - 1) * pitch
    y0 = round(h / 2 / 1.27) * 1.27
    body = [S("symbol"), f"{name}_0_1",
            [S("rectangle"), [S("start"), -width / 2, y0 + 2.54], [S("end"), width / 2, -y0 - 2.54],
             [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]]
    pinsx = [S("symbol"), f"{name}_1_1"]
    for side, lst in (("L", left), ("R", right)):
        for i, p in enumerate(lst):
            if not p:
                continue
            num, nm = p
            y = y0 - i * pitch
            x = -width / 2 - 2.54 if side == "L" else width / 2 + 2.54
            ang = 0 if side == "L" else 180
            pinsx.append([S("pin"), S(pin_types.get(num, "passive")), S("line"), [S("at"), round(x, 2), round(y, 2), ang],
                          [S("length"), 2.54], [S("name"), nm, eff(1.27)], [S("number"), str(num), eff(1.27)]])
    sym = [S("symbol"), name, [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
           [S("property"), "Reference", ref, [S("at"), -width / 2, y0 + 3.81, 0], eff(1.27, justify="left")],
           [S("property"), "Value", name, [S("at"), -width / 2, -y0 - 3.81, 0], eff(1.27, justify="left")],
           [S("property"), "Footprint", "", [S("at"), 0, 0, 0], eff(1.27, hide=True)],
           [S("property"), "Datasheet", "", [S("at"), 0, 0, 0], eff(1.27, hide=True)],
           [S("property"), "ki_description", desc, [S("at"), 0, 0, 0], eff(1.27, hide=True)],
           body, pinsx]
    return sym


CUSTOM = {}


def register(lib_id, sym):
    CUSTOM[lib_id] = sym


def get_symbol(lib_id):
    if lib_id in CUSTOM:
        s = copy.deepcopy(CUSTOM[lib_id])
    else:
        lib, name = lib_id.split(":")
        s = copy.deepcopy(resolved(lib, name))
    return s


_pincache = {}


def symbol_pins(lib_id):
    if lib_id not in _pincache:
        _pincache[lib_id] = sympins(get_symbol(lib_id))
    return _pincache[lib_id]


def write_library(path):
    lib = [S("kicad_symbol_lib"), [S("version"), 20220914], [S("generator"), S("debugboard_gen")]]
    for lib_id, s in CUSTOM.items():
        s = copy.deepcopy(s)
        s[1] = lib_id.split(":")[1]
        lib.append(s)
    open(path, "w").write(dump(lib) + "\n")


# ------------------------------------------------------------------ placed parts
def rot(dx, dy, r):
    """lib offset (y up) -> screen offset (y down) rotated r degrees CCW."""
    sx, sy = dx, -dy
    a = math.radians(r)
    c, s = round(math.cos(a)), round(math.sin(a))
    return sx * c + sy * s, -sx * s + sy * c


class Placed:
    def __init__(self, sch, lib_id, ref, value, fp, x, y, r, dnp, fields):
        self.sch, self.lib_id, self.ref, self.value, self.fp = sch, lib_id, ref, value, fp
        self.x, self.y, self.r, self.dnp, self.fields = x, y, r, dnp, fields
        self.pins = {p["num"]: p for p in symbol_pins(lib_id) if p["unit"] in (0, 1)}

    def pin(self, num):
        p = self.pins[str(num)]
        dx, dy = rot(p["x"], p["y"], self.r)
        return (round(self.x + dx, 2), round(self.y + dy, 2))


class Sheet:
    def __init__(self, name, fname, title):
        self.name, self.fname, self.title = name, fname, title
        self.items = []
        self.parts = []
        self.used = set()

    # -- parts
    def part(self, lib_id, ref, value, fp, x, y, r=0, dnp=False, fields=None, ref_at=None, val_at=None):
        p = Placed(self, lib_id, ref, value, fp, x, y, r, dnp, fields or {})
        p.ref_at, p.val_at = ref_at, val_at
        self.parts.append(p)
        self.used.add(lib_id)
        return p

    # -- graphics
    def wire(self, *pts):
        pts = [(round(a, 2), round(b, 2)) for a, b in pts]
        for a, b in zip(pts, pts[1:]):
            self.items.append([S("wire"), [S("pts"), [S("xy"), a[0], a[1]], [S("xy"), b[0], b[1]]],
                               [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), U()]])

    def junction(self, xy):
        xy = (round(xy[0], 2), round(xy[1], 2))
        self.items.append([S("junction"), [S("at"), xy[0], xy[1]], [S("diameter"), 0], [S("color"), 0, 0, 0, 0], [S("uuid"), U()]])

    def nc(self, xy):
        xy = (round(xy[0], 2), round(xy[1], 2))
        self.items.append([S("no_connect"), [S("at"), xy[0], xy[1]], [S("uuid"), U()]])

    def label(self, xy, net, ang=0):
        """Global label. ang 0 = body to the right, 180 = left, 90 = up, 270 = down."""
        just = "left" if ang in (0, 90) else "right"
        xy = (round(xy[0], 2), round(xy[1], 2))
        self.items.append([S("global_label"), net, [S("shape"), S("passive")], [S("at"), xy[0], xy[1], ang],
                           [S("fields_autoplaced")], eff(1.27, justify=just), [S("uuid"), U()],
                           [S("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [S("at"), xy[0], xy[1], 0],
                            eff(1.27, hide=True)]])

    def text(self, xy, s, size=1.524, bold=False):
        self.items.append([S("text"), s, [S("at"), xy[0], xy[1], 0], eff(size, justify="left top", bold=bold),
                           [S("uuid"), U()]])

    def power(self, xy, name, side="down"):
        """Power symbol at xy. side = where the symbol body sits relative to xy."""
        base = {"GND": "down", "+5V": "up", "+3V3": "up", "PWR_FLAG": "up"}[name]
        order = ["up", "left", "down", "right"]  # CCW
        r = ((order.index(side) - order.index(base)) % 4) * 90
        xy = (round(xy[0], 2), round(xy[1], 2))
        self.used.add("power:" + name)
        self.items.append(("power", name, xy, r))

    def split_tees(self):
        """KiCad 7's netlister only joins wires at endpoints: split any wire that another
        wire's endpoint (or a junction) lands on mid-segment."""
        def pts_of(it):
            p = it[1]
            return (p[1][1], p[1][2]), (p[2][1], p[2][2])
        wires = [it for it in self.items if isinstance(it, list) and it[0] == "wire"]
        ends = set()
        for w in wires:
            ends.update(pts_of(w))
        for it in self.items:
            if isinstance(it, list) and it[0] == "junction":
                ends.add((it[1][1], it[1][2]))
        out = []
        for it in self.items:
            if not (isinstance(it, list) and it[0] == "wire"):
                out.append(it)
                continue
            a, b = pts_of(it)
            cuts = []
            for e in ends:
                if e in (a, b):
                    continue
                if a[0] == b[0] == e[0] and min(a[1], b[1]) < e[1] < max(a[1], b[1]):
                    cuts.append(e)
                elif a[1] == b[1] == e[1] and min(a[0], b[0]) < e[0] < max(a[0], b[0]):
                    cuts.append(e)
            if not cuts:
                out.append(it)
                continue
            cuts.sort(key=lambda e: abs(e[0] - a[0]) + abs(e[1] - a[1]))
            seq = [a] + cuts + [b]
            for p, q in zip(seq, seq[1:]):
                out.append([S("wire"), [S("pts"), [S("xy"), p[0], p[1]], [S("xy"), q[0], q[1]]],
                            [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), U()]])
        self.items = out

    # -- emit
    def emit(self, outdir, root_uuid, sheet_uuid, page, counters):
        self.split_tees()
        path = f"/{root_uuid}/{sheet_uuid}"
        body = []
        for it in self.items:
            if isinstance(it, tuple) and it[0] == "power":
                _, name, (x, y), r = it
                counters["pwr"] += 1
                ref = "#PWR%03d" % counters["pwr"] if name != "PWR_FLAG" else "#FLG%03d" % counters["pwr"]
                hide_val = name == "GND"
                vx, vy = rot(0, 3.2 if name != "GND" else -3.2, r)
                body.append([S("symbol"), [S("lib_id"), "power:" + name], [S("at"), x, y, r], [S("unit"), 1],
                             [S("in_bom"), S("no")], [S("on_board"), S("yes")], [S("dnp"), S("no")], [S("uuid"), U()],
                             [S("property"), "Reference", ref, [S("at"), x, y, 0], eff(1.27, hide=True)],
                             [S("property"), "Value", name, [S("at"), round(x + vx, 2), round(y + vy, 2), 0], eff(1.27, hide=hide_val)],
                             [S("property"), "Footprint", "", [S("at"), x, y, 0], eff(1.27, hide=True)],
                             [S("property"), "Datasheet", "", [S("at"), x, y, 0], eff(1.27, hide=True)],
                             [S("pin"), "1", [S("uuid"), U()]],
                             [S("instances"), [S("project"), PROJECT, [S("path"), path, [S("reference"), ref], [S("unit"), 1]]]]])
            else:
                body.append(it)
        for p in self.parts:
            rx, ry = p.ref_at or (p.x + 2.54, p.y - 1.27)
            vx, vy = p.val_at or (p.x + 2.54, p.y + 1.27)
            props = [("Reference", p.ref, (rx, ry), False), ("Value", p.value, (vx, vy), False),
                     ("Footprint", p.fp, (p.x, p.y), True), ("Datasheet", "", (p.x, p.y), True)]
            for k, v in p.fields.items():
                props.append((k, v, (p.x, p.y), True))
            el = [S("symbol"), [S("lib_id"), p.lib_id], [S("at"), p.x, p.y, p.r], [S("unit"), 1],
                  [S("in_bom"), S("yes") if getattr(p, "in_bom", True) else S("no")], [S("on_board"), S("yes")],
                  [S("dnp"), S("yes") if p.dnp else S("no")],
                  [S("uuid"), U()]]
            for k, v, (x, y), hide in props:
                fa = p.r if p.r in (90, 270) else 0
                el.append([S("property"), k, v, [S("at"), x, y, fa], eff(1.27, hide=hide, justify="left")])
            for num in p.pins:
                el.append([S("pin"), num, [S("uuid"), U()]])
            el.append([S("instances"), [S("project"), PROJECT, [S("path"), path, [S("reference"), p.ref], [S("unit"), 1]]]])
            body.append(el)
        libs = [S("lib_symbols")]
        for lib_id in sorted(self.used):
            s = get_symbol(lib_id)
            s[1] = lib_id
            # nested unit symbols keep their own names (name_0_1 ...), KiCad accepts the bare name there
            libs.append(s)
        doc = [S("kicad_sch"), [S("version"), 20230121], [S("generator"), S("eeschema")], [S("uuid"), sheet_uuid],
               [S("paper"), "A3"],
               [S("title_block"), [S("title"), self.title], [S("date"), DATE], [S("rev"), REV],
                [S("company"), COMPANY],
                [S("comment"), 1, "Not affiliated with Sonos, Inc.  CERN-OHL-S-2.0"]],
               libs] + body
        open(os.path.join(outdir, self.fname), "w").write(dump(doc) + "\n")


def write_project(outdir, sheets, root_notes):
    os.makedirs(outdir, exist_ok=True)
    root_uuid = U()
    counters = {"pwr": 0}
    entries = []
    for i, sh in enumerate(sheets):
        su = U()
        sh.emit(outdir, root_uuid, su, str(i + 2), counters)
        entries.append((sh, su, str(i + 2)))
    body = []
    x, y = 30.48, 50.8
    for sh, su, page in entries:
        body.append([S("sheet"), [S("at"), x, y], [S("size"), 76.2, 12.7], [S("fields_autoplaced")],
                     [S("stroke"), [S("width"), 0.1524], [S("type"), S("solid")]], [S("fill"), [S("color"), 0, 0, 0, 0.0]],
                     [S("uuid"), su],
                     [S("property"), "Sheetname", sh.name, [S("at"), x, y - 0.7, 0], eff(1.524, justify="left bottom")],
                     [S("property"), "Sheetfile", sh.fname, [S("at"), x, y + 13.3, 0], eff(1.27, justify="left top")],
                     [S("instances"), [S("project"), PROJECT, [S("path"), "/" + root_uuid, [S("page"), page]]]]])
        y += 22.86
    ty = 50.8
    for t, size, bold in root_notes:
        body.append([S("text"), t, [S("at"), 130, ty, 0], eff(size, justify="left top", bold=bold), [S("uuid"), U()]])
        ty += size * 1.6 * (t.count("\n") + 1) + 2
    doc = [S("kicad_sch"), [S("version"), 20230121], [S("generator"), S("eeschema")], [S("uuid"), root_uuid],
           [S("paper"), "A3"],
           [S("title_block"), [S("title"), ROOT_TITLE], [S("date"), DATE],
            [S("rev"), REV], [S("company"), COMPANY],
            [S("comment"), 1, "Not affiliated with Sonos, Inc.  CERN-OHL-S-2.0"]],
           [S("lib_symbols")]] + body + [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]]
    open(os.path.join(outdir, PROJECT + ".kicad_sch"), "w").write(dump(doc) + "\n")
    return root_uuid
