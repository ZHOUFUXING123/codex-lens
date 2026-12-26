from pathlib import Path
import sys,json,unittest,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import ledger,incremental
class TestLedger(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)
            cache=home/"cache"
            f=home/"sessions/rollout-test.jsonl"
            f.parent.mkdir()
            def event(t,**kw):
                return (json.dumps(dict(timestamp="2026-12-19T23:00:00Z", type=t,payload=kw))+"\n").encode()
            def scan(mode):
                r,q,s=incremental.collect(home,cache)
                self.assertEqual(s.cache[mode],1)
                a,b,_=ledger.collect(home,None)
                self.assertEqual(a,[{k:v for k,v in rec.items() if k not in ("modelSource","usageSource")} for rec in r])
                self.assertEqual(b,q)
                return r
            a=event("session_meta",id="session",cwd="/demo/private/project")+event("turn_context",turn_id="turn1",model="M")
            t=event("event_msg",type="token_count",info={"last_token_usage":{"input_tokens":10,"output_tokens":20,"total_tokens":30}})
            e=event("event_msg",type="task_complete",turn_id="turn1",duration_ms=1230)
            f.write_bytes(a+t)
            scan("full")
            (home/"session_index.jsonl").write_text('{"id":"session","thread_name":"renamed"}\n')
            self.assertEqual(scan("hits")[0]["task"],"renamed")
            with f.open("ab") as out: out.write(t+e)
            self.assertEqual(scan("append")[-1]["speedOutput"],40)
            with f.open("ab") as out:out.write(t[:37])
            self.assertEqual(len(scan("append")),2)
            with f.open("ab") as out:out.write(t[37:])
            self.assertEqual(len(scan("append")),3)
            f.write_bytes(a+t)
            scan("full")
            f.write_bytes(a.replace(b'project',b'changed')+t)
            self.assertEqual(scan("full")[0]["project"],'changed')
            f.unlink()
            self.assertFalse(incremental.collect(home,cache)[0])
