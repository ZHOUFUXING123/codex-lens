"""Single instance desktop host. All resources are served in memory, without a listener."""
import gi, os, sys, json, threading, traceback
from pathlib import Path
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, Gdk, Gio, GLib, WebKit2 as Web
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"scripts"))
from incremental import report
import probe

def encode_report(payload):
    # Share repeated metadata across requests, keeping large histories cheap to load.
    rows=payload.pop('records')
    catalog={}
    columns=('taskId','task','project','turnId','model','expected','effort','reportedEffort','modelSource','usageSource','agent','rerouted')
    values=('id','timestamp','date','time','input','cached','output','reasoning','total','durationSeconds','speedOutput')
    data=[]
    for r in rows:
        key=tuple(r.get(c) for c in columns)
        i=catalog.setdefault(key,len(catalog))
        data.append([i]+[r[c] for c in values])
    payload['keys']=[dict(zip(columns,key)) for key in catalog]
    payload['events']=data
    encoded=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    fields=','.join(f'{v}:a[{i+1}]' for i,v in enumerate(values))
    return "(()=>{const p=JSON.parse("+json.dumps(encoded,ensure_ascii=False)+");p.records=p.events.map(a=>({...p.keys[a[0]],"+fields+"}));delete p.keys;delete p.events;return p})()"

