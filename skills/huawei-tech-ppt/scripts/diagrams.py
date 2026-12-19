"""Editable, data-driven technical SVG figures. No external assets."""
from html import escape
from pathlib import Path
import json, argparse, unicodedata
from collections import Counter

ink='#20313e'; gray='#526574'; hair='#a9bac6'; blue='#006b9f'; teal='#00796c'; red='#bb1420'; violet='#775294'
palette={'window':'#b7e4ec','sparse':'#ffd6aa','global':'#fabbb4','ffn':'#ffe9a4','state':'#d5e9c2','plain':'#edf2f5'}
class Plot:
    def __init__(self,w,h):
        self.w=w; self.h=h; self.items=[]; self.elements=[]
    def box(self,x,y,w,h,fill='white',stroke=hair,lw=1.5):
        self.elements.append(dict(type='rect',x=x,y=y,w=w,h=h,fill=fill,stroke=stroke,sw=lw))
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')
    def t(self,x,y,s,size=21,bold=False,color=ink,maxw=None):
        s=str(s)
        units=sum(1 if unicodedata.east_asian_width(c) in 'WF' else (.35 if c in ' il.,' else .66) for c in s)
        if maxw and units*size>maxw:
            size=min(size,int(maxw/max(1,units)))
            if size<15: raise ValueError('shorten diagram label: '+s)
        width=min(2*x,2*(self.w-x),maxw or (units+0.5)*size)
        self.elements.append(dict(type='text',x=x,y=y+.33*size,w=width,anchor='middle',
                                  fs=size,bold=bold,color=color,text=s))
        self.items.append(f'<text x="{x}" y="{y}" text-anchor="middle" dy=".34em" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{escape(s)}</text>')
    def path(self,pts,color=ink,lw=2,arrow=True,dash=False):
        self.elements.append(dict(type='line',points=pts,stroke=color,sw=lw,arrow=arrow,dash=dash))
        stroke=' stroke-dasharray="7 6"' if dash else ''
        if arrow: stroke+=f' marker-end="url(#a{color[1:]})"'
        self.items.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="none" stroke="{color}" stroke-width="{lw}"{stroke}/>')
    def svg(self,title):
        defs=''.join(f'<marker id="a{c[1:]}" orient="auto" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="10" refX="11" refY="5"><path fill="{c}" d="M0 0 L11 5 L0 10Z"/></marker>' for c in (ink,gray,teal,blue,violet,red))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w*2}" height="{self.h*2}" viewBox="0 0 {self.w} {self.h}" font-family="Microsoft YaHei, Noto Sans CJK SC, Arial, sans-serif"><title>{escape(title)}</title><defs>{defs}</defs>'+'\n'.join(self.items)+'</svg>')

