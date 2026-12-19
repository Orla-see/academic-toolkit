"""Bridge between the pinned upstream skill and the mixed-layout renderer."""
from pathlib import Path
from functools import lru_cache
import copy
import hashlib
import importlib.util
import re
import sys
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def core():
    local = ROOT / 'core'
    repo = ROOT.parents[1] / 'tools/huawei-html-ppt/skills/huawei-html-ppt'
    folder = (local if local.is_dir() else repo) / 'scripts'
    if not (folder / 'ppt.py').is_file():
        raise ValueError('缺少原版。请在 academic-toolkit 根目录执行 git submodule update '
                         '--init tools/huawei-html-ppt，再运行 tools/install_ppt.py。')
    spec = importlib.util.spec_from_file_location('original_ppt', folder / 'ppt.py')
    api = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(folder))
    try:
        spec.loader.exec_module(api)
    finally:
        sys.path.pop(0)
    return api


def core_visual(block, strict=False):
    """Use upstream validation and rendering on the unmodified chart or graph."""
    api = core()
    data = block['data']
    if block['type'] == 'diagram' and not data.get('elements'):
        raise ValueError('empty component diagram')
    probe = dict(title='component', style='insight-analysis', diagram_contract=int(strict),
                 slides=[dict(title='component', layout='insight-mechanism', conclusion='component',
                              panels=[dict(title='', blocks=[block])])])
    result = api.validate(probe)
    if not result['ok']:
        raise ValueError('; '.join(result['errors']))
    engine = api.render_style_deck
    if block['type'] == 'chart':
        return engine.chart_svg(data), None
    graph = engine.prepare_diagram(data)
    return engine.svg(graph), graph


def mixed(deck):
    return any('panes' in p or ('evidence' in p and 'question' in p and 'panels' not in p and 'topics' not in p)
               or p.get('layout') == 'cover' for p in deck.get('slides', []))


def layout_plan(deck):
    from render import choose_layout
    pages = []
    for n, page in enumerate(deck['slides'], 1):
        if 'panels' in page or 'topics' in page:
            raise ValueError('原版整页用 panels/topics，混排页用 panes。请统一页面格式。')
        pages.append(dict(page=n, layout=choose_layout(page)))
    return pages


def looks_like_flow(block, root):
    """Flag repeated box/arrow drawings for review. Never execute or fetch SVG content."""
    if block.get('visual_kind') == 'flow':
        return True
    if block.get('type') == 'diagram':
        kinds = [e.get('type') for e in block['data'].get('elements', []) if isinstance(e, dict)]
        return kinds.count('rect') >= 4 and kinds.count('arrow') >= 3
    if root is None or not str(block.get('image','')).lower().endswith('.svg'):
        return False
    base = Path(root).resolve()
    try:
        path = (base / block['image']).resolve()
        if not path.is_relative_to(base) or path.stat().st_size > 4_000_000:
            return False
        raw = path.read_bytes()
        if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:
            return False
        nodes = list(ElementTree.fromstring(raw).iter())
    except (OSError, ElementTree.ParseError, ValueError):
        return False
    boxes = sum(el.tag.split('}')[-1] == 'rect' for el in nodes)
    arrows = sum(bool(el.get('marker-end') or 'marker-end:' in el.get('style','')) for el in nodes)
    return boxes >= 4 and arrows >= 3


