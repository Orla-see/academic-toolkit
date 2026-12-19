"""Build a standalone Chinese technical presentation. Python 3.9+, standard library."""
from pathlib import Path
from html import escape
import re, base64, argparse, json
from diagrams import diagram

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
layouts = {'mechanism':2, 'compare':4, 'pair':2, 'benchmark':2, 'brief':2, 'wide':1, 'cover':0, 'research':4}
def inline(t):
    t = escape(str(t))
    for token,tag in [('**','b'),('[[','em'),('~~','strong')]:
        end = ']]' if token == '[[' else token
        t = re.sub(re.escape(token)+r'(.+?)'+re.escape(end),rf'<{tag}>\1</{tag}>',t)
    return t.replace('\n','<br>')

def percent(width):
    v = float(width)
    if not 0 < v <= 100:
        raise ValueError("percent out of range")
    return f'{v:g}%'

def table(obj):
    rows = obj['table']
    n = len(rows[0])
    if not n or len(rows)<2 or any(len(r)!=n for r in rows):
        raise ValueError("table needs header and matching body rows")
    widths = obj.get('widths',[100/n]*n)
    if len(widths)!=n or abs(sum(widths)-100)>.1:
        raise ValueError("widths must total 100")
    cols = ''.join(f'<col style="width:{percent(w)}">' for w in widths)
    colors = obj.get('colors',[])
    if any(c not in ('','blue','green','peach','rose','gray') for c in colors):
        raise ValueError('unrecognized table color')
    html = f'<table class="{"numeric" if obj.get("numeric") else ""}"><colgroup>{cols}</colgroup>'
    for i,row in enumerate(rows):
        tag='th' if i==0 else 'td'
        html += '<tr>'
        for j,cell in enumerate(row):
            shade = colors[j] if j<len(colors) else ''
            html += f'<{tag} class="{shade}">{inline(cell)}</{tag}>'
        html += '</tr>'
    return html+'</table>'

def image(root, filename, alt):
    path = (root/filename).resolve()
    if not path.is_relative_to(root):
        raise ValueError('copy local images beside JSON or into its subfolder')
    kind = {'.png':'png','.jpg':'jpeg','.jpeg':'jpeg','.webp':'webp','.svg':'svg+xml'}[path.suffix.lower()]
    data = base64.b64encode(path.read_bytes()).decode('ascii')
    return f'<img alt="{escape(alt)}" src="data:image/{kind};base64,{data}">'

def block(root,b):
    if isinstance(b,str):
        return '<p>'+inline(b)+'</p>'
    if 'image' in b or 'diagram' in b or 'science' in b or b.get('type') in ('chart','diagram'):
        h = int(b.get('height',0))
        if not 0 <= h <= 820:
            raise ValueError('image height in px')
        size = f'flex:0 0 {h}px;' if h else ''
        if 'science' in b:
            from science import svg
            spec=b['science']
            data=base64.b64encode(svg(spec).encode('utf8')).decode('ascii')
            visual=f'<img alt="{escape(spec["alt"])}" src="data:image/svg+xml;base64,{data}">'
        elif b.get('type') in ('chart','diagram'):
            from fusion import core_visual
            svg, _ = core_visual(b)
            data=base64.b64encode(svg.encode('utf8')).decode('ascii')
            alt=escape(b['data'].get('title','技术图表'))
            visual=f'<img alt="{alt}" src="data:image/svg+xml;base64,{data}">'
        elif 'diagram' in b:
            spec=b['diagram']
            data=base64.b64encode(diagram(spec).encode('utf8')).decode('ascii')
            visual=f'<img alt="{escape(spec["alt"])}" src="data:image/svg+xml;base64,{data}">'
        else:
            visual=image(root,b['image'],b['alt'])
        return f'<figure style="{size}">'+visual+'</figure>'
    if 'table' in b:
        return table(b)
    if 'steps' in b:
        return '<ol>'+''.join('<li>'+inline(item)+'</li>' for item in b['steps'])+'</ol>'
    tags = {'sub':'h3','note':'p','math':'p','finding':'p','caption':'p','point':'p'}
    key, = b
    tag=tags[key]
    return f'<{tag} class="{key}">{inline(b[key])}</{tag}>'

