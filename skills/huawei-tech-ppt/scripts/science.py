"""Publication-style statistical charts. The rest of the skill needs no plotting packages."""
from functools import lru_cache
from io import StringIO
import json
try:
    import numpy as np
    import matplotlib as mpl
    from matplotlib import font_manager
    from matplotlib.figure import Figure
    from matplotlib.colors import LinearSegmentedColormap, to_rgba
    from matplotlib.ticker import MaxNLocator, FuncFormatter
    from matplotlib.lines import Line2D
except ImportError as err:
    raise ValueError('科研统计图需要当前 Python 环境安装 numpy 和 matplotlib>=3.8') from err

PALETTE = {'主红':'#C00000','浅红':'#F6D7D9','蓝灰':'#405F7C','天蓝':'#5195C5',
           '青绿':'#168477','墨灰':'#202934','线灰':'#D6DFE6','雾白':'#F3F5F7'}
FILL=['#597B99','#EA7C80','#92C4E3','#75BFB0']
EDGE=[PALETTE[k] for k in ('蓝灰','主红','天蓝','青绿')]
MARK=['o','s','^','D']
INK=PALETTE['墨灰']
SEQ=LinearSegmentedColormap.from_list('amount',['#F7FAFC','#D9EAF5','#90BEDB','#4C87AF','#264D70'])
DIV=LinearSegmentedColormap.from_list('zero',['#285B89','#91BEDC','#FFFFFF','#ED9B9C',EDGE[1]],N=257)
WAVE=LinearSegmentedColormap.from_list('wave',['#305C87','#8DB9D7','#B6DBD6','#F8FAFB',PALETTE['浅红'],'#EC8584',EDGE[1]])
FONTS={f.name for f in font_manager.fontManager.ttflist}
FAMILY=[f for f in ['Times New Roman','SimSun','Source Han Serif SC','Microsoft YaHei','Noto Sans CJK SC','DejaVu Serif'] if f in FONTS]
STYLE={'font.family':FAMILY,'font.size':13,'axes.labelsize':14,'axes.labelpad':5,
       'axes.spines.right':False,'axes.spines.top':False,'axes.linewidth':1.15,
       'axes.edgecolor':INK,'axes.labelcolor':INK,'text.color':INK,'xtick.color':INK,'ytick.color':INK,
       'xtick.direction':'out','ytick.direction':'out','legend.frameon':False,'legend.fontsize':12,
       'svg.hashsalt':'research-paper','svg.fonttype':'path','text.parse_math':False,'axes.unicode_minus':True,
       'text.usetex':False,'axes.formatter.useoffset':False}

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def array(values,dim=1):
    a=np.asarray(values,dtype=float)
    require(a.ndim==dim and a.size and np.all(np.isfinite(a)), '数据维数不符、含空值或非有限数')
    return a

def rising(values):
    a=array(values)
    require(len(a)>1 and np.all(np.diff(a)>0),'坐标必须严格递增')
    return a

def groups(s):
    gs=s['groups']
    require(1<=len(gs)<=4 and len({g['name'] for g in gs})==len(gs),'请使用 1–4 个不同组名')
    slots=[g.get('slot',i+1) for i,g in enumerate(gs)]
    require(len(set(slots))==len(slots) and all(type(j)==int and 1<=j<=4 for j in slots),'slot 必须为不重复的 1–4')
    return [(j-1,g) for j,g in zip(slots,gs)]

def key(ax,gs):
    handles=[Line2D([],[],lw=1.55,color=EDGE[i],marker=MARK[i],ms=7,mfc=FILL[i],mec=EDGE[i],label=g['name']) for i,g in gs]
    ax.legend(handles=handles,ncol=len(gs),loc='lower center',bbox_to_anchor=(.5,1.01),
              handlelength=1.4,columnspacing=1.3,handletextpad=.45,borderaxespad=0)

