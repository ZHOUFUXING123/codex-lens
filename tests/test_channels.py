import sys, tempfile, unittest, json, subprocess, shutil, threading
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import incremental as I, channels,probe

def line(event,second=0,**payload):
    return (json.dumps(dict(type=event,timestamp=f'2026-12-25T10:00:{second:02d}Z',payload=payload))+'\n').encode()
def head(s,model='real',guardian=False,cwd='/a/test'):
    return line('session_meta',id=s,cwd=cwd,source={'subagent':{'other':'guardian'}} if guardian else 'user')+line('turn_context',turn_id='t',model=model,effort='high')
def usage(resp,model='real',second=1,**kw):
    return line('token_usage_record',second,model=model,response_id=resp,usage=U,**kw)
U=dict(input_tokens=93,cached_input_tokens=60,output_tokens=7,reasoning_output_tokens=2,total_tokens=100)
def snap(n=2,**changes):
    return line('event_msg',n,type='token_count',info={'last_token_usage':dict(U,**changes)})

class TestChannels(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.cache=self.home/'db'
        self.a=self.home/'sessions/rollout-a.jsonl'
        self.b=self.home/'archived_sessions/rollout-b.jsonl'
        self.a.parent.mkdir()
        self.b.parent.mkdir()
    def scan(self):
        return I.collect(self.home,self.cache)
    def test_guardian_ownership(self):
        self.a.write_bytes(head('a',guardian=True)+usage('x')+snap()+usage('y',second=4))
        self.b.write_bytes(head('b',channels.REVIEW)+snap()+usage('z',channels.REVIEW,3))
        for _ in range(2):
            r,_,s=self.scan()
            self.assertEqual(r,[])
            self.assertEqual([len(s.extra[k]) for k in ('review','duplicates','unverified')],[3,1,0])
            self.assertEqual(s.extra['duplicates'][0]['total'],100)
        self.b.write_bytes(head('b',channels.REVIEW)+snap(cached_input_tokens=61))
        self.assertEqual(len(self.scan()[2].extra['unverified']),1)
        self.b.write_bytes(head('b',channels.REVIEW)+snap(0))
        self.assertEqual(len(self.scan()[2].extra['duplicates']),0)
    def test_agent_and_folder(self):
        self.a.write_bytes(head('a')+usage('x',thread_id='agent',root_turn_id='t',turn_id='sub')+usage('y'))
        self.b.write_bytes(head('b',cwd='/b/test')+usage('x')+usage('z'))
        # Preserve every unique request and avoid relying on which copy is read first.
        r,q,s=self.scan()
        self.assertEqual((len(r),len({v['project'] for v in r})),(3,2))
        self.assertNotIn('/a/',json.dumps(r))
        self.b.unlink()
        r,q,s=self.scan()
        self.assertEqual([(v['turnId'],v.get('agent')) for v in r],[('t',True),('t',None)])
        self.assertEqual(len(s.extra['_known']),2)
    def test_archive(self):
        raw=head('a')+usage('abc')
        self.a.write_bytes(raw)
        z=self.b.with_suffix('.jsonl.zst')
        if sys.platform.startswith('linux'):
            z.write_bytes(subprocess.check_output(['zstd','-qc'],input=raw))
        else:
            from backports import zstd
            z.write_bytes(zstd.compress(raw))
        self.assertEqual(len(self.scan()[0]),1)
        self.a.unlink()
        r,q,s=self.scan()
        self.assertEqual((len(r),s.cache['hits']),(1,1))
        z.write_bytes(z.read_bytes()[:-4])
        r,q,s=self.scan()
        self.assertEqual((len(r),s.cache['failedArchives']),(0,1))
    def test_setting(self):
        self.a.write_bytes(head('a','target')+usage('x'))
        r=self.scan()[0][0]
        self.assertEqual((r['expected'],r['model'],r['effort']),('target','real','high'))
        with self.a.open('ab') as f:f.write(line('event_msg',type='model_reroute')+usage('y'))
        self.assertTrue(self.scan()[0][-1]['rerouted'])
    def test_desktop(self):
        self.cache.mkdir()
        a=self.home/'a.log'
        b=self.home/'b.log'
        e=b'2026-12-25T05:35:30.207Z info [ephemeral-generation] ephemeral_generation_token_usage feature=thread_title inputTokens=11 model=gpt-6-luna outputTokens=2 status=success totalTokens=13 private=ignored\n'
        a.write_bytes(e)
        b.write_bytes(e+e.replace(b'207Z',b'208Z').replace(b'success',b'empty')+e[:10])
        def read():return channels.desktop_usage(self.home,self.cache,I.scan)
        r,c=read()
        self.assertEqual((len(r),c['copies'],r[0]['total'],r[1]['status']),(2,1,13,'empty'))
        self.assertNotIn('ignored',json.dumps(r))
        with b.open('ab') as f:f.write(e[10:].replace(b'207Z',b'209Z'))
        r,c=read()
        self.assertEqual((len(r),c['append'],c['hits']),(3,1,1))
        self.assertEqual(read()[0],r)
    def test_probe_fails_closed(self):
        with patch.object(probe,'sample') as call:
            self.assertEqual(probe.run('other','high',threading.Event(),lambda n:None),{'error':'model'})
            call.assert_not_called()
        self.assertEqual(probe.score(['x']*3),{'error':'samples'})
    @unittest.skipUnless(probe.SUPPORTED and probe.NODE, 'optional lmfpd and Node.js required')
    def test_local_fingerprint(self):
        samples=['1 203 7 '+str(n)+' '+'4 300 5 201 '*80 for n in (6,7,8)]
        self.assertEqual(probe.score(samples)['valid'],3)
        def fake(model,effort,i,cancel):return samples[i],123
        progress=[]
        with patch.object(probe,'sample',side_effect=fake) as call,patch.object(probe,'CLI',Path(__file__)):
            result=probe.run('gpt-6.3-astra','high',threading.Event(),progress.append)
            self.assertEqual((len(result['top']),call.call_count,result['tokens'],progress),(3,3,369,[1,2,3]))
            self.assertNotIn(samples[0],json.dumps(result))
    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux fake CLI executable')
    def test_cli_protocol(self):
        cli=self.home/'fake-codex'
        cli.write_text("""#!/usr/bin/python3
import sys, json, os
assert '--ignore-user-config' in sys.argv and '--ephemeral' in sys.argv
assert 'features.shell_tool=false' in sys.argv and 'read-only' in sys.argv
assert 'OPENAI_API_KEY' not in os.environ
assert '301' in sys.stdin.read()
print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text='11 42'))))
print(json.dumps(dict(type='turn.completed',usage=dict(input_tokens=20,cached_input_tokens=10,output_tokens=4))))
""")
        cli.chmod(0o700)
        with patch.object(probe,'CLI',cli):
            self.assertEqual(probe.sample('gpt-6.3-astra','high',0,threading.Event()),('11 42',24))
        stop=threading.Event()
        stop.set()
        self.assertEqual(probe.sample('gpt-6.3-astra','high',0,stop),('',0))