def choose_layout(page):
    explicit = page.get('layout','auto')
    if explicit != 'auto':
        return explicit
    panes = page.get('panes',[])
    if len(panes)==1: return 'wide'
    if len(panes)==4: return 'compare'
    if len(panes)!=2:
        raise ValueError('auto expects 1, 2 or 4 panes. Use layout=cover for a cover.')
    purpose = page.get('purpose')
    if purpose in ('mechanism','benchmark','brief'):
        return purpose
    blocks = [b for p in panes for b in p['blocks'] if isinstance(b,dict)]
    tables = [b for b in blocks if 'table' in b]
    headings = ' '.join([page['title']] + [p.get('title','') for p in panes])
    if any(t.get('numeric') for t in tables) and (
        len(tables)>1 or re.search(r'性能|成本|时延|吞吐|对标|实测|外推|仿真|评测|延迟|加速比',headings)):
        return 'benchmark'
    if any(b.get('type')=='chart' or 'science' in b for b in blocks): return 'benchmark'
    if any('math' in b or 'diagram' in b or b.get('type')=='diagram' for b in blocks) or sum('image' in b for b in blocks)>1 or any(
        len(p['blocks'])>=6 for p in panes):
        return 'mechanism'
    return 'brief'

def slide(root,page,num,total,logo):
    mode = choose_layout(page)
    panes = page.get('panes',[])
    if layouts[mode]!=len(panes):
        raise ValueError(f'{mode} needs {layouts[mode]} panes')
    props = ''
    if 'split' in page:
        x = float(page['split'])
        if not 25<=x<=75: raise ValueError('split 25..75')
        props += f'--left:{x}fr;--right:{100-x}fr;'
    if mode=='compare':
        props += '--top:'+percent(page.get('top',57))+';'
    out=f'<article class="{mode}" style="{props}" id="s{num}"><header><h1>{inline(page["title"])}</h1>'
    lead = page.get('lead','')
    # Older brief/wide pages used the lead as their conclusion.
    legacy = page.get('layout') in ('brief','wide') and 'conclusion' not in page
    conclusion = page.get('conclusion',lead if legacy else '')
    if mode=='cover' and conclusion:
        raise ValueError('cover takes lead, not conclusion')
    if conclusion and lead and not legacy:
        raise ValueError('use one of lead or conclusion, not both')
    if conclusion:
        out += f'<aside><b>分析结论</b><div>{inline(conclusion)}</div></aside>'
    elif lead:
        out+=f'<div class="lead">{inline(lead)}</div>'
    out += '</header><main>'
    for pane in panes:
        title = pane.get('title','')
        out+='<section'+(' class="spread"' if pane.get('spread') else '')+'>'
        if title: out+='<h2>'+inline(title)+'</h2>'
        out+=''.join(block(root,b) for b in pane['blocks'])+'</section>'
    out += '</main><footer>'
    if mode!='cover':
        out += f'<span>{num:02} / {total:02}</span>'
    return out + '<span>'+inline(page.get('source',''))+'</span>'+logo+'</footer></article>'

def document(spec,root):
    if any('evidence' in s for s in spec['slides']):
        from story import outline, materialize
        spec=materialize(spec,outline(spec))
    from story import bind_group_styles
    spec=bind_group_styles(spec)
    slides=spec['slides']
    if not slides: raise ValueError("empty deck")
    logo = image(root,spec['logo'],'HUAWEI') if spec.get('logo') else ''
    result=[]
    for n,p in enumerate(slides,1):
        try: result.append(slide(root,p,n,len(slides),logo))
        except Exception as e: raise ValueError(f'page {n}: {e}') from e
    labels=spec.get('labels',[])
    if labels and len(labels)!=len(slides): raise ValueError('one label per page')
    buttons=''.join(f'<button data-n="{i}">{escape(t)}</button>' for i,t in enumerate(labels))
    parts={'TITLE':escape(spec['title']),'PAGES':'\n'.join(result),'BUTTONS':buttons,
           'STYLE':(ASSETS/'style.css').read_text(encoding='utf8')}
    html=re.sub(r'@@([A-Z]+)@@',lambda m:parts[m[1]],(ASSETS/'viewer.html').read_text(encoding='utf8'))
    if spec.get('density') == 'dense':
        html = html.replace('<body>', '<body class="dense">', 1)
    return html

def render(path,out):
    html=document(json.loads(path.read_text(encoding='utf-8-sig')),path.resolve().parent)
    if out.suffix.lower()!='.html': raise ValueError("output must end in .html")
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(html,encoding='utf8')
    print(f'{out.stat().st_size} bytes')
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path)
    cli.add_argument('output',type=Path)
    args=cli.parse_args()
    render(args.input,args.output)
