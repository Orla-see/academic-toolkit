"""Offline integration checks using only synthetic inputs."""
import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / 'tools/huawei-html-ppt'
EXAMPLE = ROOT / 'examples/ppt-mixed.json'
PY = [sys.executable, '-B', '-X', 'utf8']


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.cli = ROOT / 'skills/huawei-tech-ppt/scripts/ppt.py'

    def invoke(self, *args, error=False):
        r = subprocess.run([*PY, self.cli, *args], cwd=self.out, capture_output=True, encoding='utf8')
        self.assertEqual(r.returncode, int(error), r.stderr + r.stdout)
        return json.loads(r.stdout)

    def test_original_formats(self):
        for kind, expected in [('insight', 'insight-analysis'), ('project', 'technical-project')]:
            request = UP / 'examples' / f'{kind}-request.json'
            self.assertEqual(self.invoke('route', request)['style'], expected)
            result = self.invoke('render', request, self.out/kind)
            self.assertTrue(self.invoke('validate', result['deck'])['ok'])
            self.assertTrue(Path(result['html']).exists())

    def test_mixed_and_replay(self):
        plan = self.invoke('plan', EXAMPLE)
        self.assertTrue(plan['units'])
        self.assertEqual(plan['mixed_layouts'][0]['layout'], 'benchmark')
        result = self.invoke('render', EXAMPLE, self.out/'one')
        out = self.out/'one'
        self.assertEqual(len(list((out/'diagrams').glob('*.svg'))), 2)
        graph = ET.parse(out/'diagrams/01-1-1.drawio')
        self.assertTrue(graph.findall('.//mxCell[@vertex="1"]'))
        self.assertTrue(graph.findall('.//mxCell[@edge="1"]'))
        self.assertTrue(self.invoke('validate', result['deck'])['ok'])
        again = self.invoke('render', result['deck'], self.out/'two')
        self.assertEqual(Path(result['html']).read_bytes(), Path(again['html']).read_bytes())

    def test_image_provenance_and_repeated_topic(self):
        req = json.loads(EXAMPLE.read_text(encoding='utf8'))
        (self.out / 'figure.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        slide = dict(title='BS32 sampling', conclusion='summary', panes=[
            dict(title='A', blocks=[dict(image='figure.svg', alt='measured data')]),
            dict(title='B', blocks=['observations'])])
        req['deck'].update(slides=[slide]*4, density='dense', labels=[])
        path = self.out / 'example.json'
        path.write_text(json.dumps(req), encoding='utf8')
        warnings = self.invoke('validate', path)['warnings']
        self.assertTrue(any('BS32' in w for w in warnings))
        self.assertTrue(any('4/4' in w for w in warnings))
        self.assertTrue(any('01-1-1' in w for w in warnings))
        slide['panes'][0]['blocks'][0].update(origin='report', citation='Example, figure 2')
        path.write_text(json.dumps(req), encoding='utf8')
        result = self.invoke('render', path, self.out/'audit')
        audit = json.loads((self.out/'audit/diagram-audit.json').read_text(encoding='utf8'))
        self.assertEqual(len(audit['images']), 4)
        self.assertEqual(audit['images'][0]['citation'], 'Example, figure 2')
        self.assertIn('class="dense"', Path(result['html']).read_text(encoding='utf8'))

    def test_introductory_example_and_repeated_flow(self):
        req = json.loads(EXAMPLE.read_text(encoding='utf8'))
        svg = '<svg xmlns="http://www.w3.org/2000/svg">' + '<rect/>'*5
        (self.out/'a.svg').write_text(svg + '<line marker-end="url(#a)"/>'*3 + '</svg>')
        (self.out/'b.svg').write_text(svg + '</svg>')
        pic = dict(image='a.svg', alt='教学示例', origin='redraw', citation='Example')
        slide = dict(title='Analysis', layout='mechanism', panes=[
            dict(title='A', blocks=[pic]), dict(title='B', blocks=[dict(math='x=y')])])
        req['deck'].update(slides=[slide]*4, density='dense', labels=[])
        path = self.out/'analysis.json'
        def review():
            path.write_text(json.dumps(req), encoding='utf8')
            return self.invoke('plan', path)['editorial_review']
        result = review()
        self.assertEqual(result['opening_examples'], ['01-1-1'])
        self.assertEqual(len(result['possible_flow_figures']), 4)
        warnings = self.invoke('validate', path)['warnings']
        self.assertTrue(any('重复框图' in w for w in warnings))
        self.assertTrue(any('自动选版' in w for w in warnings))
        pic.update(image='b.svg', height=125, origin='report')
        slide.pop('layout')
        result = review()
        self.assertFalse(result['opening_examples'])
        self.assertFalse(result['possible_flow_figures'])
        self.assertFalse(result['warnings'])

    def test_story_before_layout(self):
        fixture = self.cli.parents[1]/'assets/planning-example.json'
        req = json.loads(fixture.read_text(encoding='utf8'))
        for slide in req['deck']['slides']:
            for item in slide['evidence']:
                item.pop('blocks')
        draft = self.out/'outline.json'
        draft.write_text(json.dumps(req),encoding='utf8')
        plan = self.invoke('outline',draft)
        self.assertEqual([p['layout'] for p in plan['pages']],['mechanism','pair','benchmark'])
        self.assertEqual(plan,self.invoke('plan',draft)['story'])
        self.invoke('validate',draft,error=True)
        output = self.out/'build'
        result = self.invoke('render',fixture,output)
        self.assertTrue(result['validation']['ok'])
        self.assertEqual(json.loads((output/'plan.json').read_text(encoding='utf8'))['story'],plan)
        self.assertEqual(len(list((output/'diagrams').glob('*.drawio'))),6)
        again = self.invoke('render',result['deck'],self.out/'replay')
        self.assertEqual(Path(result['html']).read_bytes(),Path(again['html']).read_bytes())
        s = req['deck']['slides'][1]
        s['evidence'] += [dict(kind='measurement',title='result'),dict(kind='risk',title='constraints')]
        draft.write_text(json.dumps(req),encoding='utf8')
        self.assertEqual(self.invoke('outline',draft)['pages'][1]['layout'],'compare')

    def test_figure_library(self):
        items = json.loads((self.cli.parents[1]/'assets/figures.json').read_text(encoding='utf8'))
        self.assertEqual(len(items),10)
        deck = dict(title='Examples',slides=[dict(title=i['name'],panes=[
            dict(title=i['question'],blocks=[dict(diagram=i['diagram'])])]) for i in items])
        request = self.out/'figures.json'
        request.write_text(json.dumps(deck),encoding='utf8')
        self.invoke('render',request,self.out/'figures')
        for suffix in ('svg','drawio'):
            paths=list((self.out/'figures/diagrams').glob('*.'+suffix))
            self.assertEqual(len(paths),len(items))
            for path in paths:
                ET.parse(path)
        for idx,key,value in [(0,'block',0),(1,'mapping',[0,0,1,2]),(2,'duration',1),
                              (3,'routes',[[1,1],[0,2]]),(4,'points',[[0,0,0],[1,2,3]]),
                              (5,'at',999)]:
            spec = items[idx]['diagram']
            orig = spec[key]
            spec[key] = value
            request.write_text(json.dumps(deck),encoding='utf8')
            self.invoke('validate',request,error=True)
            spec[key] = orig

    @unittest.skipUnless(importlib.util.find_spec('matplotlib') and importlib.util.find_spec('numpy'), 'optional statistics packages')
    def test_statistical_charts_and_sources(self):
        lib=json.loads((self.cli.parents[1]/'assets/science.json').read_text(encoding='utf8'))
        self.assertEqual(lib['style'],'科研论文风格')
        self.assertEqual(lib['palette']['主红'],'#C00000')
        self.assertEqual(len(lib['items']),18)
        keys=sum(lib['sheets'],[])
        self.assertEqual(set(keys),set(lib['items']))
        roles=['response','distribution','replicates','quantile']
        slides=[]
        for i,ks in enumerate(lib['sheets']):
            if not i:
                items=[dict(kind=role,title=k,blocks=[dict(science=lib['items'][k]['spec'])]) for role,k in zip(roles,ks)]
                slides.append(dict(question='What changes?',claim='Summary',evidence=items))
            else:
                for k in ks:
                    slides.append(dict(title=k,panes=[dict(title=k,blocks=[dict(science=lib['items'][k]['spec'])])]))
        req=dict(title='Statistical charts',slides=slides)
        file=self.out/'demo.json'
        file.write_text(json.dumps(req),encoding='utf8')
        plan=self.invoke('outline',file)
        self.assertEqual(plan['pages'][0]['layout'],'research')
        result=self.invoke('render',file,self.out/'result')
        self.assertTrue(result['validation']['ok'])
        folder=self.out/'result/diagrams'
        self.assertEqual(len(list(folder.glob('*.svg'))),18)
        response=(folder/'01-1-1.svg').read_text(encoding='utf8').lower()
        for name in ('蓝灰','主红','天蓝','青绿'):
            self.assertIn(lib['palette'][name].lower(),response)
        for svg in folder.glob('*.svg'):
            ET.parse(svg)
            self.assertIn('kind',json.loads(svg.with_suffix('.json').read_text(encoding='utf8')))

    def test_same_group_same_marker(self):
        sys.path.insert(0,str(self.cli.parent))
        try:
            from story import bind_group_styles
            groups=lambda names: dict(science=dict(kind='density',groups=[dict(name=n) for n in names]))
            deck=dict(slides=[dict(panes=[dict(blocks=[groups('AB'),groups('BA')])])])
            blocks=bind_group_styles(deck)['slides'][0]['panes'][0]['blocks']
            self.assertEqual([g['slot'] for g in blocks[1]['science']['groups']],[2,1])
            blocks[1]['science']['groups'][0]['slot']=1
            with self.assertRaises(ValueError):
                bind_group_styles(dict(slides=[dict(panes=[dict(blocks=blocks)])]))
        finally:
            sys.path.pop(0)

    def test_invalid_mixed_chart(self):
        request = json.loads(EXAMPLE.read_text(encoding='utf8'))
        request['deck']['slides'][0]['panes'][1]['blocks'][0]['data']['series'][0]['values'].pop()
        bad = self.out/'bad.json'
        bad.write_text(json.dumps(request), encoding='utf8')
        self.assertFalse(self.invoke('validate', bad, error=True)['ok'])

    def test_original_graph_on_mixed_page(self):
        request = json.loads(EXAMPLE.read_text(encoding='utf8'))
        slide = request['deck']['slides'][0]
        slide['panes'][1]['blocks'][0] = dict(type='diagram', data=dict(
            title='Example', width=200, height=100,
            elements=[dict(type='text', x=10, y=44, text='Example')]))
        path = self.out/'graph.json'
        path.write_text(json.dumps(request), encoding='utf8')
        self.invoke('render', path, self.out/'out')
        self.assertEqual(len(list((self.out/'out/diagrams').glob('*.drawio'))), 2)
        request['deck']['diagram_contract'] = 1
        path.write_text(json.dumps(request), encoding='utf8')
        self.assertFalse(self.invoke('validate', path, error=True)['ok'])

    def test_installed_core(self):
        folder = self.out/'huawei-tech-ppt'
        subprocess.run([*PY, ROOT/'tools/install_ppt.py', '--dest', folder], check=True)
        self.assertEqual(len(list(folder.rglob('SKILL.md'))), 1)
        self.cli = folder/'scripts/ppt.py'
        self.assertTrue(self.invoke('catalog')['units'])
        self.assertTrue(self.invoke('render', EXAMPLE, self.out/'out')['validation']['ok'])
        self.assertTrue((folder/'core/references/evolution.md').is_file())
