import sys, collections
sys.path.insert(0,'/tmp/hw/gen')
from sexp import parse, find, find1
x=parse(open(sys.argv[1]).read())[0]
comps={}
for c in find(find1(x,'components'),'comp'):
    ref=find1(c,'ref')[1]; fp=find1(c,'footprint'); comps[ref]=dict(fp=fp[1] if fp else '', value=find1(c,'value')[1])
nets=[]
for n in find(find1(x,'nets'),'net'):
    name=find1(n,'name')[1]
    nodes=[(find1(d,'ref')[1],find1(d,'pin')[1],(find1(d,'pintype') or [0,'?'])[1]) for d in find(n,'node')]
    nets.append((name,nodes))
probs=0
for name,nodes in nets:
    real=[nd for nd in nodes if not nd[0].startswith('#')]
    types=[nd[2] for nd in nodes]
    if len(real)<2 and not name.startswith('unconnected'):
        print('SINGLE', name, nodes); probs+=1
    if any(t.startswith('power_in') for t in types) and not any(t.startswith('power_out') for t in types):
        print('UNDRIVEN POWER', name); probs+=1
    if sum(t.startswith('output') or t.startswith('power_out') for t in types)>1:
        print('MULTI DRIVER', name, [nd for nd in nodes if nd[2].startswith(('output','power_out'))]); probs+=1
print('nets',len(nets),'comps',len(comps),'problems',probs)
# footprint pad check
import pcbnew, os
pinsets=collections.defaultdict(set)
for name,nodes in nets:
    for r,p,t in nodes: pinsets[r].add(p)
bad=0; cache={}
for ref,c in sorted(comps.items()):
    if ref.startswith('#') or not c['fp']: continue
    lib,fpn=c['fp'].split(':')
    if c['fp'] not in cache:
        m=pcbnew.FootprintLoad('/usr/share/kicad/footprints/%s.pretty'%lib,fpn)
        cache[c['fp']]=set(p.GetNumber() for p in m.Pads()) if m else None
    pads=cache[c['fp']]
    if pads is None: print('NO FP',ref,c['fp']); bad+=1; continue
    missing=pinsets[ref]-pads
    if missing: print('PIN NOT ON FP',ref,c['fp'],sorted(missing)); bad+=1
print('fp problems',bad)
