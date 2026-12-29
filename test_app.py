import unittest
from unittest.mock import patch
import app

class Tests(unittest.TestCase):
    def test_replay(self):
        result=app.verify()
        self.assertEqual(result['Before']['orders'].count('timeout'),2)
        self.assertEqual(result['After'],dict(orders=['saved']*4,busy=0,after_exception=0))

    def test_diagnosis(self):
        r=app.investigate(app.sample())
        self.assertEqual(r['cause'],'Possible connection leak')
        self.assertEqual(r['errors'],2)
        self.assertIn('pool.release',r['diff'])

    def test_upload(self):
        r=app.investigate({'x.log':'2026-01-01T01:01:00 KeyError: item\n2026-01-01T01:00:00 INFO started','x.py':'def broken('})
        self.assertEqual(r['cause'],'Missing key')
        self.assertTrue(r['notes'])
        self.assertIn('started',r['events'][0][-1])
        self.assertFalse(r['diff'])

    def test_dot_typed_for_a_comma(self):
        code,log = app.sample()['checkout.py'],app.sample()['checkout.log']
        def problems(name,text): return app.analyse({name:text})['problems']
        for old,new,line in [('def checkout(pool, order)','def checkout(pool. order)',1),('def save_order(pool, order)','def save_order(pool.order)',5),
                             ('return save_order(pool, order)','return save_order(pool. order)',2),('return save_order(pool, order)','return save_order(pool.order)',2)]:
            with self.subTest(new):
                r = app.investigate({'checkout.py':code.replace(old,new)})
                self.assertEqual([p[0] for p in r['problems']],[f'checkout.py:{line}'])
                self.assertIn('comma',r['agents']['Detective']['finding'])
                self.assertNotEqual(r['cause'],'Insufficient evidence')
                both = app.investigate({'checkout.py':code.replace(old,new),'checkout.log':log})
                self.assertEqual(both['problems'],r['problems'])
                self.assertIn(f'checkout.py:{line}',both['agents']['Recovery engineer']['finding'])
        self.assertIn('Try: def checkout(pool, order):',problems('a.py','def checkout(pool. order):\n    pass')[0][2])
        for name,text,lines in [('a.py','import os. sys',[1]),('a.py','x = [1. 2. 3]\r\ndef f(a. b):\r\n    pass',[1,2]),('a.py','print("a". "b")',[1]),
                                ('a.js','// add\nfunction add(a. b) {}',[2]),('a.js','function add(a.b) {}',[1]),('a.ts','add("x, y",\n  1. 2)',[2]),
                                ('A.java','int add(int a. int b) {}',[1]),('a.json','{\n "a": 1.\n "b": 2}',[2])]:
            with self.subTest(text): self.assertEqual([p[0] for p in problems(name,text)],[f'{name}:{n}' for n in lines])

    def test_correct_code_has_no_problems(self):
        for name,text in [('checkout.py',app.sample()['checkout.py']),('a.py','\ufeffx = 1.5\nself. x = 2'),('a.py','def f(a, b=1, *, c=2): pass\nf(1)\nf(*x)\nf(**x)\nf(a=1)'),
                          ('a.py','def f(a): pass\ndef g(f): f()'),('a.py','@wrap\ndef f(a): pass\nf()'),('a.py','class A:\n    def f(self, a): pass\nA().f()'),
                          ('a.js','add(a.b, ...c, 1.5) // see a. b (c. d)\nadd("x. y", `p. q`)\nfunction f(a = b.c, ...d) {}'),('a.json','{"a": 1}\n{"a": 2}'),
                          ('a.json','{\n// note\n"a": 1}'),('a.jsx','root.render(<p>Saved. Try again</p>)\nrows.map(x => <li>Done. Next</li>)'),('a.json','ERROR not json'),('a.json','')]:
            with self.subTest(text): self.assertEqual(app.analyse({name:text})['problems'],[])

    def test_suggested_lines(self):
        for text,wanted in [('def f(a. b):\n    pass',['def f(a, b):']),('class A:\n    def f(self. b):\n        pass',['    def f(self, b):']),
                            ('def f(a, b): pass\nb = 1\nf(x.b)',['f(x, b)']),('def f(a, b): pass\nf(x.b)',[]),('def save(a, b): pass\nclass A:\n    def go(self):\n        save(self.order)',[]),('def f(a, b): pass\nf(x)',[]),('x = [1. 2. 3]',['x = [1, 2, 3]'])]:
            with self.subTest(text):
                a = app.analyse({'a.py':text})
                self.assertEqual([f[1] for f in a['fixes']],wanted)
                self.assertEqual(a['cleared'],['a.py'] if wanted else [])
        self.assertEqual(app.analyse({'a.py':'login(password="hunter22". b)'},app.models.redact)['fixes'],[])

    def test_confidence(self):
        def causes(files): return [(c['name'],c['level']) for c in app.analyse(files)['causes']]
        self.assertEqual(causes(app.sample()),[('Possible connection leak','Medium'),('Slow work or a small pool','Weak')])
        self.assertEqual(causes({'a.log':'File "a.py", line 1\nKeyError: 1\nTimeoutError: x','a.py':'d[1]'}),[('Missing key','Strong'),('Timeout','Weak')])
        later = 'Timeout'+'Error: x\nTraceback\n  File "a.py", line 1, in f\nKeyError: 1'
        self.assertEqual(causes({'a.log':later,'a.py':'d[1]'}),[('Timeout','Medium'),('Missing key','Weak')])
        self.assertEqual(causes({'a.log':'KeyError: 1'}),[('Missing key','Medium')])
        self.assertEqual(causes({'a.py':'def f(a. b): pass'}),[('Syntax or build error','Strong')])
        self.assertEqual(causes({'a.py':'g(a. b)'}),[('Likely coding mistake','Weak')])
        self.assertEqual(causes({'a.log':'INFO fine'}),[])

    def test_logs_without_dates_or_line_numbers(self):
        for error,code,cause,at in [
            ("ValueError: invalid order\n10:00:03 ERROR TimeoutError: connection pool exhausted",'def save(pool, o):\n    c = pool.acquire()\n    r = c.write(o)\n    pool.release(c)\n    return r','Possible connection leak','a.py:2'),
            ('ZeroDivisionError: division by zero','def average(total, count):\n    return total / count','Zero denominator','a.py:2'),
            ("FileNotFoundError: No such file or directory: 'settings.json'",'x = open("other.txt")\nwith open("settings.json") as f: pass','Missing file','a.py:2'),
            ("ValueError: invalid literal for int() with base 10: 'unknown'",'def parse(text):\n    return int(text)','Invalid data','a.py:2'),
            ('IndexError: list index out of range','def first(items: list[int]):\n    return items[0]','Index out of range','a.py:2'),
            ("KeyError: 'sku'",'a = d["name"]\nb = d["sku"]','Missing key','a.py:2')]:
            with self.subTest(error):
                r = app.investigate({'a.log':'10:00:01 INFO start\n10:00:02 ERROR '+error,'a.py':code})
                self.assertEqual((r['cause'],r['events'][1][1]),(cause,'10:00:02'))
                self.assertEqual([l[0] for l in r['likely']] or [r['suspects'][0].split(' · ')[0]],[at])
                self.assertIn('Medium',[c['level'] for c in r['causes']])
                self.assertTrue(r['suspects'] or 'only one line' in r['causes'][0]['why'])
                self.assertNotIn('no times',r['agents']['Timeline investigator']['finding'])
        self.assertEqual(app.analyse({'a.log':'ZeroDivisionError','a.py':'a/b\n'*4})['likely'],[])  # four candidates would be a guess

    def test_release_that_an_error_skips(self):
        def risky(body): return len(app.analyse({'x.py':'def f(pool):\n'+'\n'.join('    '+l for l in body.split(';'))})['risky'])
        self.assertEqual(risky('c = pool.acquire();c.write(1);pool.release(c)'),1)
        for body in ('c = pool.acquire();try:;    c.write(1);finally:;    pool.release(c)','c = pool.acquire();pool.release(c)','with pool.acquire() as c: c.write(1)',
                     'c = pool.acquire();try:;    c.write(1);    pool.release(c);except Exception:;    pool.release(c)'):
            with self.subTest(body): self.assertEqual(risky(body),0)

    def test_simple_words(self):
        import autopsy_core
        self.assertEqual(set(app.plain),set(autopsy_core.guides)|{'Possible connection leak','Slow work or a small pool','Likely coding mistake','Insufficient evidence'})
        for files in (app.sample(),{'a.log':''},{'a.py':'def f(a. b): pass'},{'a.log':'KeyError: 1'},{'a.log':'ERROR odd'}):
            words = app.investigate(files)['plain']
            self.assertEqual(set(words),set(app.roles))
            self.assertTrue(all(words.values()))
        with patch('app.models.ask',return_value={}) as ask:
            app.investigate(app.sample(),'groq/m',True); self.assertIn('new to programming',ask.call_args[0][1])
            app.investigate(app.sample(),'groq/m'); self.assertNotIn('new to programming',ask.call_args[0][1])

    def test_says_what_was_not_checked(self):
        r = app.investigate({'a.js':'let x = 1','b.py':'x = 1'})
        self.assertEqual(r['unchecked'],['a.js'])
        self.assertIn('not checked for a.js',r['agents']['Code inspector']['finding'])

    @patch('app.online_agents',return_value={})
    def test_removed_secrets_do_not_look_like_mistakes(self,ask):
        r = app.investigate({'a.py':'y = W@x.T\n'},'groq/some-model')
        self.assertEqual(r['problems'],[])
        r = app.investigate({'a.py':'login(password="hunter22". b)\n'},'groq/some-model')
        self.assertEqual(len(r['problems']),1)
        self.assertNotIn('hunter22',str(ask.call_args)+str(r))
        r = app.investigate({'a.py':'login('+'1, '*90+'password="hunter22". b)\n'},'groq/some-model')  # past the shown part of the line
        self.assertEqual(len(r['problems']),1)
        self.assertNotIn('hunter22',str(ask.call_args)+str(r))

    def test_leaks(self):
        def flagged(body):
            return len(app.analyse({'x.py':'async def f(self, pool, lock, log):\n'+'\n'.join('    '+l for l in body.split(';'))})['suspects'])
        for body in ('with pool.acquire() as c: pass','async with pool.acquire() as c: pass','c = pool.acquire();c.close()',
                     'c = await pool.acquire();await pool.release(c)','c = pool.getconn();pool.putconn(conn=c)','lock.acquire();lock.release()',
                     'self.c = pool.acquire();pool.release(self.c)'):
            with self.subTest(body): self.assertEqual(flagged(body),0)
        for body in ('c = pool.acquire();log.close()','c = await pool.acquire()','a = pool.acquire();b = pool.acquire();pool.release(a)'):
            with self.subTest(body): self.assertEqual(flagged(body),1)

    def test_signatures(self):
        def cause(*lines): return app.analyse({'x.log':'\n'.join(lines)})['cause']
        self.assertEqual(cause('ERROR Payment declined at the gateway'),'Insufficient evidence')
        self.assertEqual(cause("TypeError: Cannot read properties of undefined (reading 'name')"),'Null value')
        self.assertEqual(cause("ERROR KeyError: 'region'",*["ERROR TypeError: bad operand"]*12),'Missing key')

    @patch('app.models.key_for',return_value='a-key')
    @patch('app.urllib.request.urlopen')
    def test_website_never_uses_models(self,request,key):
        from types import SimpleNamespace
        web=SimpleNamespace(headers={'content-type':'application/json'})
        with patch.dict('os.environ',VERCEL='1'):
            self.assertEqual((app.options()['models'],app.options()['online']),([],True))
            for model in ('groq/openai/gpt-oss-120b','mistral'):
                r=app.run(dict(files=app.sample(),model=model),web)
                self.assertEqual({a['engine'] for a in r['agents'].values()},{'Rules'})
        request.assert_not_called()
        self.assertFalse(app.options()['online'])

    @patch('app.time.sleep')
    @patch('app.models.key_for',return_value='a-key')
    @patch('app.models.ask',return_value={'Detective':{'finding':'found it','evidence':[]}})
    def test_website_ai_needs_the_code(self,ask,key,sleep):
        from types import SimpleNamespace
        web,model=SimpleNamespace(headers={'content-type':'application/json'}),'groq/openai/gpt-oss-120b'
        go=lambda **k: app.run(dict(dict(files=app.sample(),model=model),**k),web)['agents']['Detective']['engine']
        with patch.dict('os.environ',VERCEL='1',AUTOPSY_ACCESS_CODE='short'):
            self.assertEqual((app.options()['models'],go(code='short')),([],'Rules'))
        with patch.dict('os.environ',VERCEL='1',AUTOPSY_ACCESS_CODE='a-long-enough-code'):
            self.assertNotIn('a-long-enough-code',str(app.options()))
            for wrong in ({},{'code':''},{'code':'a-long-enough-cod'},{'code':None},{'code':['x']}):
                with self.assertRaises(app.HTTPException): go(**wrong)
            ask.assert_not_called()
            self.assertEqual(go(code='a-long-enough-code'),model)
            for other in ('mistral','groq/some/costly-model'):
                self.assertEqual(go(model=other,code='a-long-enough-code'),'Rules')
        self.assertEqual(ask.call_count,1)

    def test_empty(self):
        self.assertEqual(app.investigate({'a.log':''})['cause'],'Insufficient evidence')

    @patch('app.urllib.request.urlopen')
    def test_model(self,request):
        request.return_value.__enter__.return_value.read.return_value=app.json.dumps(dict(response=app.json.dumps(dict(finding='check',evidence=['missing','checkout.log:1']))))
        r=app.investigate(app.sample(),'mock')
        self.assertEqual(request.call_count,5)
        self.assertEqual(r['agents']['Detective']['evidence'],['checkout.log:1'])

    @patch('app.urllib.request.urlopen',side_effect=TimeoutError)
    def test_fallback(self,request):
        self.assertTrue(app.investigate(app.sample(),'mock')['notes'])
