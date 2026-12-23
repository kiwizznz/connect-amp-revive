"""Project footprints that KiCad's library doesn't have.

    python3 footprints.py ../kicad/debugboard.pretty

BoxHeader_2x16_P2.00mm_Vertical: a keyed 2.0 mm 2x16 IDC box header (DC3 style, body 39.4 x 6.4 mm).
KiCad 7 only has 2.54 mm IDC headers, so this one starts from the plain 2.0 mm pin header and adds
the shroud outline, the key notch (on the odd-pin side, as KiCad draws its 2.54 mm IDC headers) and
a pin 1 arrow. A plain 2.0 mm 2x16 pin header fits the same holes. Pads are 1.25 mm (0.8 mm drill)
so a 0.25 mm track passes between two pads with 0.2 mm clearance.

ESP32-S3-DevKitC-1_Socket: two 1x22 2.54 mm female headers for a plug-in ESP32-S3-DevKitC-1 v1.1,
22.86 mm (0.9 in) apart (Espressif's drawing: board 25.4 x 62.87 mm, each row 1.27 mm in from its long
edge). Drawn in board orientation: pads 1-22 (the DevKit's J1) along the bottom row from the antenna
end on the left, pads 23-44 (its J3) along the top row. The courtyard covers only the two header
strips: the DevKit stands 8.5 mm up on its sockets, so low SMD parts may sit underneath it.
"""
import os
import re
import sys
import uuid

import pcbnew

MM = pcbnew.FromMM
V = pcbnew.VECTOR2I


def line(m, a, b, layer, w):
    s = pcbnew.FP_SHAPE(m, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart0(V(MM(a[0]), MM(a[1])))
    s.SetEnd0(V(MM(b[0]), MM(b[1])))
    s.SetLayer(layer)
    s.SetWidth(MM(w))
    s.SetDrawCoord()
    m.Add(s)


def poly(m, pts, layer, w, closed=True):
    pts = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(pts, pts[1:]):
        line(m, a, b, layer, w)


def box_header_2x16():
    m = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Connector_PinHeader_2.00mm.pretty",
                             "PinHeader_2x16_P2.00mm_Vertical")
    for g in list(m.GraphicalItems()):
        if g.GetClass() == "FP_SHAPE":
            m.Remove(g)
    for p in m.Pads():
        p.SetSize(V(MM(1.25), MM(1.25)))
    m.SetFPID(pcbnew.LIB_ID("debugboard", "BoxHeader_2x16_P2.00mm_Vertical"))
    m.SetValue("BoxHeader_2x16_P2.00mm_Vertical")
    m.SetDescription("Keyed 2.0 mm pitch 2x16 IDC box header (shrouded), vertical, THT. "
                     "Body 39.4 x 6.4 mm, key notch on the odd-pin side. A plain 2x16 2.0 mm pin header fits too.")
    m.SetKeywords("IDC box header shrouded 2.0mm 2x16 32 pin keyed")
    # pins: odd at x = 0, even at x = 2, rows 2.0 mm apart from y = 0 to 30
    x0, x1, y0, y1 = -2.2, 4.2, -4.7, 34.7
    nt0, nt1, nd = 13.0, 17.0, 0.9       # key notch: 4 mm wide, centred, on the odd-pin side
    for layer, w, g in ((pcbnew.F_SilkS, 0.12, 0.11), (pcbnew.F_Fab, 0.1, 0.0)):
        a0, a1, b0, b1 = x0 - g, x1 + g, y0 - g, y1 + g
        poly(m, [(a0, nt1), (a0, b1), (a1, b1), (a1, b0), (a0, b0), (a0, nt0)], layer, w, closed=False)
        poly(m, [(a0, nt0), (a0 + nd, nt0), (a0 + nd, nt1), (a0, nt1)], layer, w, closed=False)
    # pin 1 arrow outside the body
    poly(m, [(-3.4, -0.5), (-2.7, 0.0), (-3.4, 0.5)], pcbnew.F_SilkS, 0.12)
    poly(m, [(x0 - 0.5, y0 - 0.5), (x1 + 0.5, y0 - 0.5), (x1 + 0.5, y1 + 0.5), (x0 - 0.5, y1 + 0.5)],
         pcbnew.F_CrtYd, 0.05)
    m.Reference().SetPosition(V(MM(1.0), MM(-5.8)))
    m.Value().SetPosition(V(MM(1.0), MM(35.8)))
    m.Value().SetLayer(pcbnew.F_Fab)
    return m


