import sys; sys.path.insert(0,'/tmp/hw/gen')
from sexp import *
for spec in sys.argv[1:]:
    lib,n=spec.split(':'); s=resolved(lib,n)
    fp=[p for p in find(s,'property') if p[1]=='Footprint']
    print('==',spec, fp[0][2] if fp else '')
    for p in sorted(pins(s),key=lambda p:(p['unit'],p['num'])):
        print(' u%d %4s %-12s %-14s (%g,%g,%g)%s'%(p['unit'],p['num'],p['name'],p['type'],p['x'],p['y'],p['ang'],' H' if p['hidden'] else ''))