def stack(d):
    groups=d['groups']; details=d['details']
    layers=sum(len(g['ops']) for g in groups)
    if not 2<=layers<=10 or not 1<=len(details)<=3: raise ValueError('stack expects 2..10 ops and 1..3 details')
    if 'total' in d:
        if sum(g['repeat']*g['layers'] for g in groups)!=d['total']: raise ValueError('layer count differs from total')
    H=max(536,56*layers+24*len(groups)+44,220*len(details)+44)
    f=Plot(930,H); y=35; ports=[]
    pitch=(H-58-22*len(groups))/layers
    f.t(212,14,d.get('input','Input'),19,True,gray,310)
    prev=28
    for g in groups:
        if not isinstance(g['repeat'],int) or g['repeat']<1 or not g['ops']: raise ValueError('invalid repeats')
        gh=pitch*len(g['ops'])+8
        f.box(84,y,270,gh,'#f2f5f7','none')
        f.path([(74,y+4),(63,y+4),(63,y+gh-4),(74,y+gh-4)],gray,1.8,False)
        f.t(30,y+gh/2,'×'+str(g['repeat']),21,True,ink,53)
        for idx,op in enumerate(g['ops']):
            cy=y+4+pitch*(idx+.5)
            f.path([(219,prev),(219,cy-19)])
            f.box(104,cy-18,230,36,palette[op[1]],ink)
            f.t(219,cy,op[0],21,True,ink,217)
            ports.append(cy);prev=cy+18
        y+=gh+14
    f.path([(219,prev),(219,H-29)])
    f.t(219,H-14,d.get('output','Output'),19,True,gray,310)
    if [a['index'] for a in details]!=sorted(set(a['index'] for a in details)): raise ValueError('use unique ascending port indices')
    for i,a in enumerate(details):
        if not 0<=a['index']<layers:raise ValueError('invalid stack index')
        py=ports[a['index']]; cy=(i+.5)*H/len(details)
        f.path([(334,py),(366,py),(422,cy-77),(445,cy-77)],violet,2.5,True,True)
        f.t(680,cy-77,a['title'],23,True,ink,448)
        f.path([(449,cy-53),(912,cy-53)],hair,1.4,False)
        # Both branches consume the same input; a dotted leader is only a magnification.
        f.t(495,cy+25,a['input'],18,True,gray,92)
        f.path([(542,cy+25),(560,cy+25),(560,cy-9),(584,cy-9)])
        f.path([(560,cy+25),(560,cy+59),(584,cy+59)])
        if len(a['branches'])!=2:raise ValueError('two parallel branches expected')
        for j,label in enumerate(a['branches']):
            z=cy-9+68*j
            f.box(585,z-21,210,42,palette['window' if j==0 else groups_color(d,a)],ink)
            f.t(690,z,label,19,True,ink,202)
            f.path([(795,z),(816,z),(816,cy+25),(837,cy+25)])
        f.box(838,cy-4,83,58,'#eef2f5',ink)
        f.t(879,cy+25,a['merge'],18,True,ink,75)
    return f

def groups_color(d,a):
    return [op[1] for g in d['groups'] for op in g['ops']][a['index']]

def windows(d):
    n,k,s=d['tokens'],d['width'],d['stride']
    if not all(type(x)==int for x in (n,k,s)) or not (1<=s<=k<=n<=24) or (n-k)%s:raise ValueError('use complete windows of 1..24 tokens')
    count=1+(n-k)//s
    if not 2<=count<=6:raise ValueError('show 2..6 complete windows')
    H=192+count*88
    f=Plot(950,H); step=724/n
    f.t(420,23,d.get('axis','Token position'),22,True)
    f.t(874,23,d.get('output','Output'),21,True,ink,142)
    for j in range(n):
        f.t(57+(j+.5)*step,71,j+d.get('start',1),19,True,gray)
    f.path([(57,97),(781,97)],hair,1,False)
    for i in range(count):
        cy=145+88*i; color=[blue,teal,violet][i%3]
        f.t(24,cy,chr(65+i),22,True,color)
        for j in range(n):
            inside=i*s<=j<i*s+k
            shared=inside and ((i>0 and j<(i-1)*s+k) or (i<count-1 and j>=(i+1)*s))
            f.box(57+j*step,cy-20,step,40,'#ffdf9a' if shared else '#dcf0f4' if inside else '#f4f6f8',hair,1)
            if inside:f.t(57+(j+.5)*step,cy,j+d.get('start',1),18,False)
        f.box(57+i*s*step,cy-21,k*step,42,'none',color,3)
        f.path([(790,cy),(826,cy)],color,2.4)
        f.box(828,cy-22,93,44,'white',color,2)
        f.t(874,cy,d.get('prefix','KV')+str(i+1),20,True,color,86)
    f.t(475,H-27,d['caption'],21,True,gray,910)
    return f

