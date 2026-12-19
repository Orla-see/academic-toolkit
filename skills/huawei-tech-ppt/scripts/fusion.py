"""Bridge between the pinned upstream skill and the mixed-layout renderer."""
from pathlib import Path
from functools import lru_cache
import copy
import hashlib
import importlib.util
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
    api.save(output / 'diagram-audit.json', dict(diagrams=audit, visual_review_required=True))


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
        if operation == 'plan':
            return planning
    html = document(deck, root)
    for page in deck['slides']:
        for pane in page.get('panes', []):
            for b in pane['blocks']:
                if isinstance(b, dict) and b.get('type') == 'diagram' and deck.get('diagram_contract') == 1:
                    core_visual(b, True)
    check = dict(ok=True, errors=[], warnings=[], visual_review_required=True)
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
