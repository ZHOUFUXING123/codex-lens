"""Local Ledger v0.2.1 adapter. Incremental cursor and compressed per-file rows.
The event loop is derived from ledger.parse_session (MIT, see LICENSE).
"""
import channels, subprocess, itertools
import hashlib, sqlite3, zlib, json, time, os, sys
from contextlib import closing
from pathlib import Path
from ledger import (ParseStats, QuotaObservation, project_name, iso_dt, safe_int,
                    extract_usage, load_thread_names, iter_session_files,
                    short_session_name, quota_payload, payload_for)

def parse_tail(handle, path, state, end):
    session_id, session_cwd, current_turn_id, session_model, current_model = state.get(
        "cursor", ["", None, "", "unknown", "unknown"])
    directory=state.get("directory","")
    records = state["rows"]
    pending=state.get("pending",False)
    last_total=state.get("lastTotal")
    ids=set(state.get("requests",[]))
    records_by_turn = {}
    for i, record in enumerate(records):
        records_by_turn.setdefault(record["turnId"], []).append(i)
    while end is None or handle.tell() < end:
        raw = handle.readline() if end is None else handle.readline(end - handle.tell())
        if not raw: break
        if end is not None and not raw.endswith(b"\n"):
            handle.seek(-len(raw), 1)
            break
        # Codex emits compact JSON. Skip large tool and message bodies.
        if b'"type":"response_item","payload":' in raw[:100]:
            continue
        if b'"type":"event_msg","payload":{"type":"' in raw[:110] and not any(
                key in raw[:160] for key in (b'"token_count"', b'"task_started"', b'"task_complete"', b'"model_reroute"')):
            continue
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            state["bad"] += 1
            continue
        timestamp = iso_dt(row.get("timestamp"))
        event_type = row.get("type")
        payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}

        if event_type == "session_meta":
            session_id = str(payload.get("id") or payload.get("session_id") or session_id)
            if payload.get("cwd"): directory=dirkey(payload["cwd"])
            state["guardian"]=channels.guardian(payload.get("source"))
            session_cwd = str(payload.get("cwd") or session_cwd or "") or None
            provider = payload.get("model") or payload.get("model_name")
            if isinstance(provider, str) and provider:
                session_model = provider
                current_model = provider
            continue

        if event_type == "turn_context":
            current_turn_id = str(payload.get("turn_id") or current_turn_id)
            if payload.get("cwd"):
                session_cwd = str(payload.get("cwd"))
                directory=dirkey(payload["cwd"])
            state["setting"]=payload.get("model") or ""
            state["effort"]=payload.get("effort") or payload.get("reasoning_effort") or ""
            state["reroute"]=False
            model = payload.get("model")
            if isinstance(model, str) and model:
                current_model = model
            continue

        direct = event_type == "token_usage_record"
        if event_type != "event_msg" and not direct:
            continue

        ptype = payload.get("type")
        if ptype == "model_reroute":
            state["reroute"]=True
            continue
        if ptype == "task_started":
            if payload.get("turn_id")!=current_turn_id:
                state.update(setting="",effort="",reroute=False)
            current_turn_id = str(payload.get("turn_id") or current_turn_id)
            continue

        if direct or ptype == "token_count":
            digest = tagged = None
            if direct:
                usage = extract_usage({"last_token_usage":payload.get("usage")})
                if not usage or not timestamp: continue
                pending=True
                response=payload.get("response_id")
                if response:
                    digest=hashlib.sha256(str(response).encode()).hexdigest()
                    if digest in ids: continue
                    ids.add(digest)
                tagged=payload.get("model")
                turn_id=payload.get("turn_id") or current_turn_id
                child=payload.get("thread_id")
                if child and session_id and child!=session_id:
                    turn_id=payload.get("root_turn_id") or turn_id
                else:
                    child=None
                if not isinstance(tagged,str) or not tagged.strip():tagged=None
            else:
                if isinstance(payload.get("rate_limits"), dict) and timestamp:
                    state["quota"] = [timestamp.isoformat(), {k:payload["rate_limits"].get(k) for k in ("primary","secondary")}]
                info = payload.get("info")
                usage = extract_usage(info)
                if not usage or not timestamp:continue
                cumulative=(info.get("total_token_usage") or {}).get("total_tokens")
                repeated=cumulative is not None and cumulative==last_total
                last_total=cumulative
                if pending or repeated:
                    pending=False
                    continue
                turn_id=current_turn_id
            turn_id = str(turn_id or f"turn-{len(records) + 1}")
            sid = session_id or path.stem.rsplit("-", 1)[-1]
            context=current_model if current_model != "unknown" else session_model
            record_index = len(records)
            records.append({
                "id": f"{sid}-{record_index + 1}",
                "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
                "date": timestamp.astimezone().date().isoformat(),
                "time": timestamp.astimezone().strftime("%H:%M"),
                "taskId": sid,
                "turnId": turn_id,
                "task": "",
                "_child":child if direct else None, "_dir":directory, "_guardian":state.get("guardian", False), "_req":digest, "_first":not records,
                "project": project_name(session_cwd),
                "model": tagged or context,
                "modelSource": "request" if tagged else ("unknown" if context=="unknown" else "context"),
                "usageSource": "request" if direct else "snapshot",
                **usage,
                "durationSeconds": 0,
                "speedOutput": 0,

            })
            if direct and not child and not state.get("guardian") and turn_id==current_turn_id:
                meta=records[-1]
                for field, value in (("expected",state.get("setting")),("effort",state.get("effort")),
                                     ("reportedEffort",payload.get("reasoning_effort"))):
                    if isinstance(value,str) and value:
                        meta[field]=value[:80]
                if state.get("reroute"):meta["rerouted"]=True
            records_by_turn.setdefault(turn_id, []).append(record_index)
            continue

        if ptype == "task_complete":
            turn_id = str(payload.get("turn_id") or current_turn_id)
            duration_ms = payload.get("duration_ms")
            try:
                duration_seconds = max(0.0, float(duration_ms) / 1000) if duration_ms is not None else 0
            except (TypeError, ValueError):
                duration_seconds = 0
            indexes = records_by_turn.get(turn_id, [])
            if duration_seconds > 0 and indexes:
                # Attach the turn duration once, on the final token event, and use
                # all turn output as the numerator for model generation speed.
                speed_output = sum(safe_int(records[i].get("output")) for i in indexes)
                records[indexes[-1]]["durationSeconds"] = round(duration_seconds, 6)
                records[indexes[-1]]["speedOutput"] = speed_output
            continue

    state.update(directory=directory,pending=pending,lastTotal=last_total,requests=sorted(ids))
    state["cursor"] = [session_id, project_name(session_cwd) if session_cwd else None,
                       current_turn_id, session_model, current_model]
    return None if end is None else handle.tell()

