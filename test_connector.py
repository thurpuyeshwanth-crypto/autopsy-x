import http.client, importlib.util, json, threading, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

spec = importlib.util.spec_from_file_location('connector', Path(__file__).parent/'api'/'mcp.py')
connector = importlib.util.module_from_spec(spec); spec.loader.exec_module(connector)
class Quiet(connector.handler):
    def log_message(self, *a): pass

class ConnectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def send(self, message=None, method='POST', **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        body = None if message is None else message if isinstance(message, bytes) else json.dumps(dict(jsonrpc='2.0', **message))
        c.request(method, '/mcp', body, {'Content-Type': 'application/json', **{k.replace('_', '-'): v for k, v in headers.items()}})
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data) if data else None

    def investigate(self, files):
        return self.send(dict(id=1, method='tools/call', params=dict(name='investigate_failure', arguments=dict(files=files))))[1]['result']

    def test_protocol(self):
        self.assertEqual(self.send(dict(id=1, method='initialize', params=dict(protocolVersion='2025-06-18')))[1]['result']['protocolVersion'], '2025-06-18')
        self.assertEqual(self.send(dict(method='notifications/initialized')), (202, None))
        self.assertEqual(self.send(method='GET')[0], 405)
        self.assertEqual(self.send(b'not json')[1]['error']['code'], -32700)
        self.assertIn('files', self.send(dict(id=2, method='tools/list'))[1]['result']['tools'][0]['inputSchema']['properties'])

    def test_refuses_other_sites_versions_and_large_bodies(self):
        ping = dict(id=1, method='ping')
        self.assertEqual(self.send(ping, Origin='https://evil.example')[0], 403)
        self.assertEqual(self.send(ping, Origin='https://claude.ai')[0], 200)
        self.assertEqual(self.send(ping, MCP_Protocol_Version='1999-01-01')[0], 400)
        self.assertEqual(self.send(None, Content_Length='99999999')[0], 413)

    def test_pasted_error(self):
        r = self.investigate([dict(name='error.log', content='panic: runtime error: index out of range [3] with length 3\n\t/srv/app/report.go:2'),
                              dict(name='report.go', content='package report\nreturn rows[len(rows)]')])
        data = json.loads(r['content'][0]['text'])
        self.assertEqual(data['lead'], 'Index out of range')
        self.assertEqual(data['failing_code'], [{'at': 'report.go:2', 'code': 'return rows[len(rows)]'}])

    def test_cannot_read_files_on_the_server(self):
        self.assertTrue(self.investigate(['app.py'])['isError'])
        self.assertTrue(self.send(dict(id=1, method='tools/call', params=dict(name='investigate_failure', arguments=dict(paths=['app.py']))))[1]['result']['isError'])
        self.assertTrue(self.investigate([dict(name='a.log', content='x' * 500_001)])['isError'])
