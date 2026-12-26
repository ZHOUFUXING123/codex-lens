import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import incremental

class FingerprintTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.f=self.root/'sessions/rollout-fp.jsonl'
        self.f.parent.mkdir()
        self.add("session_meta",id="a")
        self.add("turn_context",model="configured",turn_id="x")
    def add(self,event,**payload):
        with self.f.open("a") as f:
            print(json.dumps({"type":event,"timestamp":"2026-12-25T10:00:00Z","payload":payload}),file=f)
    def count(self):
        self.add("event_msg",type="token_count",info={"last_token_usage":{"total_tokens":100},"total_token_usage":{"total_tokens":100}})
    def records(self):
        return incremental.collect(self.root,self.root/'db')[0]
    def test_response_priority_and_restart(self):
        self.add("token_usage_record",response_id="a",turn_id="x",model="actual",usage={"total_tokens":90})
        self.assertEqual(self.records()[0]["model"],"actual")
        self.count()
        self.add("token_usage_record",response_id="a",turn_id="x",model="actual",usage={"total_tokens":90})
        self.count()
        self.add("token_usage_record",response_id="b",turn_id="x",model=None,usage={"total_tokens":45})
        self.assertEqual([(r["model"],r["modelSource"],r["total"]) for r in self.records()],[("actual","request",90),("configured","context",45)])
    def test_repeat_snapshot(self):
        self.count()
        self.count()
        self.assertEqual(len(self.records()),1)
        self.assertEqual(self.records()[0]["modelSource"],"context")
