"""Tiny KiCad 7 schematic generator: symbols with a label at every pin.
Usage: build a Design, add sheets/groups/parts, call write(dir)."""
import uuid, copy, re, os
from sexp import Sym, dump, find, find1, resolved, pins as sympins

def U(): return str(uuid.uuid4())
S = Sym
FONT = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]
FONT_HIDE = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], S('hide')]
POWER_SYMS = {'GND': ('power', 'GND', 270), '+3V3': ('power', '+3V3', 90), '+5V': ('power', '+5V', 90)}
PAGE_W, PAGE_H = 420, 297

def g(v):  # snap to 1.27 grid
    return round(v / 1.27) * 1.27

class Part:
    def __init__(self, lib_id, prefix, value, fp, nets, props=None, nc=(), unit=1):
        self.lib, self.name = lib_id.split(':')
        self.lib_id = lib_id; self.prefix = prefix; self.value = value; self.fp = fp
        self.nets = {str(k): v for k, v in nets.items()}; self.props = props or {}
        self.nc = set(str(x) for x in nc); self.unit = unit
        self.ref = None

class Design:
    def __init__(self, project, title):
        self.project = project; self.title = title
        self.sheets = []  # list of dict(name, file, items)
        self.counters = {}; self.symcache = {}; self.pwr = 0
        self.all_parts = []
    def sym(self, lib_id):
        if lib_id not in self.symcache:
            lib, name = lib_id.split(':')
            s = resolved(lib, name)
            self.symcache[lib_id] = (s, sympins(s))
        return self.symcache[lib_id]
    def sheet(self, name, fname):
        sh = dict(name=name, file=fname, groups=[])
        self.sheets.append(sh); self.cur = sh; return sh
    def group(self, title, note=None):
        gr = dict(title=title, note=note, parts=[])
        self.cur['groups'].append(gr); self.curg = gr; return gr
    def add(self, *a, ref=None, **k):
        p = Part(*a, **k)
        if ref:
            p.ref = ref
        else:
            n = self.counters.get(p.prefix, 0) + 1; self.counters[p.prefix] = n
            p.ref = '%s%d' % (p.prefix, n)
        self.curg['parts'].append(p); self.all_parts.append(p); return p

    # ---------- layout & emit ----------
    def _cell(self, p):
        s, pins = self.sym(p.lib_id)
        pins = [q for q in pins if q['unit'] in (0, p.unit) and not q['hidden']]
        xs = [0]; ys = [0]; top = -2.5; right_pins = False; vx = 0.0
        for q in pins:
            x, y = q['x'], -q['y']; ang = int(q['ang'])
            net = p.nets.get(q['num'])
            L = (len(net) * 1.05 + 4) if net else 2.5
            if net in POWER_SYMS: L = 6
            dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[ang]
            xs += [x, x + dx * L]; ys += [y, y + dy * L]
            if ang == 180: right_pins = True
            if ang in (90, 270): vx = max(vx, x)
            top = min(top, y + min(0, dy * L))
        tl = max(len(p.ref), len(p.value)) * 1.05
        if not right_pins:
            p.refpos = (vx + 2.2, -0.8, vx + 2.2, 1.2, 'left')
            xs.append(vx + 2.2 + tl)
        else:
            p.refpos = (min(xs) + 1, top - 3.2, min(xs) + 1, top - 1.2, 'left')
            ys.append(top - 4.5); xs.append(min(xs) + 1 + tl)
        xs += [-4, 4]; ys += [-4, 4]
        return min(xs), max(xs), min(ys), max(ys)

    def write(self, outdir):
        os.makedirs(outdir, exist_ok=True)
        self.root_uuid = U()
        pages = []  # (name, file, items)
        for sh in self.sheets:
            pages += self._layout(sh)
        # emit children
        sheet_entries = []
        for i, (name, fname, items) in enumerate(pages):
            su = U(); page_no = str(i + 2)
            self._emit_child(outdir, fname, name, items, su, page_no)
            sheet_entries.append((name, fname, su, page_no))
        self._emit_root(outdir, sheet_entries)
        return pages

    def _block(self, gr, maxw):
        parts = []; X = 0; Y = 0; rowh = 0; W = 0
        th = 6 + (4.5 if gr['note'] else 0)
        tw = len(gr['title']) * 1.9
        for p in gr['parts']:
            a, b, c, d = self._cell(p); w = b - a; h = d - c
            if X > 0 and X + w > maxw:
                X = 0; Y += rowh + 3; rowh = 0
            parts.append((p, X - a, th + Y - c))
            X += w + 3; rowh = max(rowh, h); W = max(W, X)
        W = max(W, min(tw, maxw) if not gr['note'] else maxw)
        return parts, W, th + Y + rowh

    def _layout(self, sh):
        pages = []; items = []; x0, y0 = 15.24, 22.86
        maxw = PAGE_W - 30; maxy = 255
        X, Y = x0, y0; rowh = 0; pn = 1
        def newpage():
            nonlocal items, X, Y, rowh, pn
            pages.append(('%s%s' % (sh['name'], '' if pn == 1 else ' (%d)' % pn),
                          sh['file'] if pn == 1 else sh['file'].replace('.kicad_sch', '_%d.kicad_sch' % pn), items))
            items = []; X, Y = x0, y0; rowh = 0; pn += 1
        for gr in sh['groups']:
            parts, w, h = self._block(gr, maxw)
            if X > x0 and X + w > x0 + maxw:
                X = x0; Y += rowh + 6; rowh = 0
            if Y > y0 and Y + h > maxy:
                newpage()
            items.append(('text', gr['title'], X, Y + 2, 2.2 if not gr['title'].startswith(('Header pin', 'Readback', 'Audio path')) else 1.6))
            if gr['note']:
                items.append(('text', gr['note'], X, Y + 6.5, 1.5))
            for p, dx, dy in parts:
                items.append(('part', p, g(X + dx), g(Y + dy)))
            X += w + 8; rowh = max(rowh, h)
        if items: newpage()
        return pages

    def _lib_symbols(self, used):
        out = [S('lib_symbols')]
        for lib_id in sorted(used):
            if lib_id.startswith('power:'):
                lib, name = lib_id.split(':'); s = copy.deepcopy(resolved(lib, name))
            else:
                s = copy.deepcopy(self.sym(lib_id)[0])
            s[1] = lib_id
            out.append(s)
        return out

    def _emit_child(self, outdir, fname, name, items, su, page_no):
        path = '/%s/%s' % (self.root_uuid, su)
        body = []; used = set()
        for it in items:
            if it[0] == 'text':
                _, t, x, y, sz = it
                body.append([S('text'), t, [S('at'), g(x), g(y), 0],
                             [S('effects'), [S('font'), [S('size'), sz, sz], S('bold') if sz > 2 else S('italic')], [S('justify'), S('left'), S('bottom')]],
                             [S('uuid'), U()]])
            else:
                _, p, X, Y = it
                s, pins = self.sym(p.lib_id); used.add(p.lib_id)
                props = [('Reference', p.ref), ('Value', p.value), ('Footprint', p.fp), ('Datasheet', '')]
                props += list(p.props.items())
                el = [S('symbol'), [S('lib_id'), p.lib_id], [S('at'), X, Y, 0], [S('unit'), p.unit],
                      [S('in_bom'), S('yes')], [S('on_board'), S('yes')], [S('dnp'), S('no')], [S('uuid'), U()]]
                for i, (k, v) in enumerate(props):
                    rp = p.refpos
                    if k == 'Reference': at = [S('at'), g(X + rp[0]) if False else X + rp[0], Y + rp[1], 0]; eff = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], [S('justify'), S('left')]]
                    elif k == 'Value': at = [S('at'), X + rp[2], Y + rp[3], 0]; eff = [S('effects'), [S('font'), [S('size'), 1.0, 1.0]], [S('justify'), S('left')]]
                    else: at = [S('at'), X, Y, 0]; eff = FONT_HIDE
                    el.append([S('property'), k, v, at, eff])
                for q in pins:
                    if q['unit'] in (0, p.unit): el.append([S('pin'), q['num'], [S('uuid'), U()]])
                el.append([S('instances'), [S('project'), self.project, [S('path'), path, [S('reference'), p.ref], [S('unit'), p.unit]]]])
                body.append(el)
                done = set()
                for q in pins:
                    if q['unit'] not in (0, p.unit) or q['hidden']: continue
                    key = (q['x'], q['y'])
                    px, py = X + q['x'], Y - q['y']
                    net = p.nets.get(q['num'])
                    if key in done: continue
                    done.add(key)
                    d = {0: 180, 180: 0, 90: 270, 270: 90}[int(q['ang'])]
                    if net is None:
                        if q['type'] == 'no_connect': continue
                        if q['num'] not in p.nc:
                            raise ValueError('%s pin %s (%s) unassigned' % (p.ref, q['num'], q['name']))
                        body.append([S('no_connect'), [S('at'), px, py], [S('uuid'), U()]])
                        continue
                    if net in POWER_SYMS:
                        lib, nm, base = POWER_SYMS[net]; used.add('power:' + nm)
                        self.pwr += 1; rot = (d - base) % 360
                        body.append([S('symbol'), [S('lib_id'), 'power:' + nm], [S('at'), px, py, rot], [S('unit'), 1],
                                     [S('in_bom'), S('no')], [S('on_board'), S('yes')], [S('dnp'), S('no')], [S('uuid'), U()],
                                     [S('property'), 'Reference', '#PWR%04d' % self.pwr, [S('at'), px, py, 0], FONT_HIDE],
                                     [S('property'), 'Value', nm, [S('at'), px, py + (3 if base == 270 else -3), 0], [S('effects'), [S('font'), [S('size'), 1.0, 1.0]], S('hide')] if net == 'GND' else [S('effects'), [S('font'), [S('size'), 1.0, 1.0]]]],
                                     [S('property'), 'Footprint', '', [S('at'), px, py, 0], FONT_HIDE],
                                     [S('property'), 'Datasheet', '', [S('at'), px, py, 0], FONT_HIDE],
                                     [S('pin'), '1', [S('uuid'), U()]],
                                     [S('instances'), [S('project'), self.project, [S('path'), path, [S('reference'), '#PWR%04d' % self.pwr], [S('unit'), 1]]]]])
                        continue
                    just = S('left') if d in (0, 90) else S('right')
                    body.append([S('global_label'), net, [S('shape'), S('passive')], [S('at'), px, py, d],
                                 [S('fields_autoplaced')],
                                 [S('effects'), [S('font'), [S('size'), 1.0, 1.0]], [S('justify'), just]],
                                 [S('uuid'), U()],
                                 [S('property'), 'Intersheetrefs', '${INTERSHEET_REFS}', [S('at'), px, py, 0], [S('effects'), [S('font'), [S('size'), 1.0, 1.0]], S('hide')]]])
        doc = [S('kicad_sch'), [S('version'), 20230121], [S('generator'), S('eeschema')], [S('uuid'), U()],
               [S('paper'), 'A3'],
               [S('title_block'), [S('title'), '%s - %s' % (self.title, name)], [S('rev'), '1'], [S('company'), 'Sonos ZP120 replacement brain']],
               self._lib_symbols(used)] + body
        open(os.path.join(outdir, fname), 'w').write(dump(doc) + '\n')

    def _emit_root(self, outdir, entries):
        body = []
        x, y = 25.4, 40.64
        for name, fname, su, page in entries:
            body.append([S('sheet'), [S('at'), x, y], [S('size'), 60.96, 12.7], [S('fields_autoplaced')],
                         [S('stroke'), [S('width'), 0.1524], [S('type'), S('solid')]], [S('fill'), [S('color'), 0, 0, 0, 0.0]],
                         [S('uuid'), su],
                         [S('property'), 'Sheetname', name, [S('at'), x, y - 0.7, 0], [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], [S('justify'), S('left'), S('bottom')]]],
                         [S('property'), 'Sheetfile', fname, [S('at'), x, y + 13.3, 0], [S('effects'), [S('font'), [S('size'), 1.27, 1.27]], [S('justify'), S('left'), S('top')]]],
                         [S('instances'), [S('project'), self.project, [S('path'), '/' + self.root_uuid, [S('page'), page]]]]])
            y += 20.32
            if y > 260: y = 40.64; x += 76.2
        for i, t in enumerate(self.root_notes):
            body.append([S('text'), t, [S('at'), 180, 40.64 + i * 0, 0], [S('effects'), [S('font'), [S('size'), 1.8, 1.8]], [S('justify'), S('left'), S('top')]], [S('uuid'), U()]])
        doc = [S('kicad_sch'), [S('version'), 20230121], [S('generator'), S('eeschema')], [S('uuid'), self.root_uuid],
               [S('paper'), 'A3'],
               [S('title_block'), [S('title'), self.title], [S('rev'), '1'], [S('company'), 'Sonos ZP120 replacement brain']],
               [S('lib_symbols')]] + body + [
               [S('sheet_instances'), [S('path'), '/', [S('page'), '1']]]]
        open(os.path.join(outdir, self.project + '.kicad_sch'), 'w').write(dump(doc) + '\n')
        pro = '{"meta":{"filename":"%s.kicad_pro","version":1},"sheets":[["%s",""]]}' % (self.project, self.root_uuid)
        open(os.path.join(outdir, self.project + '.kicad_pro'), 'w').write(pro + '\n')
