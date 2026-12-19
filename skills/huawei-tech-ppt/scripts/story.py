"""Plan a technical argument before materializing any panes. No external dependencies."""
from collections import Counter

# Data the writer actually has, not keywords in the headline, drives the recommendation.
KINDS = {
    'architecture': ('mechanism', '原图或层栈', ['stack']),
    'mapping': ('mechanism', '逻辑与物理布局', ['blocks','memory']),
    'matrix': ('mechanism', '矩阵或滑窗', ['tile','windows']),
    'routing': ('mechanism', '路由关系', ['experts','route']),
    'formula': ('mechanism', '差异公式', []),
    'baseline': ('compare', '基线', []), 'change': ('compare', '改动', []),
    'contrast': ('compare', '同口径差异', []),
    'trace': ('benchmark', '时间轨迹', ['lanes']),
    'sweep': ('benchmark', '参数扫描', ['sweep']),
    'tradeoff': ('benchmark', '双指标权衡', ['tradeoff']),
    'measurement': ('benchmark', '测量与分母', []),
    'boundary': ('brief', '适用边界', []), 'decision': ('brief', '判断与行动', []),
    'risk': ('brief', '反例或风险', []),
}
STATS = {
    'response':('benchmark','响应与波动',['response']),
    'distribution':('benchmark','分布与样本',['raincloud','violin','boxplot','ridge','density']),
    'replicates':('benchmark','条件间均值与重复观测',['grouped']),
    'quantile':('benchmark','累积分布与分位数',['ecdf']),
    'association':('benchmark','相关性与联合分布',['joint','heatmap']),
    'uncertainty':('benchmark','效应及区间',['interval']),
    'composition':('benchmark','分组构成',['stacked']),
    'multivariate':('benchmark','多指标轮廓',['profiles']),
    'field':('benchmark','二维场与方向变化',['heatmap','surface','polar']),
}
KINDS.update(STATS)
LABELS = {'mechanism':'机制与执行路径', 'compare':'方案差异', 'benchmark':'性能与瓶颈', 'brief':'结论与边界'}
SIZES = {'mechanism':2,'benchmark':2,'brief':2,'compare':4,'wide':1,'pair':2}

SIZES['research']=4

def classify(page, roles):
    explicit = page.get('focus')
    if explicit:
        if explicit not in LABELS:
            raise ValueError('focus must be one of ' + ', '.join(LABELS))
        return explicit, '按已确认的页面问题分类'
    kinds = set(roles)
    if {'baseline','change'} <= kinds or 'contrast' in kinds:
        return 'compare', '有同一对象的基线与改动，优先并排比较'
    if 'decision' in kinds and roles[0] == 'decision':
        return 'brief', '以建议和适用条件为主'
    if kinds.intersection(('trace','sweep','tradeoff')):
        return 'benchmark', '有时序、参数扫描或双指标数据，需要统一读数尺度'
    votes = Counter(KINDS[k][0] for k in roles)
    focus = max(votes, key=votes.get)
    return focus, '主证据为' + KINDS[roles[0]][1] + '，按证据组合选择' + LABELS[focus]

def plan_page(page, number):
    ev = page['evidence']
    if not page.get('question','').strip() or not page.get('claim','').strip() or not ev:
        raise ValueError(f'page {number}: provide question, claim and evidence')
    roles = [e['kind'] for e in ev]
    for e in ev:
        if e['kind'] not in KINDS or not e.get('title'):
            raise ValueError(f'page {number}: unknown evidence kind or missing title')
    category, reason = classify(page, roles)
    mode = page.get('layout','auto')
    if mode == 'auto':
        mode = category
        if len(ev) == 1:
            mode = 'wide'
            reason += '。单组证据整幅展示'
        elif category=='benchmark' and len(ev)==4 and roles[0]=='response' and all(k in STATS for k in roles):
            mode='research'
            reason+='。横幅呈现参数响应，下排三图对照波动、分布和尾部。'
        elif category == 'compare' and len(ev) < 4:
            mode = 'pair'
            reason += '。采用双栏对照，避免空占下排'
    else:
        reason += '。沿用明确指定的版式'
    if mode not in SIZES or len(ev) < SIZES[mode]:
        raise ValueError(f'page {number}: layout {mode} cannot be filled by the available evidence')
    # Start with two main exhibits. Supporting exhibits can be attached to either column.
    count = SIZES[mode]
    groups = [[] for _ in range(count)]
    visuals = []
    order = list(range(len(ev)))
    if category == 'compare' and {'baseline','change'} <= set(roles) and not any('slot' in e for e in ev):
        first = [roles.index('baseline'),roles.index('change')]
        order = first + [i for i in order if i not in first]
    for position, idx in enumerate(order):
        item = ev[idx]
        dest = item.get('slot', position % count + 1)
        if type(dest) is not int or not 1 <= dest <= count:
            raise ValueError(f'page {number}: invalid slot')
        groups[dest-1].append(idx)
        visuals.append(dict(title=item['title'], role=KINDS[item['kind']][1],
                            candidates=KINDS[item['kind']][2], source=item.get('source','')))
    if not all(groups):
        raise ValueError(f'page {number}: evidence leaves an empty pane')
    return dict(page=number, question=page['question'], claim=page['claim'],
                category=LABELS[category], layout=mode, reason=reason,
                visuals=visuals, groups=[[ev[i]['title'] for i in group] for group in groups],
                indices=groups)

