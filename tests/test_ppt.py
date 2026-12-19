"""Offline integration checks using only synthetic inputs."""
import json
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
