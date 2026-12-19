"""Paper-inspired plots, rendered with the same SVG and draw.io primitives as diagrams."""
from math import isfinite

NAVY='#164666'; TEAL='#00796c'; SKY='#b5d9e9'; GRID='#d6e1e8'
DARK='#223747'; GRAY='#566879'; RED='#bb1420'; PALE='#eff3f6'; GOLD='#ffcf80'


def check(condition, details):
    if not condition:
        raise ValueError(details)


def number(v):
    return type(v) in (int,float) and isfinite(v)


def legend(f, labels, y):
    space=(f.w-20)/len(labels)
    for i,(name,color) in enumerate(labels):
        x=i*space+25
        f.box(x,y-7,19,14,color,'none')
        f.t(x+25+(space-60)/2,y,name,18,True,GRAY,space-64)


def tile(d,plot):
    n=d['n']; size=d['block']; a,b=d['active']
    check(all(type(i)==int for i in (n,size,a,b)) and 4<=n<=16 and 1<size<n and n%size==0
          and 0<=a<n//size and 0<=b<n//size,'invalid square tile')
    causal=d.get('causal',False)
    check(not causal or b<=a,'active block fully masked')
    f=plot(800,406)
    h=300/n; valid=0
    for i in range(n):
        for j in range(n):
            focus=(i//size,j//size)==(a,b)
            visible=not causal or j<=i
            if focus and visible: valid+=1
            fill=TEAL if focus and visible else SKY if visible else PALE
            f.box(71+j*h,43+i*h,h-1,h-1,fill,'none')
    for k in range(size,n,size):
        pos=k*h
        f.path([(71+pos,43),(71+pos,343)],'#ffffff',3,False)
        f.path([(71,43+pos),(371,43+pos)],'#ffffff',3,False)
    x=71+b*size*h; y=43+a*size*h
    f.path([(x,y),(x+h*size,y),(x+h*size,y+h*size),(x,y+h*size),(x,y)],NAVY,2,False)
    f.t(217,18,'K 位置',20,True)
    f.t(30,192,'Q',21,True)
    f.t(220,374,f'{n} × {n}  逻辑矩阵',20,True)
    for k,(label,value) in enumerate([('Q 行范围',f'{a*size} – {(a+1)*size-1}'),('K 列范围',f'{b*size} – {(b+1)*size-1}'),('块内有效单元',f'{valid} / {size*size}')]):
        f.t(503,83+66*k,label,20,False,GRAY,170)
        f.t(680,83+66*k,value,25,True,TEAL,160)
        f.path([(428,113+66*k),(760,113+66*k)],GRID,1,False)
    for k,(txt,col) in enumerate([('当前块内有效位置',TEAL),('其余有效位置',SKY),('因果掩码排除',PALE)][:3 if causal else 2]):
        f.box(455,267+38*k,24,20,col,GRID)
        f.t(613,277+38*k,txt,19,False,DARK,240)
    return f


def blocks(d,plot):
    mapping=d['mapping']; n=d['pages']; m=d['slots']; used=d['used']
    check(type(n)==int and type(m)==int and 2<=n<=10 and 2<=m<=12 and
          1<=len(mapping)<=n and len(mapping)==len(used) and
          all(type(i)==int and 0<=i<n for i in mapping) and len(set(mapping))==len(mapping)
          and all(type(i)==int and 0<=i<=m for i in used),'invalid page mapping or occupancy')
    f=plot(820,117+40*n)
    f.t(99,26,'逻辑块',20,True);f.t(324,26,'物理页',20,True);f.t(600,26,'页内槽位',20,True)
    for i in range(n):
        y=73+40*i; active=i in mapping
        f.t(324,y,'P'+str(i),19,active,TEAL if active else GRAY)
        for j in range(m):
            col=TEAL if active and j<used[mapping.index(i)] else GOLD if active else PALE
            f.box(395+415*j/m,y-13,415/m-3,26,col,'none')
    for i,k in enumerate(mapping):
        y=73+40*i; z=73+40*k
        f.t(99,y,'L'+str(i),20,True,NAVY)
        f.path([(135,y),(161,y),(255,z),(285,z)],NAVY,2,False)
    legend(f,[('有效槽位',TEAL),('已分配未写入',GOLD),('未映射页',PALE)],f.h-22)
    return f


def lanes(d,plot):
    total=d['duration']; rows=d['rows']; phases=d['phases']
    check(number(total) and total>0 and 1<=len(phases)<=4 and 2<=len(rows)<=7,'invalid time range or lanes')
    colors=[NAVY,TEAL,'#ad5608','#79578d']
    f=plot(900,151+62*len(rows))
    legend(f,[(k,colors[i]) for i,k in enumerate(phases)]+[('空闲',PALE)],23)
    for i,(label,events) in enumerate(rows):
        y=76+i*62
        f.t(76,y,label,19,True,DARK,140)
        f.box(157,y-17,706,34,PALE,'none')
        last=0
        for start,end,phase in events:
            check(number(start) and number(end) and last<=start<end<=total and phase in phases,'events must be ordered, disjoint and in range')
            x=157+706*start/total; w=706*(end-start)/total
            f.box(x,y-17,w,34,colors[phases.index(phase)],'white',0.7)
            if w>=75:
                f.t(x+w/2,y,phase,17,True,'white',w-5)
            last=end
    for k in range(6):
        x=157+706*k/5
        f.path([(x,49),(x,f.h-81)],GRID,1,False,True)
        f.t(x,f.h-58,f'{total*k/5:g}',17,False,GRAY,70)
    f.t(510,f.h-20,d['axis'],19,True,GRAY,660)
    return f


def experts(d,plot):
    n=d['experts']; paths=d['routes']; k=d['topk']
    check(type(n)==int and type(k)==int and 2<=n<=12 and 1<=k<=n and 2<=len(paths)<=10,'invalid route dimensions')
    check(all(len(row)==k and all(type(i)==int and 0<=i<n for i in row) and len(set(row))==k for row in paths),'invalid top-k selections')
    f=plot(816,173+36*len(paths)); pitch=660/n
    counts=[sum(j in row for row in paths) for j in range(n)]
    f.t(68,30,'路由专家',18,True)
    for j,v in enumerate(counts):
        x=137+(j+.5)*pitch
        f.t(x,30,f'E{j}',19,True,NAVY)
        h=52*v/max(counts)
        if h: f.box(x-16,94-h,32,h,TEAL,'none')
        f.t(x,112,v,17,True,TEAL)
    f.t(68,85,'命中次数',18,True)
    for i,row in enumerate(paths):
        y=150+i*36
        f.t(68,y,'Token '+str(i),18,False,GRAY)
        for j in range(n):
            f.box(137+j*pitch,y-15,pitch-3,30,(NAVY if row[0]==j else SKY) if j in row else PALE,'none')
    legend(f,[('第一选择',NAVY),('其余入选',SKY),('未入选',PALE)],f.h-18)
    return f


def sweep(d,plot):
    pts=d['points']
    check(2<=len(pts)<=9 and all(number(x) and number(a) and number(b) and a>=0 and b>=0 and a+b>0 for x,a,b in pts)
          and all(p[0]<q[0] for p,q in zip(pts,pts[1:])),'need increasing thresholds and nonnegative accepted/rejected counts')
    f=plot(840,425); pitch=690/len(pts)
    peak=max(a+b for _,a,b in pts)
    legend(f,[('接受量',TEAL),('拒绝量',SKY),('接受率',RED)],24)
    f.t(72,112,'接受率',18,True,GRAY)
    f.t(44,269,d['unit'],18,True,GRAY,80)
    line=[]
    for i,(x,a,b) in enumerate(pts):
        mid=136+(i+.5)*pitch
        rate=a/(a+b); y=160-76*rate
        line.append((mid,y))
        f.t(mid,y-20,f'{100*rate:.1f}%',17,True,RED,pitch-4)
        for bottom,value,color in [(343,a,TEAL),(343-a*146/peak,b,SKY)]:
            h=value*146/peak
            if h: f.box(mid-pitch*.27,bottom-h,pitch*.54,h,color,'none')
        f.t(mid,371,f'{x:g}',18,False,GRAY,pitch-5)
    f.path(line,RED,3,False)
    for x,y in line:f.box(x-4,y-4,8,8,RED,'none')
    for v in [0,peak/2,peak]:
        y=343-v*146/peak
        f.path([(137,y),(821,y)],GRID,1,False,True)
        f.t(116,y,f'{v:.3g}',16,False,GRAY,42)
    f.t(480,405,d['axis'],19,True,GRAY,660)
    return f


def tradeoff(d,plot):
    series=d['series']
    check(1<=len(series)<=3,'need one to three series')
    colors=[NAVY,TEAL,'#ad5608']
    for name,points in series:
        check(2<=len(points)<=80 and all(number(x) and number(y) and x>=0 and y>=0 for x,y in points)
              and all(a[0]<b[0] for a,b in zip(points,points[1:])),'need nonnegative points sorted by x')
    xmax=max(p[0] for _,points in series for p in points)
    ymax=max(p[1] for _,points in series for p in points)
    check(xmax>0 and ymax>0,'zero range')
    f=plot(850,445)
    legend(f,[(name,colors[i]) for i,(name,_) in enumerate(series)],22)
    f.t(435,60,d['y'],18,True,GRAY,470)
    for k in range(5):
        y=355-255*k/4
        f.path([(103,y),(798,y)],GRID,1.4,False)
        f.t(54,y,f'{ymax*k/4:.4g}',17,False,GRAY,89)
        f.t(103+695*k/4,381,f'{xmax*k/4:.4g}',17,False,GRAY,90)
    f.t(451,420,d['x'],19,True,GRAY,660)
    if 'at' in d:
        check(number(d['at']) and 0<=d['at']<=xmax,'reference x outside plot')
        x=103+695*d['at']/xmax
        f.path([(x,87),(x,355)],RED,2,False,True)
        f.t(x,81,f"x = {d['at']:g}",16,True,RED,96)
    for i,(_,pts) in enumerate(series):
        line=[(103+695*x/xmax,355-255*y/ymax) for x,y in pts]
        f.path(line,colors[i],3,False)
        for x,y in line:f.box(x-4,y-4,8,8,colors[i],'none')
    return f


def builders(plot):
    return {fn.__name__: (lambda d, fn=fn: fn(d,plot)) for fn in (tile, blocks, lanes, experts, sweep, tradeoff)}
