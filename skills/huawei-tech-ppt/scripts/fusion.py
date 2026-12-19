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
    return any('panes' in p or p.get('layout') == 'cover' for p in deck.get('slides', []))


def layout_plan(deck):
    from render import choose_layout
    pages = []
    for n, page in enumerate(deck['slides'], 1):
        if 'panels' in page or 'topics' in page:
            raise ValueError('原版整页用 panels/topics，混排页用 panes。请统一页面格式。')
        pages.append(dict(page=n, layout=choose_layout(page)))
    return pages


def evidence_review(deck):
    """Editorial prompts only. Counting exhibits cannot establish visual quality."""
    images, warnings, groups, ribbons, body, thin = [], [], {}, [], [], []
    for n, page in enumerate(deck['slides'], 1):
        if page.get('layout') == 'cover':
            continue
        body.append(n)
        if page.get('conclusion') or ('conclusion' not in page and
                page.get('layout') in ('brief', 'wide') and page.get('lead')):
            ribbons.append(n)
        exhibits = 0
        for j, pane in enumerate(page.get('panes', []), 1):
            for k, block in enumerate(pane['blocks'], 1):
                if not isinstance(block, dict):
                    continue
                if set(block).intersection(('image','diagram','math','table')) or block.get('type') in ('diagram','chart'):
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
                if 'diagram' in b:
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
    api.save(output / 'diagram-audit.json', dict(diagrams=audit, **evidence_review(model)))


def mixed_run(operation, request, path, output):
    from render import document
    api = core()
    deck = request.get('deck', request)
    root = path.resolve().parent
    pages = layout_plan(deck)
    if operation != 'validate':
        context = request if 'deck' in request else dict(request, deck=deck)
        planning = api.plan(context)
        planning['mixed_layouts'] = pages
        planning['editorial_review'] = evidence_review(deck)
        if operation == 'plan':
            return planning
    html = document(deck, root)
    for page in deck['slides']:
        for pane in page.get('panes', []):
            for b in pane['blocks']:
                if isinstance(b, dict) and b.get('type') == 'diagram' and deck.get('diagram_contract') == 1:
                    core_visual(b, True)
    check = dict(ok=True, errors=[], warnings=evidence_review(deck)['warnings'], visual_review_required=True)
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