def outline(deck):
    pages, warnings, seen = [], [], {}
    for i, page in enumerate(deck['slides'],1):
        if 'evidence' not in page:
            continue
        if any(k in page for k in ('panes','panels','topics')):
            raise ValueError('use evidence before creating panes, do not mix both in a slide')
        plan = plan_page(page,i)
        pages.append(plan)
        for key in ('question','claim','evidence_group'):
            value = page.get(key)
            if value:
                if (key,value) in seen:
                    warnings.append(f'第 {seen[key,value]}、{i} 页存在相同的 {key}，核对是否合页。')
                seen[key,value] = i
        if not page.get('source') and not all(v['source'] for v in plan['visuals']):
            warnings.append(f'第 {i} 页尚未补齐证据出处。')
    if not pages:
        raise ValueError('outline needs slides with question, claim and evidence')
    return dict(pages=pages, warnings=warnings)

def bind_group_styles(deck):
    """Persist one visual identity per series within a named comparison."""
    from copy import deepcopy
    specs = [b['science'] for p in deck['slides'] for a in p.get('panes',[])
             for b in a['blocks'] if isinstance(b,dict) and 'science' in b]
    if not specs:
        return deck
    out = deepcopy(deck)
    palettes = {}
    todo = []
    for p in out['slides']:
        for pane in p.get('panes',[]):
            for block in pane['blocks']:
                if not isinstance(block,dict) or 'science' not in block:
                    continue
                s = block['science']
                palette = palettes.setdefault(s.get('family','components' if s['kind']=='stacked' else 'series'),{})
                for g in s.get('groups',[]):
                    name=g['name']
                    if 'slot' in g:
                        slot=g['slot']
                        if (name in palette and palette[name]!=slot) or (name not in palette and slot in palette.values()):
                            raise ValueError('同一 family 中的组名和色号应一一对应')
                        palette[name]=slot
                    todo.append((palette,g))
    for palette,g in todo:
        if g['name'] not in palette:
            slots = sorted(set(range(1,5))-set(palette.values()))
            if not slots:
                raise ValueError('同一组图最多四个系列，独立实验请分别设置 family')
            palette[g['name']]=slots[0]
        g['slot']=palette[g['name']]
    return out

def materialize(deck, planning):
    slides = deck['slides'][:]
    for plan in planning['pages']:
        n = plan['page']
        s = dict(slides[n-1])
        ev = s.pop('evidence')
        s['layout'] = plan['layout']
        s['auto_planned'] = slides[n-1].get('layout','auto') == 'auto'
        s.setdefault('conclusion','')
        s.setdefault('title', s['claim'])
        s.setdefault('source','　｜　'.join(dict.fromkeys(v['source'] for v in plan['visuals'] if v['source'])))
        panes = []
        for group in plan['indices']:
            blocks = []
            for pos, idx in enumerate(group):
                item = ev[idx]
                if pos:
                    blocks.append(dict(sub=item['title']))
                if item.get('blocks'):
                    for block in item['blocks']:
                        if s['layout']=='research' and not panes and isinstance(block,dict) and 'science' in block:
                            block=dict(block,science=dict(block['science'],wide=True))
                        blocks.append(block)
                elif item.get('summary'):
                    blocks.append(item['summary'])
                else:
                    raise ValueError(f'page {n}: outline only, add verified blocks or summary to {item["title"]}')
            panes.append(dict(title=ev[group[0]]['title'], blocks=blocks, spread=s.get('spread',True)))
        s['panes'] = panes
        slides[n-1] = s
    return dict(deck, slides=slides, density=deck.get('density','dense'))