def kde(v,x):
    require(len(v)>=3 and np.ptp(v)>0,'核密度需要至少 3 个有差异的观测值')
    bw=np.std(v,ddof=1)*len(v)**(-.2)
    return sum(np.exp(-.5*((x[:,None]-u)/bw)**2).sum(axis=1)
               for u in np.array_split(v,max(1,len(v)//500)))/(len(v)*bw*np.sqrt(2*np.pi))

def box(a,v,pos,horiz,color,w):
    lo,q,md,t,hi=np.percentile(v,[0,25,50,75,100])
    whisk=1.5*(t-q)
    l=v[v>=q-whisk].min()
    r=v[v<=t+whisk].max()
    def line(xs,ys,**kw):
        a.plot(*((xs,ys) if horiz else (ys,xs)),color=INK,zorder=6,**kw)
    line([l,r],[pos,pos],lw=1)
    bar=a.barh if horiz else a.bar
    bar(pos,t-q,w,q,color=color,ec=INK,lw=1,zorder=6)
    for p in [l,r,md]:
        z=w*(.5 if p==md else .32)
        line([p,p],[pos-z,pos+z],lw=1.7 if p==md else 1)

def dist(a,s,rng):
    gs=groups(s)
    kind=s['kind']
    vals=[array(g['values']) for j,g in gs]
    lo=min(v.min() for v in vals); hi=max(v.max() for v in vals)
    pad=(hi-lo)*.16 if hi>lo else 1
    x=np.linspace(lo-pad,hi+pad,240)
    labels=[g['name'] for _,g in gs]; positions=np.arange(len(gs))[::-1]
    for j,((i,g),v) in enumerate(zip(gs,vals)):
        y=positions[j]
        if kind=='ecdf':
            a.step(np.r_[lo-pad,np.sort(v),hi+pad],np.r_[0,np.arange(1,len(v)+1)/len(v),1],where='post',
                   color=EDGE[i],lw=1.8,linestyle=['-','--','-.',':'][i],label=g['name'])
        elif kind=='density':
            f=kde(v,x)
            a.fill_between(x,0,f,color=FILL[i],alpha=.23)
            a.plot(x,f,color=EDGE[i],lw=1.7,ls=['-','--','-.',':'][i],label=g['name'])
        elif kind in ('raincloud','ridge'):
            f=kde(v,x)
            f=f/f.max()*(.42 if kind=='raincloud' else .77)
            a.fill_between(x,y,y+f,color=FILL[i],alpha=.54,lw=0)
            a.plot(x,y+f,color=EDGE[i],lw=1.3)
            if kind=='raincloud':
                box(a,v,y-.09,True,FILL[i],.12)
                a.scatter(v,y-.20-rng.uniform(0,.18,len(v)),s=10,color=EDGE[i],alpha=.54,marker=MARK[i],lw=0)
            else:
                a.scatter(v,np.full_like(v,y-.08),marker='|',s=15,color=EDGE[i],lw=.75,alpha=.44)
        else:
            if kind=='violin':
                f=kde(v,x)
                w=.39*f/f.max()
                a.fill_betweenx(x,j-w,j+w,where=w>.002,facecolor=to_rgba(FILL[i],.36),edgecolor=EDGE[i],lw=1)
            a.scatter(j+np.clip(rng.normal(0,.095,len(v)),-.27,.27),v,s=15,alpha=.49,color=EDGE[i],marker=MARK[i],lw=0)
            box(a,v,j,False,FILL[i],.22 if kind=='violin' else .43)
    if kind in ('violin','boxplot'):
        a.set_xticks(range(len(gs)),labels)
        a.set_xlim(-.56,len(gs)-.44)
        a.set_ylabel(s['unit'])
    else:
        a.set_xlabel(s['unit']);a.set_xlim(x.min(),x.max())
        if kind in ('ridge','raincloud'):
            a.set_yticks(positions,labels)
            a.spines['left'].set_visible(False)
            a.tick_params(axis='y',length=0,pad=8)
            a.set_ylim((-.5 if kind=='raincloud' else -.24),len(gs)-(.45 if kind=='raincloud' else .1))
        else:
            a.legend(ncol=len(gs),loc='lower center',bbox_to_anchor=(.5,1),columnspacing=1.1,handlelength=1.6)
            a.set_ylabel('累积比例' if kind=='ecdf' else '概率密度')
            if kind=='ecdf':a.set_ylim(0,1.035)
            else:a.set_ylim(bottom=0)

def response(a,s,rng):
    gs=groups(s)
    x=rising(s['x'])
    if s.get('log'):
        require(x.min()>0,'对数轴不能出现非正值')
        a.set_xscale('log',base=s.get('base',10))
        a.xaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:g}'))
    flags=[]
    for i,g in gs:
        v=array(g['values'])
        require(len(v)==len(x),'每组数据必须与横轴等长')
        err=None
        if 'sd' in g:
            sd=array(g['sd'])
            require(len(sd)==len(x) and sd.min()>=0 and 'bounds' not in g,'SD 不得为负，且不能与区间混用')
            l,h=v-sd,v+sd;err=sd;flags.append('均值 ± SD')
        elif 'bounds' in g:
            l,h=array(g['bounds'],2)
            require(len(l)==len(x) and np.all(l<=v) and np.all(v<=h) and s.get('interval'),'请给出区间含义与正确上下界')
            flags.append(s['interval']);err=[v-l,h-v]
        else:flags.append('')
        if err is not None:a.fill_between(x,l,h,color=FILL[i],alpha=.26,lw=0)
        a.errorbar(x,v,yerr=err if s.get('caps',True) else None,color=EDGE[i],lw=1.7,
                   marker=MARK[i],mfc=FILL[i],ms=6.8,mew=.95,elinewidth=.9,capsize=2.7)
    require(len(set(flags))==1,'同一张图的波动范围口径须一致')
    key(a,gs)
    a.set_xlabel(s['xlabel']);a.set_ylabel(s['ylabel']+(' · '+flags[0] if flags[0] else ''))
    a.margins(x=.028,y=.08)

def grouped(a,s,rng):
    gs=groups(s);xs=np.arange(len(s['labels']));w=.79/len(gs)
    for j,(i,g) in enumerate(gs):
        require(len(g['samples'])==len(xs),'各组需要相同条件')
        for x,samples in zip(xs,g['samples']):
            vals=array(samples)
            require(len(vals)>=2,'样本标准差至少需要两次观测')
            p=x+(j-(len(gs)-1)/2)*w
            a.bar(p,vals.mean(),w*.88,color=FILL[i],alpha=.62,ec='white',lw=.7)
            a.scatter(p+rng.uniform(-.29,.29,len(vals))*w,vals,marker=MARK[i],s=17,c=EDGE[i],lw=0,alpha=.73)
            a.errorbar(p,vals.mean(),yerr=vals.std(ddof=1),color=INK,capsize=3,lw=1.25,zorder=5)
    a.set_xticks(xs,s['labels']);a.set_ylabel(s['unit']+' · 均值 ± SD')
    key(a,gs)

def interval(a,s,rng):
    rows=s['rows'];require(1<=len(rows)<=12 and s.get('interval'),'区间需明确统计口径')
    a.axvline(s.get('ref',0),color=INK,lw=1.1,ls=(0,(4,4)),alpha=.7)
    for j,(name,mid,lo,hi,slot) in enumerate(rows):
        i=slot-1
        require(type(slot)==int and 0<=i<4 and all(np.isfinite([lo,mid,hi])) and lo<=mid<=hi,'区间端点或色号无效')
        a.errorbar(mid,-j,xerr=[[mid-lo],[hi-mid]],color=EDGE[i],marker=MARK[i],mfc=FILL[i],ms=8,lw=1.6,capsize=4)
    a.set_yticks(-np.arange(len(rows)),[v[0] for v in rows])
    a.set_ylim(-len(rows)+.45,.55);a.set_xlabel(s['unit']+' · '+s['interval'])
    a.tick_params(axis='y',length=0,pad=8);a.spines['left'].set_visible(False)

def stacked(a,s,rng):
    gs=groups(s)
    v=array([g['values'] for i,g in gs],2)
    require(v.min()>=0 and np.all(v.sum(axis=0)>0) and len(s['labels'])==v.shape[1],'每列需非负且合计大于零')
    v=100*v/v.sum(axis=0)
    y=-np.arange(v.shape[1]);left=np.zeros(len(y))
    for (i,g),vals in zip(gs,v):
        a.barh(y,vals,.61,left=left,color=FILL[i],edgecolor='white',lw=.6,label=g['name'])
        for yy,p,z in zip(y,left,vals):
            if z>14:a.text(p+z/2,yy,f'{z:.0f}%',fontsize=11,ha='center',va='center',color='white' if i==0 else INK)
        left+=vals
    a.set_yticks(y,s['labels']);a.set_xlim(0,100);a.set_xlabel(s['unit']+'（%）')
    a.legend(loc='lower center',bbox_to_anchor=(.5,1),ncol=len(gs),columnspacing=1,handlelength=1.2)
    a.tick_params(axis='y',length=0,pad=6)

def profiles(a,s,rng):
    gs=groups(s);x=np.arange(len(s['labels']))
    for p in x:a.axvline(p,color=PALETTE['线灰'],lw=.95)
    for i,g in gs:
        v=array(g['samples'],2)
        require(v.shape[1]==len(x) and v.min()>=0 and v.max()<=1,'各列需要事先按业务口径归一到 0–1')
        a.plot(x,v.T,color=FILL[i],lw=.8,alpha=.18)
        a.plot(x,v.mean(axis=0),lw=2,color=EDGE[i],marker=MARK[i],mfc=FILL[i],mec='white',ms=8)
    a.set_xticks(x,s['labels']);a.set_ylim(0,1);a.set_ylabel(s['unit'])
    key(a,gs)

def joint(f,a,s,rng):
    x,y=array(s['xy'],2).T
    require(len(x)>=8 and min(np.ptp(x),np.ptp(y))>0,'联合密度需至少八对有效观测，两个变量都须有变化')
    a.remove()
    a=f.add_axes([.13,.155,.595,.62]);top=f.add_axes([.13,.79,.595,.17]);right=f.add_axes([.737,.155,.105,.62])
    for marginal in (top,right):marginal.axis('off')
    grid=[]
    for v in [x,y]:
        span=np.ptp(v)*.08
        grid.append(np.linspace(v.min()-span,v.max()+span,115))
    xx,yy=grid
    h=len(x)**(-1/6)
    z=np.zeros((len(yy),len(xx)))
    for k in range(0,len(x),2048):
        def kernel(g,v):
            return np.exp(-.5*((g[:,None]-v[None,k:k+2048])/(v.std(ddof=1)*h))**2)
        z+=kernel(yy,y)@kernel(xx,x).T
    z/=z.max()
    a.scatter(x,y,s=6,color=EDGE[0],lw=0,alpha=.54)
    lev=np.linspace(.20,1.,11)
    cmap=LinearSegmentedColormap.from_list('density',['#FFF9F7',PALETTE['浅红'],'#F19898','#D84649','#9A0000']) if s.get('warm_peak') else SEQ
    cf=a.contourf(xx,yy,z,levels=lev,cmap=cmap)
    a.contour(xx,yy,z,levels=lev,colors='white',linewidths=.63,alpha=.82)
    # Both marginals share the joint plot's coordinate ranges.
    for g,v,b,horiz in ((xx,x,top,True),(yy,y,right,False)):
        mass=kde(v,g)
        if horiz:
            b.fill_between(g,0,mass,color=FILL[2],alpha=.52);b.plot(g,mass,color=EDGE[0],lw=1.1)
            b.set(xlim=(g[0],g[-1]),ylim=(0,mass.max()*1.04))
        else:
            b.fill_betweenx(g,0,mass,color=FILL[2],alpha=.52);b.plot(mass,g,color=EDGE[0],lw=1.1)
            b.set(ylim=(g[0],g[-1]),xlim=(0,mass.max()*1.04))
    a.set(xlim=(xx[0],xx[-1]),ylim=(yy[0],yy[-1]),xlabel=s['xlabel'],ylabel=s['ylabel'])
    c=f.colorbar(cf,cax=f.add_axes([.875,.19,.021,.56]),ticks=lev[::2],format='%.2g')
    c.ax.set_title('相对密度',fontsize=11,pad=10)
    c.ax.tick_params(labelsize=10)
    a.xaxis.set_major_locator(MaxNLocator(5));a.yaxis.set_major_locator(MaxNLocator(5))

def cluster(z):
    # UPGMA, Euclidean distance on the provided vectors, deterministic tie order.
    distances=np.linalg.norm(z[None,:,:]-z[:,None,:],axis=-1)
    nodes=[[i] for i in range(len(z))]; merges=[]
    while len(nodes)>1:
        h,i,j=min((float(distances[np.ix_(v,w)].mean()),i,j)
                  for i,v in enumerate(nodes) for j,w in enumerate(nodes) if j>i)
        p,q=nodes[i],nodes[j]
        merges.append((p,q,h))
        nodes[i]=p+q;nodes.pop(j)
    return nodes[0],merges

def tree(a,order,merges,side):
    pos={(j,):(i,0) for i,j in enumerate(order)}
    for p,q,h in merges:
        i,x=pos[tuple(p)];j,y=pos[tuple(q)]
        u,v=[i,i,j,j],[x,h,h,y]
        a.plot(*((v,u) if side else (u,v)),color=INK,lw=.86)
        pos[tuple(p+q)]=((i+j)/2,h)
    if side:a.set_ylim(len(order)-.5,-.5);a.invert_xaxis()
    else:a.set_xlim(-.5,len(order)-.5)
    a.axis('off')

def heatmap(f,a,s,rng):
    z=array(s['values'],2); mode=s['mode']
    require(mode in ('signed','correlation','sequential'),'色阶需要声明 signed、correlation 或 sequential')
    if mode=='correlation':
        require(z.shape[0]>=3 and (z.std(axis=0)>0).all(),'请提供观测 × 变量矩阵，各变量应有方差')
        z=np.corrcoef(z.T)
    require(z.ndim==2 and 2<=min(z.shape) and max(z.shape)<=40,'矩阵尺寸需介于 2 和 40')
    rows=s.get('rows',s['cols'])
    require((len(rows),len(s['cols']))==z.shape,'矩阵标签不匹配')
    if mode=='correlation':require(rows==s['cols'],'相关矩阵的两个轴应使用同一组标签')
    if s.get('cluster'):
        a.set_position([.205,.18,.61,.62])
        i,mi=cluster(z);j,mj=cluster(z.T)
        tree(f.add_axes([.025,.18,.105,.62]),i,mi,True)
        tree(f.add_axes([.205,.811,.61,.17]),j,mj,False)
        z=z[np.ix_(i,j)]
    else:
        a.set_position([.155,.18,.66,.77])
        i,j=range(len(rows)),range(len(s['cols']))
    if mode=='sequential':
        require(z.max()>z.min(),'连续色阶需要非恒定数据')
        lo,hi=z.min(),z.max()
    else:
        hi=1 if mode=='correlation' else max(np.abs(z).max(),1e-12)
        lo=-hi
    m=a.imshow(z,aspect='auto',interpolation='nearest',vmin=lo,vmax=hi,cmap=SEQ if mode=='sequential' else DIV)
    for sp in a.spines.values():sp.set_visible(False)
    a.set_yticks(range(len(i)),[rows[k] for k in i],fontsize=min(12,175/len(i)))
    a.set_xticks(range(len(j)),[s['cols'][k] for k in j],fontsize=min(12,210/len(j)),rotation=40 if len(j)>6 else 0)
    a.tick_params(length=0)
    if s.get('numbers') and max(z.shape)<=8:
        for (ii,jj),value in np.ndenumerate(z):
            label=f'{value:.2f}'
            t=(value-lo)/(hi-lo)
            a.text(jj,ii,label,fontsize=11,ha='center',va='center',color='white' if t>.88 or (mode!='sequential' and t<.12) else INK)
    c=f.colorbar(m,cax=f.add_axes([.89,.20,.022,.57]),ticks=np.linspace(lo,hi,5),format='%.2g')
    c.ax.set_title(s['unit'],fontsize=12,pad=10);c.ax.tick_params(labelsize=11)

def surface(f,a,s,rng):
    x,y=rising(s['x']),rising(s['y'])
    z=array(s['z'],2)
    require(z.shape==(len(y),len(x)) and np.ptp(z)>0,'曲面需要非恒定 z[y,x] 网格')
    a.remove()
    a=f.add_axes([.04,.05,.84,.93],projection='3d')
    a.set_box_aspect((1.2,1,.83),zoom=1.07)
    xx,yy=np.meshgrid(x,y)
    floor=z.min()-.24*np.ptp(z)
    a.plot_surface(xx,yy,z,cmap=WAVE,linewidth=.22,edgecolor=(.23,.39,.52,.19),antialiased=True,rcount=len(y),ccount=len(x))
    a.contour(xx,yy,z,levels=12,zdir='z',offset=floor,cmap=WAVE,linewidths=1.35)
    a.set(zlim=(floor,z.max()),xlabel=s['xlabel'],ylabel=s['ylabel'])
    a.text2D(.96,.83,s['unit'],transform=a.transAxes,ha='center',fontsize=12)
    for axis in (a.xaxis,a.yaxis,a.zaxis):
        axis.set_major_locator(MaxNLocator(4))
        axis.pane.set_facecolor('#f7fafc')
        axis.pane.set_edgecolor('#d6e0eb')
    a.tick_params(labelsize=10,pad=0)
    a.view_init(elev=27,azim=-54)

def polar(f,a,s,rng):
    deg=rising(s['degrees']);r=rising(s['radii']);z=array(s['z'],2)
    require(deg[0]>=0 and deg[-1]<360 and r[0]>=0 and z.shape==(len(r),len(deg)) and len(deg)>=4,'方向需在 [0,360) 且 z 为半径 × 方向矩阵')
    if r[0]==0:require(np.ptp(z[0])==0,'半径零处须同值')
    a.remove()
    a=f.add_axes([.08,.11,.66,.78],projection='polar')
    high=np.abs(z).max()
    require(high>0,'极坐标色阶需非零数据')
    c=a.contourf(np.deg2rad(np.r_[deg,deg[0]+360]),r,np.c_[z,z[:,0]],levels=np.linspace(-high,high,19),cmap=DIV)
    a.grid(alpha=.34);a.tick_params(labelsize=11);a.spines['polar'].set_color(EDGE[0])
    a.set_yticks(np.linspace(r[0],r[-1],5)[1:])
    a.set_rlabel_position(70)
    cb=f.colorbar(c,cax=f.add_axes([.82,.20,.023,.60]),ticks=np.linspace(-high,high,5),format='%.2g')
    cb.ax.set_title(s['unit'],fontsize=12,pad=10)
    a.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:g}'))

KINDS={'response':response,'grouped':grouped,'interval':interval,'stacked':stacked,'profiles':profiles,
       **{k:dist for k in ('raincloud','ridge','violin','boxplot','density','ecdf')}}
SPECIAL={'joint':joint,'heatmap':heatmap,'surface':surface,'polar':polar}

def svg(spec):
    return _render(json.dumps(spec,ensure_ascii=False,sort_keys=True))

@lru_cache(maxsize=30)
def _render(key_json):
    s=json.loads(key_json)
    k=s['kind']
    require(k in KINDS or k in SPECIAL,'未知科研图类型 '+str(k))
    require(s.get('alt'),'科研图需要 alt')
    wide=s.get('wide',False)
    rng=np.random.default_rng(713)
    with mpl.rc_context(STYLE):
        f=Figure(figsize=(13 if wide else 6.65,3.75 if wide else (7.95 if s.get('tall') else 4.45)),dpi=100)
        a=f.add_subplot()
        if k in SPECIAL:SPECIAL[k](f,a,s,rng)
        else:
            KINDS[k](a,s,rng)
            a.tick_params(length=4,width=1,pad=4)
            f.tight_layout(pad=.75)
        out=StringIO()
        f.savefig(out,format='svg',facecolor='white',metadata={'Date':None,'Title':s['alt']},
                  bbox_inches='tight',pad_inches=.09)
        f.clear()
        return out.getvalue()
