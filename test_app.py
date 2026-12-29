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