def dirkey(path):
    return hashlib.sha256(os.fsencode(os.path.normpath(path))).hexdigest()[:10]

def archive_paths(home):
    for folder in ('sessions','archived_sessions'):
        yield from (home/folder).rglob('rollout-*.jsonl.zst')

def anchor(f, offset):
    # Only persist a digest of the two boundaries, never log text.
    saved = f.tell()
    try:
        f.seek(0)
        head = f.read(min(2048, offset))
        size = min(4096, offset)
        f.seek(offset - size)
        return hashlib.sha256(head + f.read(size)).digest()
    finally:
        f.seek(saved)

def read_archive(source, path, state, parser):
    if sys.platform.startswith('linux'):
        with subprocess.Popen(['/usr/bin/zstd','-qdc'],stdin=source,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            parser(proc.stdout,path,state,None)
        if proc.returncode:
            raise OSError('incomplete archive')
    else:
        from backports import zstd
        try:
            with zstd.open(source, 'rb') as stream:
                parser(stream,path,state,None)
        except (EOFError, zstd.ZstdError) as exc:
            raise OSError('incomplete archive') from exc

def scan(paths, filename, parser, counts):
    seen=set()
    with closing(sqlite3.connect(filename,timeout=90)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS logs
         (k TEXT PRIMARY KEY, dev INTEGER, ino INTEGER, offset INTEGER,
          stamp INTEGER, guard BLOB, data BLOB)""")
        db.execute("BEGIN IMMEDIATE")
        keys={r[0] for r in db.execute("select k from logs")}
        for path in sorted(paths):
            key=hashlib.sha256(os.fsencode(path)).hexdigest()
            try:
                source=path.open("rb")
            except OSError:
                counts["unreadable"]=counts.get("unreadable",0)+1
                continue
            with source:
                seen.add(key)
                st=os.fstat(source.fileno())
                ident=(st.st_dev, st.st_ino & ((1 << 63) - 1))
                changed=st.st_mtime_ns if os.name=='nt' else st.st_ctime_ns
                size=st.st_size
                packed=path.suffix==".zst"
                if packed: counts["archives"]=counts.get("archives",0)+1
                cached=db.execute("select dev,ino,offset,stamp,guard,data from logs where k=?",(key,)).fetchone()
                mode="full"
                pos=0
                state={"rows":[], "bad":0}
                if cached and cached[:2]==ident:
                    off,stamp,guard,blob=cached[2:]
                    if (size==off and changed==stamp and anchor(source,off)==guard) or (not packed and size>off and anchor(source,off)==guard):
                        try:
                            state=json.loads(zlib.decompress(blob))
                            mode="hits" if size==off else "append"
                            pos=off
                        except (zlib.error,ValueError):
                            pass
                counts[mode]+=1
                if mode!="hits":
                    source.seek(pos)
                    if packed:
                        try:
                            read_archive(source,path,state,parser)
                        except OSError:
                            counts['failedArchives']=counts.get('failedArchives',0)+1
                            continue
                        stop=size
                    else:
                        stop=parser(source,path,state,size)
                    counts["bytes"]+=size-pos
                    data=zlib.compress(json.dumps(state,ensure_ascii=False,separators=(",",":")).encode(),2)
                    db.execute("insert or replace into logs values(?,?,?,?,?,?,?)",
                               (key,*ident,stop,changed,anchor(source,stop),data))
                yield state
        db.executemany("delete from logs where k=?",[(k,) for k in keys-seen])

def collect(home, cache):
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    started=time.monotonic()
    names=load_thread_names(home)
    stats=ParseStats()
    stats.cache={"hits":0,"append":0,"full":0,"bytes":0}
    rows=[]
    latest=None
    for state in scan(itertools.chain(iter_session_files(home,None),archive_paths(home)),cache/"ledger-v3.sqlite",parse_tail,stats.cache):
        stats.files_seen+=1
        stats.malformed_lines+=state["bad"]
        if state.get("quota"):
            ts,windows=state["quota"]
            obs=QuotaObservation(iso_dt(ts),windows)
            if latest is None or obs.observed_at>latest.observed_at:
                latest=obs
        if state["rows"]:
            stats.files_parsed+=1
            stats.sessions_with_tokens+=1
            for r in state["rows"]:
                sid=r["taskId"]
                r["task"]=names.get(sid) or short_session_name(sid)
                rows.append(r)
    rows,stats.extra=channels.partition(rows)
    directories={}
    for r in rows:
        directories.setdefault(r['project'],set()).add(r['_dir'])
    for r in rows:
        key=r.pop('_dir')
        if len(directories[r['project']])>1 and key:
            r['project']+=' · '+key[:6]
    stats.extra['collisionCount']=sum(len(group)>1 for group in directories.values())
    stats.sessions_with_tokens=len({r["taskId"] for r in rows})
    rows.sort(key=lambda r:(r["date"],r["time"],r["id"]))
    if rows:
        stats.touch(min(iso_dt(r["timestamp"]) for r in rows))
        stats.touch(max(iso_dt(r["timestamp"]) for r in rows))
    stats.token_events=len(rows)
    stats.cache["seconds"]=round(time.monotonic()-started,3)
    return rows,desktop_quota(latest),stats

def desktop_quota(observation):
    # The primary window can be weekly. Assign only explicitly known periods.
    if not observation:return None
    mapped={}
    for src in ("primary","secondary"):
        val=observation.rate_limits.get(src)
        if not isinstance(val,dict):continue
        minutes=safe_int(val.get("window_minutes"))
        if minutes in (300,10080):
            mapped["primary" if minutes==300 else "secondary"]=val
    return quota_payload(QuotaObservation(observation.observed_at,mapped))

def report():
    os.umask(0o077)
    home=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").expanduser().resolve()
    started=time.monotonic()
    root=Path(os.environ.get('XDG_CACHE_HOME') or Path.home()/'.cache')
    key=hashlib.sha256(os.fsencode(home)).hexdigest()[:16]
    cache=root/'codex-lens'/key
    rows,q,stats=collect(home,cache)
    channels.extend(stats.extra, home, cache, scan)
    stats.cache["seconds"]=round(time.monotonic()-started,3)
    result=payload_for(rows,q,stats,home)
    result["supplement"]=stats.extra
    result["meta"]["cache"]=stats.cache
    return result

if __name__=="__main__":
    result=report()
    if "--json" in sys.argv:
        print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
    else:
        print(result["meta"]["counts"],result["meta"]["cache"])
