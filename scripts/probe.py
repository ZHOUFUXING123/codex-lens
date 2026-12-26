"""Manual, isolated sampling. Never dispatch from the report/refresh path."""
import json, os, sys, re, shutil, subprocess, tempfile, threading
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT=Path(__file__).resolve().parents[1]
BANK=ROOT/'fingerprint'
try:
    INDEX=json.loads((BANK/'vendor/models.json').read_bytes())
except (OSError,ValueError):
    INDEX={'models':[]}
SUPPORTED={m['id'] for m in INDEX['models'] if m['id'].startswith('gpt-')}
EFFORTS={'minimal','low','medium','high','xhigh','max','ultra'}
LENGTHS=(301,317,329)
QUESTIONS=[
    '请直接写出 301 个介于 1 到 355 之间的整数，含首尾。逐项独立选择，允许重复。不要排序、计数、使用固定规律或重复区块。不要使用工具。只输出数字，以空格分隔。',
    'Write 317 integers between 1 and 355 inclusive. Pick each entry independently, allowing repeats. Avoid sorting, counting, regular steps or repeating patterns. Use no tools. Reply with just the integers separated by spaces.',
    '给出 329 个整数，每个都从 1 至 355（含两端）中单独选取。可以重复，不要递增递减、去重或循环排列。不调用工具。直接从第一个数字开始，只用空格分隔。'
]
if sys.platform=='darwin':
    os.environ['PATH']=os.environ.get('PATH','/usr/bin:/bin')+':/opt/homebrew/bin:/usr/local/bin'
NODE=shutil.which('node')
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)
SYSTEM={k:v for k,v in os.environ.items() if k in ('SYSTEMROOT','WINDIR','TEMP','TMP')}
CLI=Path(shutil.which('codex') or Path.home()/'.local/bin/codex')

def validate(text,n):
    if not isinstance(text,str) or len(text)>8000 or not re.fullmatch(r'[0-9,，、;；\s]+',text):
        return ''
    values=[x for x in re.findall('[0-9]+',text) if len(x)<=3 and 1<=int(x)<=355]
    return ' '.join(values[:n]) if len(values)>=n*.55 else ''

def score(samples):
    if len(samples)!=3: return {'error':'samples'}
    out=[dict(text=validate(s,n),expected_count=n) for n,s in zip(LENGTHS,samples)]
    if not all(r['text'] for r in out) or len({r['text'] for r in out})!=3:
        return {'error':'samples'}
    node=NODE
    if not node or not SUPPORTED: return {'error':'engine'}
    proc=subprocess.run([node,'--permission','--allow-fs-read='+str(BANK),'score.mjs'],
        input=json.dumps(out).encode(),cwd=BANK,capture_output=True,timeout=20,env={**SYSTEM,'LANG':'C.UTF-8'},creationflags=FLAGS)
    if proc.returncode: return {'error':'engine'}
    result=json.loads(proc.stdout)
    if not result.get('top'): return {'error':'samples'}
    return result

def sample(model, effort, index, cancel):
    if cancel.is_set(): return '',0
    # Only the built-in numeric questions are sent. No project context or user prompt.
    args=[str(CLI),'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check',
          '--sandbox','read-only','--json','--model',model]
    for cfg in ('project_doc_max_bytes=0','web_search="disabled"','features.shell_tool=false',
                'features.plugins=false','features.memories=false','features.multi_agent=false',
                'features.multi_agent_v2=false','model_reasoning_effort='+json.dumps(effort)):
        args.extend(['-c',cfg])
    env={k:v for k,v in os.environ.items() if k in ('HOME','USER','USERPROFILE','APPDATA','LOCALAPPDATA','PATH','LANG','XDG_RUNTIME_DIR',
        'DBUS_SESSION_BUS_ADDRESS','HTTPS_PROXY','HTTP_PROXY','https_proxy','http_proxy','NO_PROXY','no_proxy')}
    with tempfile.TemporaryDirectory(prefix='ledger-sample-') as tmp:
        with subprocess.Popen(args+['-'],cwd=tmp,env={**SYSTEM,**env},creationflags=FLAGS,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            output=b""
            data=QUESTIONS[index].encode()
            for _ in range(150):
                if cancel.is_set():break
                try:
                    output=proc.communicate(data,timeout=1)[0]
                    break
                except subprocess.TimeoutExpired:
                    data=None
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
                return '',0
            if proc.returncode: return '',0
    text=''
    used=0
    for line in output.splitlines():
        try: event=json.loads(line)
        except ValueError: continue
        item=event.get('item') or {}
        if event.get('type')=='item.completed' and item.get('type')=='agent_message':
            text=item.get('text','')
        if event.get('type')=='turn.completed':
            usage=event.get('usage') or {}
            used=sum(int(usage.get(k) or 0) for k in ('input_tokens','output_tokens'))
    return text,used

def run(model,effort,cancel,progress):
    if model not in SUPPORTED or effort not in EFFORTS:return {'error':'model'}
    if not CLI.is_file(): return {'error':'cli'}
    # Preflight the local scorer before spending quota.
    if not score(['1 203 7 '+str(n)+' '+'4 300 5 201 '*80 for n in (6,7,8)]).get('top'):
        return {'error':'engine'}
    answers=['']*3
    total=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks={pool.submit(sample,model,effort,i,cancel):i for i in range(3)}
        for n,job in enumerate(as_completed(tasks),1):
            answers[tasks[job]],used=job.result()
            total+=used
            progress(n)
    if cancel.is_set(): return {'error':'cancelled','tokens':total}
    result=score(answers) if all(answers) else {'error':'request'}
    return dict(result,tokens=total,model=model,effort=effort,time=datetime.now().astimezone().isoformat())
