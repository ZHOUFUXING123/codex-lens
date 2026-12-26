"""Supplementary local usage. Only primary rows reach Ledger's analytics."""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import json, os, re, sqlite3, sys
from ledger import iso_dt, safe_int

FIELDS = ('input','cached','output','reasoning','total')
REVIEW = 'codex-auto-review'

def guardian(source):
    if isinstance(source,str) and source.startswith('{'):
        try:
            source=json.loads(source)
        except ValueError:
            return False
    sub=source.get('subagent') if isinstance(source,dict) else None
    return isinstance(sub,dict) and sub.get('other')=='guardian'

def partition(rows):
    main=[]
    extra={'review':[], 'duplicates':[], 'unverified':[], 'primaryCopies':0}
    responses=set()
    origins={}
    review_ids=set()
    file_copies=set()
    children=set()
    for r in sorted(rows,key=lambda item:iso_dt(item['timestamp'])):
        review=r.pop('_guardian',False) or r['model']==REVIEW
        first=r.pop('_first',False)
        child=r.pop('_child',None)
        response=r.pop('_req',None)
        signature=tuple(r[k] for k in FIELDS)
        sid=r['taskId']
        # Keep identical independent requests. Mirrored files retain sequence numbers.
        key=(r['id'],r['timestamp'],r['turnId'],signature)
        duplicate=response in responses if response else key in file_copies
        if response:
            responses.add(response)
        else:
            file_copies.add(key)
        if review:
            review_ids.add(sid)
            compact={k:r[k] for k in (*FIELDS,'date','timestamp','model','usageSource')}
            if duplicate:
                extra['duplicates'].append(dict(compact,reason='copy'))
            elif r['usageSource']=='request':
                origins[signature]=sid
                extra['review'].append(compact)
            elif first and signature in origins and origins[signature]!=sid:
                # A Guardian can inherit another thread's last_token_usage.
                extra['duplicates'].append(dict(compact,reason='inherited'))
            else:
                extra['unverified'].append(compact)
        elif not duplicate:
            if child:
                children.add(child)
                r['agent']=True
            main.append(r)
        else:
            extra['primaryCopies']+=1
    extra['childThreads']=len(children)
    extra['_known']=children | review_ids | {r['taskId'] for r in main}
    return main,extra

def parse_desktop(f,path,state,end):
    while f.tell()<end:
        line=f.readline(end-f.tell())
        if not line.endswith(b'\n'):
            f.seek(-len(line),1)
            break
        if b'[ephemeral-generation] ephemeral_generation_token_usage ' not in line:
            continue
        fields=dict(re.findall(r'([A-Za-z]+)=([A-Za-z0-9_.-]+)',line.decode(errors='ignore')))
        ts=iso_dt(line.split()[0].decode(errors='ignore'))
        if not ts or not fields.get('totalTokens','').isdigit():
            state["bad"]+=1
            continue
        vals=[safe_int(fields.get(key)) for key in
              ('inputTokens','cachedInputTokens','outputTokens','reasoningOutputTokens','totalTokens')]
        if vals[-1]<=0: continue
        state['rows'].append(dict(zip(FIELDS,vals), timestamp=ts.isoformat(), date=str(ts.astimezone().date()),
            model=fields.get('model','unknown'),feature=fields.get('feature','unknown'),status=fields.get('status','unknown')))
    return f.tell()

def desktop_usage(root,cache,scan):
    counts={'hits':0,'append':0,'full':0,'bytes':0,'bad':0,'copies':0}
    rows=[]
    seen=set()
    if root:
        roots = [root] if isinstance(root, Path) else root
        paths = {p for folder in roots if folder.is_dir() for p in folder.rglob('*.log')}
        for data in scan(paths,cache/'desktop-v3.sqlite',parse_desktop,counts):
            counts['bad']+=data['bad']
            for r in data['rows']:
                key=tuple(sorted(r.items()))
                if key in seen:
                    counts['copies']+=1
                else:
                    seen.add(key)
                    rows.append(r)
    counts['available']=sum(counts[k] for k in ('hits','append','full'))>0
    return sorted(rows,key=lambda r:r['timestamp']), counts

def index_rows(home,file,query):
    path=home/file
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=.3)) as db:
        yield from db.execute(query)

def extend(extra,home,cache,scan):
    known=extra.pop('_known')
    root=[Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'codex/logs']
    if sys.platform=='darwin':
        root += [Path.home()/'Library/Logs'/name for name in ('com.openai.codex','Codex')]
    elif sys.platform=='win32' and os.environ.get('LOCALAPPDATA'):
        local=Path(os.environ['LOCALAPPDATA'])
        root.append(local/'Codex/Logs')
        root.extend((local/'Packages').glob('OpenAI.Codex_*/LocalCache/Local/Codex/Logs'))
    extra['background'],extra['desktop']=desktop_usage(root if home==(Path.home()/'.codex').resolve() else None,cache,scan)
    extra['missing']=[]
    history=defaultdict(set)
    runtime=defaultdict(set)
    # Thread token counters and runtime context size are not deltas.
    try:
        for sid,model,source in index_rows(home,'state_5.sqlite',
                'SELECT id,model,source FROM threads WHERE tokens_used>0'):
            if sid not in known:
                history[REVIEW if guardian(source) else model or 'unknown'].add(sid)
    except sqlite3.Error:
        extra['missing'].append('state')
    try:
        for sid,ts,body in index_rows(home,'logs_2.sqlite',
            """SELECT thread_id,ts,feedback_log_body FROM logs WHERE target='codex_core::session::turn'
               AND instr(feedback_log_body,'total_usage_tokens=')>0"""):
            if not sid or sid in known: continue
            found=re.search(r'\bmodel=([a-zA-Z0-9._-]+)',body)
            dt=iso_dt(ts)
            if found and dt:
                runtime[found[1],str(dt.astimezone().date())].add(sid)
    except sqlite3.Error:
        extra['missing'].append('runtime')
    extra['history']=[dict(model=m,count=len(ids)) for m,ids in sorted(history.items())]
    extra['runtime']=[dict(model=m,date=d) for m,d in sorted(runtime)]
    dates=[r['date'] for k in ('review','duplicates','unverified','runtime','background') for r in extra[k]]
    extra['earliest']=min(dates,default=None)