def devkit_socket():
    m = pcbnew.FOOTPRINT(None)
    name = "ESP32-S3-DevKitC-1_Socket"
    m.SetFPID(pcbnew.LIB_ID("debugboard", name))
    m.SetValue(name)
    m.SetDescription("Two 1x22 2.54 mm female headers for a plug-in Espressif ESP32-S3-DevKitC-1 v1.1 "
                     "(rows 22.86 mm apart). Pads 1-22 = its J1 header, 23-44 = its J3 header.")
    m.SetKeywords("ESP32-S3 DevKitC-1 socket female header 2x22 plug-in")
    m.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    P, ROW = 2.54, 22.86
    for row, (y, first) in enumerate(((0.0, 1), (-ROW, 23))):
        for i in range(22):
            pad = pcbnew.PAD(m)
            pad.SetNumber(str(first + i))
            pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            pad.SetShape(pcbnew.PAD_SHAPE_RECT if first + i == 1 else pcbnew.PAD_SHAPE_CIRCLE)
            pad.SetSize(V(MM(1.7), MM(1.7)))
            pad.SetDrillSize(V(MM(1.0), MM(1.0)))
            pad.SetLayerSet(pcbnew.PAD.PTHMask())
            pad.SetPos0(V(MM(i * P), MM(y)))
            pad.SetPosition(V(MM(i * P), MM(y)))
            m.Add(pad)
    x0, x1 = -1.27, 21 * P + 1.27
    for y in (0.0, -ROW):
        for layer, w, g in ((pcbnew.F_SilkS, 0.12, 0.11), (pcbnew.F_Fab, 0.1, 0.0)):
            poly(m, [(x0 - g, y - 1.27 - g), (x1 + g, y - 1.27 - g), (x1 + g, y + 1.27 + g), (x0 - g, y + 1.27 + g)], layer, w)
        poly(m, [(x0 - 0.5, y - 1.77), (x1 + 0.5, y - 1.77), (x1 + 0.5, y + 1.77), (x0 - 0.5, y + 1.77)],
             pcbnew.F_CrtYd, 0.05)
    # the DevKit itself (fab layer): its board is not centred on its pins (~1.5 mm before pin 1, ~8.5 mm past
    # pin 22, where the USB ports are), and the module's antenna sticks out ~7.5 mm before pin 1. Pin-1 mark
    # on the silkscreen.
    e0, e1 = -1.5, 61.4
    poly(m, [(e0, -ROW - 1.27), (e1, -ROW - 1.27), (e1, 1.27), (e0, 1.27)], pcbnew.F_Fab, 0.1)
    poly(m, [(-7.5, -ROW / 2 - 9.0), (e0, -ROW / 2 - 9.0), (e0, -ROW / 2 + 9.0), (-7.5, -ROW / 2 + 9.0)], pcbnew.F_Fab, 0.1)
    poly(m, [(-1.27, 2.0), (-1.27, 2.8), (1.27, 2.8)], pcbnew.F_SilkS, 0.12, closed=False)
    m.Reference().SetPosition(V(MM(26.67), MM(-ROW / 2)))
    m.Reference().SetLayer(pcbnew.F_Fab)
    m.Value().SetPosition(V(MM(26.67), MM(-ROW / 2 + 2.0)))
    m.Value().SetLayer(pcbnew.F_Fab)
    return m


if __name__ == "__main__":
    lib = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "../kicad/debugboard.pretty")
    os.makedirs(lib, exist_ok=True)
    for m, fname in ((box_header_2x16(), "BoxHeader_2x16_P2.00mm_Vertical"),
                     (devkit_socket(), "ESP32-S3-DevKitC-1_Socket")):
        pcbnew.FootprintSave(lib, m)
        f = os.path.join(lib, fname + ".kicad_mod")
        n = iter(range(10 ** 6))
        seed = "connect-amp-revive/debugboard/fp/" + ("" if fname.startswith("BoxHeader") else fname + "/")
        txt = re.sub(r"\(tstamp [0-9a-f-]+\)", lambda _: "(tstamp %s)" % uuid.uuid5(
            uuid.NAMESPACE_URL, seed + str(next(n))), open(f).read())
        open(f, "w").write(txt)        # stable tstamps, so a rebuild doesn't change the file
        print("wrote", f)
