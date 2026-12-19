"""Offline figure browser and reusable block examples."""
from html import escape
from pathlib import Path
import base64,json
from diagrams import diagram

ASSETS=Path(__file__).resolve().parent.parent/'assets'

def write_gallery(dest):
    if dest.suffix.lower()!='.html':
        raise ValueError('gallery expects a .html output path')
    cards=[]
    science_file=ASSETS/'science.json'
    notice=''
    if science_file.exists():
        try:
            from science import svg as scientific_svg
        except ValueError:
            notice='本环境未加载科研绘图库。安装 NumPy 与 Matplotlib 后可生成统计图。'
        else:
            catalog=json.loads(science_file.read_text(encoding='utf8'))
            for n,item in enumerate(catalog['items'].values(),1):
                spec=item['spec']
                blob=base64.b64encode(scientific_svg(spec).encode('utf8')).decode()
                code=escape(json.dumps({'science':spec},ensure_ascii=False,indent=2))
                title=escape(item['name'])
                cards.append(f"""<article class="science" data-cat="{escape(item['category'])}">
                <header><b>{n:02}　{title}</b><span>科研论文风格</span></header>
                <img src="data:image/svg+xml;base64,{blob}" alt="{title}">
                <p>{escape(item['guide'])}</p><details><summary>查看可复用参数　{escape(spec['kind'])}</summary>
                <button class="copy">复制 JSON</button><pre>{code}</pre></details></article>""")
    offset=len(cards)
    for n,item in enumerate(json.loads((ASSETS/'figures.json').read_text(encoding='utf8')),1):
        spec=item['diagram']
        svg=base64.b64encode(diagram(spec).encode('utf8')).decode()
        code=escape(json.dumps({'diagram':spec},ensure_ascii=False,indent=2))
        source=escape(item['source'])
        if item.get('url'):
            source=f'<a href="{escape(item["url"])}" target="_blank" rel="noopener">{source} ↗</a>'
        cards.append(f"""<article data-cat="{escape(item['category'])}">
        <header><b>{n+offset:02}　{escape(item['name'])}</b><span>{source}</span></header>
        <h2>{escape(item['question'])}</h2>
        <img src="data:image/svg+xml;base64,{svg}" alt="{escape(spec['alt'])}">
        <p>{escape(item['guide'])}</p><details><summary>查看可复用参数　{escape(spec['kind'])}</summary>
        <button class="copy">复制 JSON</button><pre>{code}</pre></details></article>""")
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>技术图形资源库</title><style>
*{box-sizing:border-box}body{background:#f4f6f8;margin:0 auto;max-width:1490px;padding:32px 4%;font:16px/1.55 "Microsoft YaHei",sans-serif;color:#192d3c}h1{font-size:32px;color:#b90000;margin:0}p{margin:6px 0 12px;color:#495966}
nav{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}button,summary{cursor:pointer}button{font:inherit;padding:5px 17px;color:#243b4b;border:1px solid #c6d2dc;background:white;border-radius:4px}button.active{background:#173c55;color:white;border-color:#173c55}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;align-items:start}article{background:white;border:1px solid #d9e0e6;padding:20px 24px;min-width:0;border-radius:6px}header{display:flex;flex-wrap:wrap;justify-content:space-between;border-bottom:1px solid #dfe5ea;padding-bottom:10px}b{color:#b80000}a,summary{color:#135a86;text-decoration:none}a:hover{text-decoration:underline}h2{font-size:21px;margin:16px 0 8px}img{width:100%;height:clamp(210px,20vw,310px);object-fit:contain;cursor:zoom-in}article p{min-height:3.2em;font-size:15px}details{border-top:1px solid #dce3e9;padding-top:12px}pre{overflow:auto;background:#f5f6f7;padding:12px}dialog{border:none;max-width:95vw;cursor:zoom-out}dialog img{width:86vw;height:80vh;cursor:zoom-out}dialog::backdrop{background:#142738be}.copy{margin-top:12px;font-size:14px}
@media(max-width:880px){main{grid-template-columns:1fr}}@media print{article{break-inside:avoid}nav,details{display:none}}
.science b{color:#202934}.science header{background:#f3f5f7;padding:9px 12px;border:none;border-left:4px solid #c00000}.science img{margin:12px 0}.science span{color:#405f7c}pre{max-height:23em}
button.active{background:#c00000;border-color:#c00000}h1{color:#c00000}a,summary{color:#405f7c}
</style><h1>技术图形资源库</h1>""" + notice + """
<p>先看要回答的问题，再选图。点击图形放大，展开参数可复制到证据块中。所有数据仅作演示，论文链接指向设计参考。</p>
<nav></nav><main>""" + ''.join(cards) + """</main><dialog><img alt="放大预览"></dialog><script>
const cards=[...document.querySelectorAll('article')],dlg=document.querySelector('dialog');
for(const c of ['全部',...new Set(cards.map(a=>a.dataset.cat))]){
 const b=document.createElement('button');b.textContent=c;b.classList.toggle('active',c==='全部');
 b.onclick=()=>{document.querySelectorAll('nav button').forEach(e=>e.classList.toggle('active',e===b));cards.forEach(a=>a.hidden=c!=='全部'&&a.dataset.cat!==c)};
 document.querySelector('nav').append(b);
}
for(const a of cards){
 const img=a.querySelector('img');img.onclick=()=>{dlg.firstElementChild.src=img.src;dlg.showModal()};
 const button=a.querySelector('.copy');button.onclick=async()=>{const pre=a.querySelector('pre');try{await navigator.clipboard.writeText(pre.textContent);button.textContent='已复制'}catch{const r=document.createRange();r.selectNodeContents(pre);const s=getSelection();s.removeAllRanges();s.addRange(r);button.textContent='已选中，请复制'}};
}
dlg.onclick=()=>dlg.close();
</script></html>"""
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(html,encoding='utf8')
    print(dest)