def evidence_review(deck, root=None):
    """Editorial prompts only. Counting exhibits cannot establish visual quality."""
    images, warnings, groups, ribbons, body, thin = [], [], {}, [], [], []
    flows, examples, reused_layouts = {}, [], []
    technical = deck.get('density') == 'dense' and deck.get('audience') != 'intro'
    for n, page in enumerate(deck['slides'], 1):
        if page.get('layout') == 'cover':
            continue
        body.append(n)
        if page.get('layout') == 'mechanism' and not page.get('auto_planned'):
            reused_layouts.append(n)
        if page.get('conclusion') or ('conclusion' not in page and
                page.get('layout') in ('brief', 'wide') and page.get('lead')):
            ribbons.append(n)
        exhibits = 0
        for j, pane in enumerate(page.get('panes', []), 1):
            for k, block in enumerate(pane['blocks'], 1):
                if not isinstance(block, dict):
                    continue
                fig_id = f'{n:02d}-{j}-{k}'
                if looks_like_flow(block, root):
                    flows.setdefault(n, []).append(fig_id)
                if technical and n == body[0] and 'image' in block:
                    role = block.get('role')
                    example = role == 'example' or (not role and re.search(
                        r'示例|举例|例子|算例|类比|toy example', str(block.get('alt','')), re.I))
                    height = int(block.get('height') or 0)
                    if example and (not height or height > 180):
                        examples.append(fig_id)
                if set(block).intersection(('image','diagram','science','math','table')) or block.get('type') in ('diagram','chart'):
                    exhibits += 1
                if 'image' in block:
                    images.append(dict(figure=f'{n:02d}-{j}-{k}', page=n,
                        file=Path(block['image']).name, origin=block.get('origin') or 'unknown',
                        citation=block.get('citation') or '', alt=block.get('alt',''),
                        check='manual', visual_review_required=True))
        if exhibits < 2:
            thin.append(n)
        key = page.get('evidence_group')
        if key:
            groups.setdefault(str(key), []).append(n)
        else:
            match = re.search(r'\bBS\s*\d+\b', page['title'], re.I)
            if match:
                groups.setdefault(match[0].upper().replace(' ',''), []).append(n)
    if examples:
        warnings.append('首页示例图未限高或高度较大：' + ', '.join(examples) +
                        '。检查是否占用主证据位置，优先展示基线、改动和验证依据。')
    if technical and flows:
        paired = [n for n, ids in flows.items() if len(ids) >= 2]
        adjacent = [n for n in flows if n-1 in flows or n+1 in flows]
        if paired or adjacent:
            nums = sorted(set(paired + adjacent))
            warnings.append(f'第 {nums} 页同页或相邻页重复框图。核对是否需要拓扑，考虑用时间轴、内存布局、差异公式或实测对照。')
    if technical and len(body) >= 4 and len(reused_layouts) >= .8 * len(body):
        warnings.append(f'第 {reused_layouts} 页显式指定 mechanism，自动选版未生效。请检查各页证据是否适合相同版式。')
    if len(body) >= 4 and len(ribbons) >= .8 * len(body):
        warnings.append(f'{len(ribbons)}/{len(body)} 页有分析结论栏。删去复述标题或流程的栏。')
    if len(body) > 6 and deck.get('density') != 'brief':
        warnings.append('若为单主题短汇报，先尝试归并为 3–5 页，保留用户指定的范围与篇幅。')
    for group, nums in groups.items():
        if len(nums) >= 2:
            warnings.append(f'{group} 出现在第 {nums} 页。核对数据口径与问题，可合并时集中对照。')
    if thin and deck.get('density') == 'dense':
        warnings.append(f'第 {thin} 页少于两组图表或公式。检查是否适合合页，勿为凑数配图。')
    missing = [x['figure'] for x in images if x['origin']=='unknown' or not x['citation']]
    if missing:
        warnings.append('图片缺少来源类别或出处，请核对原图与自绘图：' + ', '.join(missing))
    if len(images) >= 3 and not any(x['origin'] in ('paper','report','user') for x in images):
        warnings.append('未登记论文、报告或用户原图。核对是否遗漏可复用的原始证据。')
    return dict(images=images, conclusion_pages=ribbons, evidence_groups=groups,
                possible_flow_figures=flows, opening_examples=examples,
                warnings=warnings, visual_review_required=True)