def route(d):
    # P/D logical view. Direction changes with the storage reader. Device hops are abstracted.
    side=d['reader']
    if side not in ('PE','DE'):raise ValueError('reader must be PE or DE')
    left=side=='PE'; x=165 if left else 635
    f=Plot(800,478)
    for pos,name in [(165,'Prefill  (PE)'),(635,'Decode  (DE)')]:
        f.box(pos-124,8,248,342,'#f5f8fa',hair)
        f.t(pos,33,name,23,True)
        for cy,txt,fill in [(90,'GPU  /  HBM','#dcefd0'),(171,'CNIC','#cee5f4'),(240,'DRAM','#ffebaf'),(310,'SNIC','#f8d9c5')]:
            f.box(pos-103,cy-20,206,40,fill,gray)
            f.t(pos,cy,txt,20,True)
    f.box(17,402,766,54,'#e1ebf5',gray)
    f.t(400,429,d.get('storage','Persistent storage'),22,True,ink,720)
    f.path([(x,402),(x,331)],blue,5)
    f.path([(x,290),(x,261)],blue,5)
    f.t(400,376,'①  '+d['read'],20,True,blue,395)
    f.t(x-21,367,'①',20,True,blue)
    if left:
        f.path([(165,220),(165,192)],teal,3)
        f.t(163,131,'②',20,True,teal)
        f.t(399,135,'②  '+d['load'],19,True,teal,241)
    else:
        f.path([(593,220),(593,192)],teal,3)
        f.path([(532,160),(269,160)],teal,3)
        f.t(400,135,'②  '+d['load'],19,True,teal,249)
    f.path([(135,151),(135,111)],teal,3)
    f.path([(195,110),(195,150)],violet,3)
    f.path([(268,182),(531,182)],violet,3)
    f.t(400,209,'③  '+d['send'],19,True,violet,254)
    f.path([(680,191),(680,219)],violet,3)
    f.path([(635,220),(635,192)],gray,2.5)
    f.path([(635,151),(635,111)],gray,2.5)
    f.t(662,131,'④',20,True,gray)
    f.t(400,89,'④  '+d['decode'],18,True,gray,258)
    return f

def memory(d):
    rows=d['rows']
    if not 2<=len(rows)<=4:raise ValueError('memory requires 2..4 rows')
    ref=None
    for r in rows:
        cells=r['cells']
        ids=Counter(v for v in cells if v is not None)
        if not ids or not 2<=len(cells)<=16 or max(ids.values())>1:raise ValueError('give each block a unique ID; null means a gap')
        if ref is not None and ids!=ref:raise ValueError('missing or added blocks across rows')
        ref=ids
    offset=1 if d.get('consumer') else 0
    f=Plot(828,160*(len(rows)+offset)-34)
    if offset:
        f.box(167,33,644,58,'#e0f0da',gray)
        f.t(489,62,d['consumer'],22,True,ink,620)
    for i,r in enumerate(rows):
        y=62+160*(i+offset)
        f.t(82,y,r['label'],21,True,ink,152)
        step=644/len(r['cells'])
        for j,v in enumerate(r['cells']):
            x=167+step*j
            c='#fff' if v is None else '#ffe6a6' if r.get('buffer') else '#d5e7f2'
            f.box(x,y-29,step,58,c,gray)
            if v is not None:f.t(x+step/2,y,v,20,True,ink,step-4)
        if i+offset:
            f.path([(320,y-30),(320,y-130)],gray,3)
            f.t(564,y-81,r['transfer'],20,True,red if r.get('watch') else gray,408)
    return f

from paper_plots import builders
BUILD={'stack':stack,'windows':windows,'route':route,'memory':memory,**builders(Plot)}
def diagram(spec):
    if not spec.get('alt'):raise ValueError('diagram needs alt')
    return BUILD[spec['kind']](spec).svg(spec['alt'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec',type=Path)
    parser.add_argument('svg',type=Path)
    a=parser.parse_args()
    if a.svg.suffix.lower()!='.svg':parser.error('expected .svg output')
    a.svg.write_text(diagram(json.loads(a.spec.read_text(encoding='utf-8-sig'))),encoding='utf8')
