import re
TOK=re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)')
class Sym(str): pass
def parse(s):
    pos=0; stack=[[]]
    for m in TOK.finditer(s):
        t=m.group(1)
        if t=='(':
            stack.append([])
        elif t==')':
            x=stack.pop(); stack[-1].append(x)
        elif t.startswith('"'):
            stack[-1].append(t[1:-1].replace('\\"','"').replace('\\\\','\\'))
        else:
            stack[-1].append(Sym(t))
    return stack[0]
def dump(x,ind=0):
    if isinstance(x,list):
        if not x: return '()'
        simple=all(not isinstance(e,list) for e in x)
        if simple: return '('+' '.join(dump(e) for e in x)+')'
        out='('+dump(x[0])
        for e in x[1:]:
            out+='\n'+'  '*(ind+1)+dump(e,ind+1)
        return out+')'
    if isinstance(x,Sym): return str(x)
    if isinstance(x,(int,float)): 
        return ('%.4f'%x).rstrip('0').rstrip('.') if isinstance(x,float) else str(x)
    return '"'+str(x).replace('\\','\\\\').replace('"','\\"').replace('\n','\\n')+'"'
def find(x,key):
    return [e for e in x if isinstance(e,list) and e and e[0]==key]
def find1(x,key):
    r=find(x,key); return r[0] if r else None
_libcache={}
def load_lib(name):
    if name not in _libcache:
        _libcache[name]=parse(open('/usr/share/kicad/symbols/%s.kicad_sym'%name).read())[0]
    return _libcache[name]
def get_symbol(lib,name):
    L=load_lib(lib)
    for s in find(L,'symbol'):
        if s[1]==name: return s
    raise KeyError(lib+':'+name)
def resolved(lib,name):
    """return symbol with extends resolved, renamed to name"""
    import copy
    s=copy.deepcopy(get_symbol(lib,name))
    ext=find1(s,'extends')
    if ext:
        base=resolved(lib,ext[1])
        props={p[1]:p for p in find(s,'property')}
        new=[Sym('symbol'),name]
        for e in base[2:]:
            if isinstance(e,list) and e[0]=='property' and e[1] in props:
                new.append(props.pop(e[1]))
            elif isinstance(e,list) and e[0]=='symbol':
                sub=copy.deepcopy(e); sub[1]=sub[1].replace(ext[1],name,1); new.append(sub)
            else: new.append(e)
        for p in props.values(): new.append(p)
        s=new
    return s
def pins(sym):
    out=[]
    def walk(x,unit):
        for e in x:
            if isinstance(e,list):
                if e[0]=='symbol':
                    m=re.search(r'_(\d+)_(\d+)$',e[1]); walk(e,int(m.group(1)) if m else unit)
                elif e[0]=='pin':
                    at=find1(e,'at'); nm=find1(e,'name'); nu=find1(e,'number')
                    hidden = Sym('hide') in e
                    out.append(dict(unit=unit,type=str(e[1]),x=float(at[1]),y=float(at[2]),ang=float(at[3]) if len(at)>3 else 0,name=nm[1],num=nu[1],hidden=hidden))
    walk(sym,0); return out