def source_files(deck, root, output):
    """Make local image references in the saved model independently replayable."""
    from diagrams import BUILD
    api = core()
    model = copy.deepcopy(deck)
    folder = output / 'diagrams'
    folder.mkdir(parents=True, exist_ok=True)
    audit = []
    def asset(obj, key):
        path = (root / obj[key]).resolve()
        if not path.is_relative_to(root):
            raise ValueError('image must be inside the input directory')
        blob = path.read_bytes()
        dest = output / 'images' / (hashlib.sha256(blob).hexdigest() + path.suffix.lower())
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(blob)
        obj[key] = dest.relative_to(output).as_posix()
    if model.get('logo'):
        asset(model, 'logo')
    for n, page in enumerate(model['slides'], 1):
        for j, pane in enumerate(page.get('panes', []), 1):
            for k, b in enumerate(pane['blocks'], 1):
                if not isinstance(b, dict):
                    continue
                name = f'{n:02d}-{j}-{k}'
                if 'image' in b:
                    asset(b, 'image')
                    continue
                if 'science' in b:
                    from science import svg as statistical_svg
                    spec = b['science']
                    svg, graph = statistical_svg(spec), None
                    api.save(folder / (name+'.json'),spec)
                    report = dict(kind=spec['kind'],check='statistical-input',ok=True)
                elif 'diagram' in b:
                    spec = b['diagram']
                    plot = BUILD[spec['kind']](spec)
                    svg = plot.svg(spec['alt'])
                    graph = dict(width=plot.w, height=plot.h, title=spec['alt'], elements=plot.elements)
                    report = dict(kind=spec['kind'], check='generator', ok=True)
                elif b.get('type') in ('diagram','chart'):
                    strict = deck.get('diagram_contract') == 1
                    svg, graph = core_visual(b, strict)
                    if graph and (strict or b['data'].get('acceptance')):
                        report = api.diagram_audit.audit(b['data'], required=strict)
                    else:
                        report = dict(kind=b['type'], check='structure', ok=True)
                else:
                    continue
                ElementTree.fromstring(svg)
                (folder / (name+'.svg')).write_text(svg, encoding='utf-8')
                if graph:
                    api.render_style_deck.drawio(graph, folder / (name+'.drawio'))
                audit.append(dict(figure=name, **report))
    api.save(output / 'deck-model.json', model)
    api.save(output / 'diagram-audit.json', dict(diagrams=audit, **evidence_review(model, output)))


def mixed_run(operation, request, path, output):
    from render import document
    api = core()
    deck = request.get('deck', request)
    root = path.resolve().parent
    story = None
    if any('evidence' in p for p in deck['slides']):
        from story import outline, materialize
        story = outline(deck)
        if operation != 'plan':
            deck = materialize(deck, story)
    if operation != 'plan':
        from story import bind_group_styles
        deck = bind_group_styles(deck)
    pages = layout_plan(deck) if operation != 'plan' or not story else None
    if operation != 'validate':
        context = request if 'deck' in request else dict(request, deck=deck)
        planning = api.plan(context)
        if story:
            planning['story'] = story
            if pages is None:
                planned = {p['page']:p['layout'] for p in story['pages']}
                from render import choose_layout
                pages = [dict(page=i,layout=planned[i] if i in planned else choose_layout(p))
                         for i,p in enumerate(deck['slides'],1)]
        planning['mixed_layouts'] = pages
        if story and operation == 'plan':
            return planning
        planning['editorial_review'] = evidence_review(deck, root)
        if operation == 'plan':
            return planning
    html = document(deck, root)
    for page in deck['slides']:
        for pane in page.get('panes', []):
            for b in pane['blocks']:
                if isinstance(b, dict) and b.get('type') == 'diagram' and deck.get('diagram_contract') == 1:
                    core_visual(b, True)
    check = dict(ok=True, errors=[], warnings=evidence_review(deck, root)['warnings'], visual_review_required=True)
    if story:
        check['warnings'].extend(story['warnings'])
    if operation == 'validate':
        return check
    if not output:
        raise ValueError('render requires an output directory')
    target = Path(output).resolve()
    if target == root or target == ROOT or ROOT in target.parents:
        raise ValueError('请使用技能目录外独立的输出子目录')
    source_files(deck, root, target)
    api.save(target / 'plan.json', planning)
    api.save(target / 'validation.json', check)
    (target / 'report.html').write_text(html, encoding='utf-8')
    return dict(html=str(target/'report.html'), deck=str(target/'deck-model.json'),
                plan=str(target/'plan.json'), validation=check)
