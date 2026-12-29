import io, json, os, unittest, urllib.error
from unittest.mock import patch
import app, models

FILES = {'app.log': 'ERROR login failed password=hunter2xyz for ana@example.com\npanic: nil pointer\n\t/srv/main.go:2', 'main.go': 'package main\nvar a = user.Name\napiKey := "abcd-1234"'}
KEY = {'GROQ_API_KEY': 'test-key-value'}
MODEL = 'groq/openai/gpt-oss-120b'

def reply(text):
    return io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=text))])).encode())

def failure(code, headers=None):
    return urllib.error.HTTPError('https://x', code, 'no', headers or {}, io.BytesIO(b'test-key-value'))

@patch("models.time.sleep", new=lambda s: None)
class ModelTests(unittest.TestCase):
    def run_with(self, *effects, env=KEY):
        with patch.dict(os.environ, env), patch('models.urllib.request.urlopen', side_effect=effects) as call:
            return app.investigate(FILES, MODEL), call

    def test_one_request_answers_every_role(self):
        answer = {r: dict(finding=f'{r} says nil user', evidence=['main.go:2', 'invented:9']) for r in app.roles}
        answer['Recovery engineer'].update(patch='if user != nil {}', test='func TestNil() {}')
        r, call = self.run_with(reply('Sure:\n```json\n' + json.dumps(answer) + '\n```'))
        self.assertEqual(call.call_count, 1)
        self.assertEqual({a['engine'] for a in r['agents'].values()}, {MODEL})
        self.assertEqual(r['agents']['Detective']['evidence'], ['main.go:2'])
        self.assertIn('nil', r['agents']['Recovery engineer']['patch'])

    def test_suggested_code_has_no_fences(self):
        for given, wanted in [('```js\nadd()\n```', 'add()'), ('total.py\n```python\nx = 1\n\ny = 2\n```\nDone.', 'x = 1\n\ny = 2'),
                              ('```\ncut off', 'cut off'), ('```py\na\n```\ntext\n```py\nb\n```', 'a\n\nb'), ('  x = "```"\n', '  x = "```"\n')]:
            with self.subTest(given):
                self.assertEqual(app.bare_code(given), wanted)
        r, _ = self.run_with(reply(json.dumps({'Recovery engineer': dict(finding='fix', evidence=[], patch='```go\nx()\n```', test='```go\nt()\n```')})))
        a = r['agents']['Recovery engineer']
        self.assertEqual((a['patch'], a['test']), ('x()', 't()'))

    def test_secrets_are_not_sent(self):
        _, call = self.run_with(reply('{}'))
        sent = call.call_args[0][0].data.decode()
        for secret in ('hunter2xyz', 'ana@example.com', 'abcd-1234'):
            self.assertNotIn(secret, sent)
        self.assertIn('user.Name', sent)

    def test_failures_fall_back_and_hide_the_key(self):
        for effects, words in [([failure(401)], 'rejected the key'), ([failure(429)], 'free limit'), ([failure(500)], 'error 500'),
                               ([TimeoutError()], 'took too long'), ([failure(503)], 'overloaded'), ([urllib.error.URLError('offline')] * 2, 'could not be reached'), ([reply('I cannot help')], 'requested format')]:
            with self.subTest(words):
                r, _ = self.run_with(*effects)
                self.assertIn(words, r['notes'][-1])
                self.assertEqual({a['engine'] for a in r['agents'].values()}, {'Rules'})
                self.assertNotIn('test-key-value', json.dumps(r))

    def test_short_waits_are_retried(self):
        r, call = self.run_with(failure(429, {'Retry-After': '0'}), reply(json.dumps({'Detective': dict(finding='ok', evidence=[])})))
        self.assertEqual(call.call_count, 2)
        self.assertEqual(r['agents']['Detective']['engine'], MODEL)
        self.assertEqual(r['agents']['Code inspector']['engine'], 'Rules')

    def test_dropped_connection_is_retried(self):
        r, call = self.run_with(ConnectionResetError(), reply(json.dumps({'Detective': dict(finding='ok', evidence=[])})))
        self.assertEqual(call.call_count, 2)
        self.assertEqual(r['agents']['Detective']['engine'], MODEL)

    def test_missing_key_sends_nothing(self):
        with patch('models.key_for', return_value=''), patch('models.urllib.request.urlopen') as call:
            self.assertIn('needs a key', app.investigate(FILES, MODEL)['notes'][-1])
            self.assertFalse(any(m['ready'] for m in app.options()['models']))
        call.assert_not_called()

    def test_redaction_keeps_lines_and_code(self):
        code = 'token = tokens(q)\nx = {"password": "p w"}\nurl = "https://bob:pw@host/a"\nAuthorization: Bearer abcdefghijk\ndef f(key): pass'
        out = models.redact(code)
        self.assertEqual(out.count('\n'), code.count('\n'))
        self.assertIn('token = tokens(q)', out)
        self.assertIn('def f(key): pass', out)
        for secret in ('p w', 'bob:pw', 'abcdefghijk'):
            self.assertNotIn(secret, out)
