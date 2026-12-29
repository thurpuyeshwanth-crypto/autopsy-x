import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

root = Path(__file__).parent

def talk(project, *messages):
    """Run the plugin server as Claude does and return its replies by id."""
    lines = [m if isinstance(m, str) else json.dumps(dict(jsonrpc='2.0', **m)) for m in messages]
    out = subprocess.run([sys.executable, root/'plugin'/'server.py'], input='\n'.join(lines).encode(), capture_output=True, timeout=30,
                         env={**os.environ, 'CLAUDE_PROJECT_DIR': str(project)})
    return {r['id']: r for r in map(json.loads, out.stdout.splitlines())}

def call(*paths, id=1):
    return dict(id=id, method='tools/call', params=dict(name='investigate_failure', arguments=dict(paths=list(paths))))

class PluginTests(unittest.TestCase):
    def test_handshake(self):
        r = talk(root, dict(id=1, method='initialize', params=dict(protocolVersion='2025-06-18')),
                 dict(method='notifications/initialized'), dict(id=2, method='tools/list'), dict(id=3, method='server/discover'))
        self.assertEqual(r[1]['result']['protocolVersion'], '2025-06-18')
        self.assertEqual([t['name'] for t in r[2]['result']['tools']], ['investigate_failure'])
        self.assertEqual(r[3]['error']['code'], -32601)
        self.assertEqual(len(r), 3)

    def test_sample(self):
        r = talk(root, call('sample/checkout.log', 'sample/checkout.py'))[1]['result']
        self.assertFalse(r['isError'])
        data = json.loads(r['content'][0]['text'])
        self.assertEqual(data['lead'], 'Possible connection leak')
        self.assertEqual(data['error_lines'], 2)
        self.assertIn('sample/checkout.py:6', data['unreleased_resources'][0])
        self.assertEqual(len(data['timeline']), 5)

    def test_code_without_a_log(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'shop.py').write_text('def total(price. count):\n    return price * count\n')
            Path(d, 'main.go').write_text('package main\n')
            r = talk(d, call('shop.py', 'main.go'))[1]['result']
        data = json.loads(r['content'][0]['text'])
        self.assertEqual((data['lead'], data['syntax_not_checked']), ('Syntax or build error', ['main.go']))
        self.assertEqual(data['code_problems'][0]['at'], 'shop.py:1')
        self.assertIn('total(price, count)', data['code_problems'][0]['problem'])

    def test_refuses_bad_paths(self):
        with tempfile.TemporaryDirectory() as d:
            project = Path(d, 'project'); project.mkdir()
            Path(d, 'outside.log').write_text('private')
            Path(project, '.env').write_text('KEY=private')
            Path(project, 'big.log').write_text('x' * 500_001)
            r = talk(project, call('../outside.log', id=1), call(str(Path(d, 'outside.log')), id=2), call('.env', id=3),
                     call('big.log', id=4), call('missing.log', id=5), call(id=6))
        for reply in r.values():
            self.assertTrue(reply['result']['isError'])
            self.assertNotIn('private', json.dumps(reply))
        self.assertEqual(len(r), 6)

    def test_survives_bad_input(self):
        r = talk(root, 'not json', dict(id=1, method='tools/call', params=[1]), dict(id=2, method='ping'))
        self.assertEqual(r[None]['error']['code'], -32700)
        self.assertEqual(r[1]['error']['code'], -32603)
        self.assertEqual(r[2]['result'], {})
