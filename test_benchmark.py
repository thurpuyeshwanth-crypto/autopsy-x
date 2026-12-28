import re, unittest
from unittest.mock import patch
from benchmark import run

class BenchmarkTests(unittest.TestCase):
    def test_answers_match_cases(self):
        cases = run.load()
        self.assertEqual(set(cases), {p.name for p in (run.here/'cases').iterdir()})
        for name, (answer, files) in cases.items():
            with self.subTest(name):
                self.assertIn(answer['group'], run.GROUPS)
                re.compile(answer['accept'])
                for ref in answer['key_lines'] + answer['leaks']:
                    file, line = ref.rsplit(':', 1)
                    self.assertTrue(files[file].splitlines()[int(line)-1].strip())

    def test_rules_score(self):
        answer = dict(expected='Possible connection leak', key_lines=['checkout.log:4'], leaks=['checkout.py:6'])
        files = {p.name: p.read_text(encoding='utf8') for p in (run.here.parent/'sample').glob('checkout.*')}
        r = run.score_rules(answer, files)
        self.assertTrue(r['correct'] and r['evidence'])
        self.assertEqual((r['leaks_found'], r['leaks_missed'], r['leaks_wrong']), (1, 0, 0))
        self.assertFalse(run.score_rules(dict(answer, expected='Missing key'), files)['correct'])

    @patch('app.urllib.request.urlopen')
    def test_model_score(self, request):
        import json
        def answers(finding):
            request.return_value.__enter__.return_value.read.return_value = json.dumps(dict(response=json.dumps(dict(finding=finding, evidence=['a.log:1']))))
        case = dict(accept='leak', key_lines=['a.log:1'])
        files = {'a.log': 'ERROR pool exhausted'}
        answers('Connection leak'); self.assertTrue(run.score_model(case, files, 'mock')['correct'])
        answers('Slow network'); self.assertFalse(run.score_model(case, files, 'mock')['correct'])

    @patch('app.urllib.request.urlopen', side_effect=TimeoutError)
    def test_fallback_is_not_a_model_answer(self, request):
        r = run.score_model(dict(accept='.', key_lines=['a.log:1']), {'a.log': 'ERROR pool exhausted'}, 'mock')
        self.assertFalse(r['correct'] or r['evidence'])