GLib.set_prgname("codex-lens")
GLib.set_application_name("Codex Lens")
TEST="--smoke" in sys.argv
DEMO=TEST or "--demo" in sys.argv
os.umask(0o077)
URI="ledger://app/desktop.html"
class Desktop(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.local.CodexLens"+(".Smoke" if TEST else ".Demo" if DEMO else ""))
        self.busy=False
        self.epoch=0
        self.win=None
        self.data=b""
        self.outcome=1
        self.probing=None
        self.result=None
    def do_activate(self):
        if self.win:
            self.win.present()
            return
        self.win=Gtk.ApplicationWindow(application=self,title="Codex Lens · Demo" if DEMO else "Codex Lens")
        self.win.set_wmclass("codex-lens","CodexLens")
        try:
            self.win.set_icon_from_file(str(ROOT/"ledger.svg"))
        except GLib.Error:
            self.win.set_icon_name("codex-lens")
        display=Gdk.Display.get_default()
        area=(display.get_primary_monitor() or display.get_monitor(0)).get_workarea()
        self.win.set_default_size(min(1480,int(area.width*.93)),min(980,int(area.height*.90)))
        self.stack=Gtk.Stack()
        self.msg=Gtk.Label(label="正在读取本机 Codex 用量…")
        self.stack.add_named(self.msg,"wait")
        context=Web.WebContext.new_ephemeral()
        context.register_uri_scheme("ledger",self.serve,None)
        context.get_security_manager().register_uri_scheme_as_secure("ledger")
        self.view=Web.WebView.new_with_context(context)
        self.zoomfile=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'codex-lens'/'zoom.txt'
        try:self.zoom=max(90,min(160,int(self.zoomfile.read_text())))
        except (ValueError,OSError):self.zoom=110
        self.view.set_zoom_level(self.zoom/100)
        self.view.get_settings().set_enable_write_console_messages_to_stdout(TEST)
        manager=self.view.get_user_content_manager()
        manager.connect("script-message-received::ledger",self.receive)
        manager.register_script_message_handler("ledger")
        self.view.connect("decide-policy",self.policy)
        self.view.connect("web-process-terminated",self.crashed)
        self.stack.add_named(self.view,"web")
        self.win.add(self.stack)
        self.win.connect("key-press-event",self.key)
        self.win.connect("destroy",lambda *_: self.probing and self.probing.set())
        self.win.show_all()
        if TEST:
            self.win.iconify()
            GLib.timeout_add_seconds(50,self.quit)
        self.scan(None)
    def change_zoom(self,delta):
        self.zoom=max(90,min(160,self.zoom+delta*10)) if delta else 100
        self.view.set_zoom_level(self.zoom/100)
        self.js(f"document.getElementById('normal').textContent='{self.zoom}%'")
        if not DEMO:
            self.zoomfile.parent.mkdir(parents=True,exist_ok=True)
            self.zoomfile.write_text(str(self.zoom))
    def key(self,win,event):
        ctrl=event.state & Gdk.ModifierType.CONTROL_MASK
        shortcuts={Gdk.KEY_equal:1,Gdk.KEY_plus:1,Gdk.KEY_KP_Add:1,Gdk.KEY_minus:-1,Gdk.KEY_KP_Subtract:-1,Gdk.KEY_0:0,Gdk.KEY_KP_0:0}
        if ctrl and event.keyval in shortcuts:
            self.change_zoom(shortcuts[event.keyval])
            return True
        if ctrl and event.keyval in (Gdk.KEY_q,Gdk.KEY_w):
            win.close()
            return True
        if event.keyval==Gdk.KEY_F5 or (ctrl and event.keyval==Gdk.KEY_r):
            self.js("document.getElementById('refresh-button')?.click()")
            return True
        return False
    def policy(self,view,decision,kind):
        if kind in (Web.PolicyDecisionType.NAVIGATION_ACTION,Web.PolicyDecisionType.NEW_WINDOW_ACTION):
            uri=decision.get_navigation_action().get_request().get_uri()
            if not (uri.split('#')[0].split('?')[0]==URI or uri.startswith('blob:')):
                decision.ignore()
                return True
        return False
    def serve(self,req,_):
        path=req.get_path()
        if path=="/usage.js":
            body=self.data
        elif path=="/desktop.html":
            body=(ROOT/"desktop.html").read_bytes().replace(b'usage.js"',f'usage.js?v={self.epoch}"'.encode())
        elif path in ("/desktop.js","/app.css","/app.js"):
            body=(ROOT/path[1:]).read_bytes()
        else:
            body=b""
        mime={".html":"text/html",".js":"application/javascript",".css":"text/css"}.get(Path(path).suffix,"text/plain")
        req.finish(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(body)),len(body),mime+"; charset=utf-8")
    def scan(self,prev):
        if self.busy:return
        self.busy=True
        def worker():
            try:
                if DEMO:
                    from demo import demo_report
                    payload=demo_report()
                else:
                    payload=report()
                print("Lens scan",payload["meta"]["cache"],flush=True)
                payload['probe']={'available':bool(probe.NODE and probe.SUPPORTED),'demo':DEMO,'custom':bool(os.environ.get('CODEX_HOME')),'models':sorted(probe.SUPPORTED),'efforts':sorted(probe.EFFORTS),'last':self.result}
                encoded=encode_report(payload)
                source=f"window.zoomPct={self.zoom};window.__LEDGER_DATA__="+encoded+";window.__CODEX_QUOTA_SNAPSHOT__=window.__LEDGER_DATA__.quota;window.previousView="+json.dumps(prev)+";"
                GLib.idle_add(self.load,source.encode())
            except Exception as exc:
                print("Lens scan failed",type(exc).__name__,flush=True)
                if TEST: traceback.print_exc()
                GLib.idle_add(self.failed)
        threading.Thread(target=worker,daemon=True).start()
    def load(self,data):
        self.data=data
        self.epoch+=1
        self.view.load_uri(URI+"?v="+str(self.epoch))
        GLib.timeout_add_seconds(15,self.watch,self.epoch)
    def watch(self,epoch):
        if self.busy and self.epoch==epoch:self.failed()
        return False
    def failed(self):
        self.busy=False
        if self.epoch and self.stack.get_visible_child_name()=="web":
            self.js("window.refreshFailed?.()")
        else:
            self.msg.set_text("用量加载失败，请关闭后重试。")
    def crashed(self,*args):
        self.msg.set_text("显示进程已退出，请重新打开 Codex Lens。")
        self.stack.set_visible_child_name("wait")
    def js(self,s):
        self.view.evaluate_javascript(s,-1,None,None,None,None,None)
    def probe_update(self,info):
        if 'progress' not in info:
            self.probing=None
            self.result=info
        self.js("window.probeUpdate?.("+json.dumps(info)+")")
        return False
    def start_probe(self,d):
        if self.busy or self.probing:return
        if d.get("probe")=="manual" and (DEMO or os.environ.get("CODEX_HOME")):
            self.probe_update({"error":"model"})
            return
        event=threading.Event()
        self.probing=event
        def worker():
            try:
                if d.get('probe')=='offline':
                    samples=d.get('samples')
                    result=probe.score(samples if isinstance(samples,list) else [])
                    result.update(model=d['model'],offline=True)
                elif DEMO:
                    result={'error':'request'}
                else:
                    result=probe.run(d.get('model'),d.get('effort'),event,
                        lambda n:GLib.idle_add(self.probe_update,{'progress':n}))
            except Exception:
                result={'error':'engine'}
            GLib.idle_add(self.probe_update,result)
        threading.Thread(target=worker,daemon=True).start()
    def receive(self,manager,res):
        d=json.loads(res.get_js_value().to_string())
        if TEST and "failedAt" in d:
            print("Smoke failed",d["failedAt"],flush=True)
            self.quit()
            return
        if "zoom" in d and d["zoom"] in (-1,0,1):
            self.change_zoom(d["zoom"])
        elif d.get("probe")=="stop":
            if self.probing:self.probing.set()
        elif d.get("probe") in ("offline","manual"):
            self.start_probe(d)
        elif d.get("refresh"):
            if self.probing:
                self.js("window.refreshFailed?.()")
                return
            if TEST: print("before refresh", d["state"]["range"],flush=True)
            self.scan(d)
        elif d.get("ready"):
            self.busy=False
            self.stack.set_visible_child_name("web")
            print("Lens ready",d,flush=True)
            if TEST:
                if self.epoch==1:
                    self.js("""try { if(records.some(r=>r.model==='codex-auto-review'))throw Error('Review leak');
                    const sidebar=id=>q('.nav-list [data-target="'+id+'"]').click();
                    const tab=id=>q('#view-switch [data-view="'+id+'"]').click();
                    const checkView=(group,id,selector)=>{
                      if(qa('.nav-list button').length!==4 || q('.nav-list [aria-current]').dataset.target!==group ||
                         state.screen!==id || !q(selector).offsetWidth || document.body.scrollWidth>innerWidth+2)
                        throw Error('Navigation '+id);
                      if(['sessions','models'].includes(group)){
                        if(q('#view-switch [aria-current]').dataset.view!==id || !q('#view-switch').offsetWidth)throw Error('Tab '+id);
                      }else if(q('#view-switch').offsetWidth)throw Error('Unexpected tabs');
                    };
                    checkView('overview','overview','#brief');
                    q('#fp-brief').click();
                    checkView('models','models','#fp-detail');
                    q('#sources [data-jump=background]').click();
                    checkView('models','background','#background');
                    tab('review');
                    checkView('models','review','#review');
                    tab('models');
                    sidebar('check');
                    checkView('check','check','#check');
                    if(!q('#probe-run') || !q('#check-summary') || !q('#review .ch-totals'))throw Error('Missing UI');
                    sidebar('overview');
                    q('#counts').click();
                    checkView('sessions','sessions','.tasks-panel');
                    tab('attribution');
                    checkView('sessions','attribution','.attribution-grid');
                    q('[data-range="30d"]').click();
                    tab('distribution');
                    checkView('sessions','distribution','.outlier-panel');
                    const labels=Array.from(document.querySelectorAll('#outlier-chart text'), t=>t.getBoundingClientRect());
                    const conflict=labels.some((a,i)=>labels.slice(i+1).some(b=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top));
                    if(conflict || labels.length<6 || !document.querySelector('#point-list button'))throw Error('Chart check');
                    document.querySelector('[data-axis="linear"]').click();
                    tab('sessions');
                    if(document.querySelector('.table-scroll').scrollWidth>document.querySelector('.table-scroll').clientWidth+1)throw Error('Table too wide');
                    document.querySelector('#task-table-body [data-task]').click();
                    if (document.querySelector('.turn-line') && document.querySelector('.drawer-backdrop.open')){
                      document.querySelector('#drawer-close').click();
                      tab('attribution');
                      document.getElementById('refresh-button').click();
                    }else throw Error("drawer");
                    }catch(err){bridge.postMessage(JSON.stringify({failedAt:String(err)}))}""")
                elif d["screen"]=="attribution" and d["range"]=="30d" and d["lang"]=="zh" and d["tasks"]>0:
                    self.outcome=0
                if self.epoch>1:self.quit()
app=Desktop()
code=app.run([sys.argv[0]])
sys.exit(app.outcome if TEST else code)
