"""Windows WebView2 and macOS WKWebView hosts. No HTTP server or report files."""
import json
import os
import secrets
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import demo
import incremental
import probe

SMOKE = "--smoke" in sys.argv
DEMO = SMOKE or "--demo" in sys.argv
CHUNK = 256 * 1024


def page():
    def read(name):
        return (ROOT / name).read_text(encoding="utf-8")

    nonce = secrets.token_urlsafe(24)
    html = read("desktop.html").replace("script-src ledger:", f"script-src 'nonce-{nonce}' 'unsafe-eval'")
    html = html.replace('<link rel="stylesheet" href="app.css">', '<style>'+read("app.css")+'</style>')
    desktop = read("desktop.js").replace("window.webkit.messageHandlers.ledger",
                                         "{postMessage: msg => api.post(msg)}")
    # The script is static. All log data crosses the bridge as JSON values, never code.
    script = """
    window.addEventListener('pywebviewready', async () => {
      try {
        const api = window.pywebview.api;
        const count = await api.scan();
        const parts = [];
        for (let i=0; i<count; i++) parts.push(await api.part(i));
        const snapshot = JSON.parse(parts.join(''));
        parts.length = 0;
        window.__LEDGER_DATA__ = snapshot.data;
        window.__CODEX_QUOTA_SNAPSHOT__ = snapshot.data.quota;
        window.previousView = snapshot.previous;
        window.zoomPct = snapshot.zoom;
        document.documentElement.style.zoom = snapshot.zoom+'%';
        window.addEventListener('keydown', e => {
          const mod = e.ctrlKey || e.metaKey;
          if (mod && ['=', '+', '-', '0'].includes(e.key)) {
            e.preventDefault();
            api.post(JSON.stringify({zoom:e.key==='0'?0:e.key==='-'?-1:1}));
          } else if (e.key==='F5' || (mod && e.key==='r')) {
            e.preventDefault();
            document.getElementById('refresh-button').click();
          }
        });
    """ + desktop + "\nwindow.probeUpdate=probeUpdate;\n" + read('app.js') + """
        document.querySelector('#startup').remove();
      } catch (err) {
        document.querySelector('#startup').textContent='无法加载用量，请重新打开应用。 / Could not load usage. Reopen Codex Lens.';
        console.error(err);
      }
    }, {once:true});
    """
    head = html.split('<!-- The GTK host')[0]
    return (head + '<div id="startup" style="position:fixed;inset:0;z-index:99999;display:grid;'
            'place-items:center;background:#f8fafc;color:#17243b;font-size:18px">'
            '正在读取本机用量… / Loading local usage…</div>'
            f'<script nonce="{nonce}">{script}</script></body></html>')


class Bridge:
    def __init__(self):
        self._previous = self._result = self._cancel = None
        self._lock = threading.Lock()
        self._text = ""
        self._ok = False
        self._settings = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"codex-lens"/"zoom.txt"
        try:
            self._zoom = max(90,min(160,int(self._settings.read_text())))
        except (ValueError, OSError):
            self._zoom = 100

    def scan(self):
        data = demo.demo_report() if DEMO else incremental.report()
        data["probe"] = dict(available=bool(probe.NODE and probe.SUPPORTED),demo=DEMO,
                             custom=bool(os.getenv("CODEX_HOME")),models=sorted(probe.SUPPORTED),
                             efforts=sorted(probe.EFFORTS),last=self._result)
        self._text = json.dumps(dict(data=data,previous=self._previous,zoom=self._zoom),separators=(',',':'))
        return (len(self._text)+CHUNK-1)//CHUNK

    def part(self, number):
        start = number*CHUNK
        chunk = self._text[start:start+CHUNK]
        if start+CHUNK >= len(self._text):
            self._text = ""
        return chunk

    def _show(self, result):
        self._window.evaluate_js("window.probeUpdate("+json.dumps(result)+")")

    def post(self, message):
        d = json.loads(message)
        if d.get("ready"):
            if SMOKE:
                if self._previous is None:
                    self._window.evaluate_js("document.getElementById('refresh-button').click()")
                else:
                    self._ok = d["tasks"] > 0 and d["screen"] == self._previous["state"]["screen"]
                    self._window.destroy()
        elif d.get("zoom") in (-1,0,1):
            self._zoom = max(90,min(160,self._zoom+10*d['zoom'])) if d['zoom'] else 100
            self._window.evaluate_js("document.getElementById('normal').textContent="
                                     f"document.documentElement.style.zoom='{self._zoom}%'")
            if not DEMO:
                self._settings.parent.mkdir(parents=True,exist_ok=True)
                self._settings.write_text(str(self._zoom))
        elif d.get("probe") == "stop":
            if self._cancel:
                self._cancel.set()
        elif d.get("refresh"):
            if self._cancel:
                self._window.evaluate_js("window.refreshFailed?.()")
                return
            self._previous = d
            self._window.load_html(page())
        elif d.get("probe") in ("manual","offline") and self._lock.acquire(False):
            self._cancel = threading.Event()
            try:
                if d["probe"] == "offline":
                    result = probe.score(d.get("samples",[]))
                    result.update(model=d.get("model"),offline=True)
                elif DEMO or os.getenv("CODEX_HOME"):
                    result = {"error":"model"}
                else:
                    result = probe.run(d.get("model"),d.get("effort"),self._cancel,
                                       lambda n:self._show({"progress":n}))
            except Exception:
                result = {"error":"engine"}
            finally:
                self._cancel = None
                self._lock.release()
            self._result = result
            self._show(result)


if __name__ == "__main__":
    import webview
    os.umask(0o077)
    bridge = Bridge()
    bridge._window = webview.create_window("Codex Lens",html=page(),js_api=bridge,
                                           width=1260,height=820,min_size=(840,560))
    def cancel():
        if bridge._cancel:
            bridge._cancel.set()
    bridge._window.events.closed += cancel
    webview.start(gui="edgechromium" if os.name=="nt" else "cocoa",private_mode=True)
    if SMOKE:
        sys.exit(0 if bridge._ok else 1)
