"""Export JLCPCB fab files from a routed board: gerbers, drill, BOM, CPL."""
import sys, os, csv, collections, zipfile, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design
LCSC = {p.ref: p.props.get('LCSC', '') for p in design.D.all_parts}
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
b = pcbnew.LoadBoard(src)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
gdir = os.path.join(out, 'gerbers'); os.makedirs(gdir, exist_ok=True)
pc = pcbnew.PLOT_CONTROLLER(b); po = pc.GetPlotOptions()
po.SetOutputDirectory(gdir); po.SetPlotFrameRef(False); po.SetUseGerberProtelExtensions(True)
po.SetCreateGerberJobFile(False); po.SetUseGerberX2format(False); po.SetIncludeGerberNetlistInfo(False)
po.SetSubtractMaskFromSilk(True); po.SetUseAuxOrigin(False); po.SetPlotValue(False); po.SetPlotReference(True)
po.SetDrillMarksType(pcbnew.DRILL_MARKS_NO_DRILL_SHAPE) if hasattr(pcbnew,'DRILL_MARKS_NO_DRILL_SHAPE') else None
layers = [(pcbnew.F_Cu,'F_Cu'),(pcbnew.In1_Cu,'In1_Cu'),(pcbnew.In2_Cu,'In2_Cu'),(pcbnew.In3_Cu,'In3_Cu'),(pcbnew.In4_Cu,'In4_Cu'),(pcbnew.B_Cu,'B_Cu'),
          (pcbnew.F_SilkS,'F_Silkscreen'),(pcbnew.B_SilkS,'B_Silkscreen'),(pcbnew.F_Mask,'F_Mask'),(pcbnew.B_Mask,'B_Mask'),
          (pcbnew.F_Paste,'F_Paste'),(pcbnew.B_Paste,'B_Paste'),(pcbnew.Edge_Cuts,'Edge_Cuts')]
for lay, name in layers:
    pc.SetLayer(lay); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_GERBER, name); pc.PlotLayer()
pc.ClosePlot()
dw = pcbnew.EXCELLON_WRITER(b); dw.SetOptions(False, True, b.GetDesignSettings().GetAuxOrigin(), False)
dw.SetFormat(True); dw.CreateDrillandMapFilesSet(gdir, True, False)
z = zipfile.ZipFile(os.path.join(out, 'sonos-brain-rev1-gerbers.zip'), 'w', zipfile.ZIP_DEFLATED)
for f in sorted(os.listdir(gdir)): z.write(os.path.join(gdir, f), f)
z.close()
# BOM + CPL (JLCPCB format); everything is on F side
# JLC model orientation corrections (checked in JLC's placement preview)
ROT_FIX = {'PinSocket_2x16_P2.00mm_Vertical_SMD': -90, 'Molex_PicoBlade_53261-1071_1x10-1MP_P1.25mm_Horizontal': 90}
ROT_PREFIX = [('SOIC-', -90), ('SSOP-', -90), ('TSSOP-', -90), ('SOT-23', 180), ('SOT-363', 180)]
bom = collections.OrderedDict(); rows = []; VAL = {}
for m in sorted(b.GetFootprints(), key=lambda m: m.GetReference()):
    ref = m.GetReference()
    if ref.startswith(('H', '#', 'TP')) or ref == 'J3' or m.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM: continue
    lcsc = LCSC.get(ref, '')
    fp = m.GetFPID().GetLibItemName().wx_str()
    key = lcsc or (m.GetValue(), fp)
    VAL.setdefault(key, (m.GetValue().split('(')[0].strip(), fp, lcsc))
    bom.setdefault(key, []).append(ref)
    p = m.GetPosition()
    fix = ROT_FIX.get(fp)
    if fix is None: fix = next((v for k, v in ROT_PREFIX if fp.startswith(k)), 0)
    rot = (m.GetOrientationDegrees() + fix) % 360
    rows.append([ref, m.GetValue(), fp, '%.3fmm' % (p.x / 1e6), '%.3fmm' % (-p.y / 1e6), 'Top' if m.GetLayer() == pcbnew.F_Cu else 'Bottom', '%.1f' % rot])
with open(os.path.join(out, 'bom_jlc.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for k, refs in bom.items():
        v, fp, l = VAL[k]; w.writerow([v, ','.join(refs), fp, l])
with open(os.path.join(out, 'cpl_jlc.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Val', 'Package', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    w.writerows(rows)
missing = [refs for k, refs in bom.items() if not VAL[k][2]]
print('bom lines', len(bom), 'placed', len(rows), 'no LCSC:', missing)
