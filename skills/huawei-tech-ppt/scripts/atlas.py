"""Generate self-contained reference sheets with chart-specific reusable JSON."""
import base64,json
from html import escape
from pathlib import Path
from science import svg, PALETTE
ASSETS=Path(__file__).resolve().parents[1]/'assets'

def figure_data(spec):
    return 'data:image/svg+xml;base64,'+base64.b64encode(svg(spec).encode('utf8')).decode('ascii')

def write_atlas(dest):
    if dest.suffix.lower()!='.html':
        raise ValueError('atlas expects an .html path')
    lib=json.loads((ASSETS/'science.json').read_text(encoding='utf8'))
    swatches=''.join(f'<div><i style="background:{v}"></i>{n}<small>{v}</small></div>' for n,v in PALETTE.items())
    titles=[('参数响应、分布与尾时延','四组方案固定用色与点形，沿同一口径比较均值与波动'),
            ('样本分布与组间差异','原始观测、统计区间与多指标轮廓'),
            ('密度、相关性与曲面','密度用顺序色阶，正负变化以零为中心，色条独立标注')]
    sheets=[]
    for page,keys in enumerate(lib['sheets']):
        charts=[]
        for j,k in enumerate(keys):
            item=lib['items'][k]
            spec=dict(item['spec'])
            if page==0 and j==0:spec['wide']=True
            if page==0 and j==1:spec['tall']=True
            title=escape(item['name'])
            charts.append(f'<section><h2><b>{chr(97+j)}</b>{title}</h2><div><img alt="{title}" src="{figure_data(spec)}"></div></section>')
        title,sub=titles[page]
        sheets.append(f"""<article class="sheet p{page}"><header><h1>{title}</h1>
        <p><strong>科研论文风格</strong>　·　{sub}</p></header>
        <main>{''.join(charts)}</main><footer><div class="palette">{swatches}</div>
        <aside><span>科研图谱　/　0{page+1}</span>独立模拟数据　·　用于展示统计图形与配色<span>共 {len(keys)} 幅图</span></aside></footer></article>""")
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text("""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>科研论文风格 · 统计图谱</title>
    <style>
    *{box-sizing:border-box;margin:0}body{background:#eef2f7;color:#202934;font-family:'Noto Serif SC','SimSun',serif}
    .sheet{width:min(100%,1200px);margin:22px auto;background:white;aspect-ratio:3/4;container-type:inline-size;display:flex;flex-direction:column;overflow:hidden}
    header{text-align:left;margin:0 2.7cqw 1.3cqw;padding:1.6cqw 0 1cqw;border-bottom:.2cqw solid #c00000}
    h1{font-size:4.7cqw;letter-spacing:.12cqw;line-height:1.32;font-weight:800;color:#c00000}
    header p{font-size:1.97cqw;color:#405f7c;line-height:1.6;font-weight:600}strong{color:#202934}
    main{min-height:0;flex:auto;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.5cqw 2.1cqw;margin:0 2.7cqw}
    .p0 main{grid-template-columns:1.11fr 1fr;grid-template-rows:1.04fr 1fr 1fr}
    .p0 section:first-child{grid-column:1/-1}.p0 section:nth-child(2){grid-row:2/4}
    .p1 main{grid-template-rows:repeat(4,minmax(0,1fr))}.p2 main{grid-template-rows:repeat(3,minmax(0,1fr))}
    section{display:flex;flex-direction:column;min-height:0;gap:1cqw;min-width:0}
    h2{display:flex;align-items:center;gap:1.3cqw;line-height:1.3;font-size:2cqw;letter-spacing:.035cqw;background:#f3f5f7}
    b{font:600 2.8cqw/3.4cqw 'Times New Roman',serif;text-align:center;width:4.4cqw;color:white;background:#405f7c}
    section:first-child b{background:#c00000}
    section div{flex:1;min-height:0;position:relative}img{width:100%;height:100%;display:block;position:absolute;object-fit:contain;cursor:zoom-in}
    footer{margin:1.4cqw 2.7cqw 1.5cqw;border-top:1px solid #d0dce9;padding-top:1.25cqw}
    .palette{display:grid;grid-template-columns:repeat(8,1fr);gap:.75cqw;font-size:1.65cqw;text-align:center;font-weight:700;line-height:1.5}
    i{display:block;height:3.2cqw;border-radius:.55cqw;margin-bottom:.24cqw;box-shadow:inset 0 0 0 1px #364f6a0d}
    small{display:block;font:1.45cqw/1.14 'Times New Roman',serif}
    aside{display:flex;justify-content:space-between;border-top:1px solid #a5bbd1;margin-top:1.1cqw;font-size:1.55cqw;color:#425775;padding-top:.8cqw}
    dialog{margin:auto;border:none;width:94vw;height:88vh}dialog img{cursor:zoom-out;padding:14px}dialog::backdrop{background:#1b283ecc}
    @page{size:1200px 1600px;margin:0}@media print{.sheet{margin:0;break-after:page;width:1200px;height:1600px;print-color-adjust:exact;-webkit-print-color-adjust:exact}.sheet:last-of-type{break-after:auto}dialog{display:none}}
    </style>"""+''.join(sheets)+"""<dialog><img alt="图形预览"></dialog><script>
    const dialog=document.querySelector('dialog');document.querySelectorAll('section img').forEach(el=>el.onclick=()=>{dialog.firstChild.src=el.src;dialog.showModal()});dialog.onclick=()=>dialog.close();
    </script></html>""",encoding='utf8')
    print(dest)
