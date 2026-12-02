"""BATCH U2.1 suite 'after' (fixed code in E:\\Dev\\SupervertalerPortable).

U2.2 fixture fix: the suite no longer depends on an INSTALLED product JAR.
 T5/T9 use a local empty placeholder jar (the 0.2.0 gate reads the version
 stamp first, so the jar body is irrelevant), and T10 builds its own runnable
 sleeper JAR with the JDK's javac/jar — so the suite is self-contained.

Covers:
 T1  client picks a free loopback port + fresh per-instance token;
 T2  explicit port still honoured;
 T3  token passed via env, never on the command line (fake Popen);
 T4  every request but /health carries the Bearer token (fake requests);
 T5  security gate: pre-0.2.0 JAR (stamp 0.1.8) -> start() refuses,
     version_too_old set, no java launched;
 T6  version gate helper: parseable old/new, unparseable -> allowed;
 T7  basename_safe: .., absolute, separators, reserved chars, empty;
 T8  checksum: correct digest accepted, wrong digest rejected (old JAR kept);
 T9  LIVE with a 0.1.8 stamp via the fixed client start(): refused
     (gate) -> nothing spawned;
 T10 LIVE fake sidecar 0.2.0 (HTTP server with token check) + a real JVM
     stopped by PID via stop() leaves no process behind.
"""
import hashlib, http.server, json, os, shutil, subprocess, sys, threading, time
import urllib.request
from pathlib import Path

sys.path.insert(0, r'E:\Dev\SupervertalerPortable')
import modules.okapi_sidecar as osc
from modules.okapi_sidecar import OkapiSidecar, basename_safe

STAGE = os.path.dirname(os.path.abspath(__file__))
JDK_BIN = r'C:\Program Files\Eclipse Adoptium\jdk-25.0.3.9-hotspot\bin'
JAVA = os.path.join(JDK_BIN, 'java.exe')


def run_text(cmd):
    """Run a Windows listing tool without failing on localized output.

    U2.2: tasklist/netstat print in the OEM code page (e.g. cp866 on a
    Russian Windows) and this runtime decodes text=True as UTF-8, so a stray
    Cyrillic byte raised UnicodeDecodeError mid-battery. Explicit UTF-8 +
    replace keeps the ASCII parts (PID, 'java.exe', 'LISTENING') usable.
    """
    return subprocess.run(cmd, capture_output=True, encoding='utf-8',
                          errors='replace').stdout


def build_sleeper_jar(where):
    """Compile a tiny long-running class into a runnable jar (T10 fixture).

    U2.2: the old T10 launched the product's installed okapi-sidecar.jar,
    which made the suite fail on a checkout without the build. The PID-stop
    behaviour under test is process-level, so any live JVM works.
    """
    os.makedirs(where, exist_ok=True)
    src = os.path.join(where, 'Sleeper.java')
    with open(src, 'w', encoding='utf-8') as f:
        f.write("public class Sleeper { public static void main(String[] a) "
                "throws Exception { Thread.sleep(120000); } }\n")
    subprocess.run([os.path.join(JDK_BIN, 'javac.exe'), '-d', where, src],
                   check=True, capture_output=True, timeout=120)
    manifest = os.path.join(where, 'MANIFEST.MF')
    with open(manifest, 'w', encoding='utf-8', newline='\n') as f:
        f.write("Manifest-Version: 1.0\nMain-Class: Sleeper\n\n")
    jar_path = os.path.join(where, 'sleeper.jar')
    subprocess.run([os.path.join(JDK_BIN, 'jar.exe'), 'cfm', jar_path,
                    manifest, '-C', where, 'Sleeper.class'],
                   check=True, capture_output=True, timeout=120)
    return jar_path

PASS, FAIL = [], []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" + (f"  [{detail}]" if detail and not cond else ""))

real_requests = osc.requests

# ── T1 free port + fresh token ─────────────────────────────────────
a = OkapiSidecar(sidecar_dir='.')
b = OkapiSidecar(sidecar_dir='.')
check("T1 free port != 8090", 1024 < a.port < 65536 and a.port != 8090, str(a.port))
check("T1 base_url loopback", a.base_url == f"http://127.0.0.1:{a.port}")
check("T1 tokens differ per instance", a._token != b._token and len(a._token) >= 32)
check("T1 token not in url", a._token not in a.base_url)

# ── T2 explicit port honoured ──────────────────────────────────────
check("T2 explicit port", OkapiSidecar(port=8097, sidecar_dir='.').port == 8097)

# ── T3 token via env, not argv ─────────────────────────────────────
tmp = os.path.join(STAGE, 't3'); os.makedirs(tmp, exist_ok=True)
open(os.path.join(tmp, 'okapi-sidecar.jar'), 'wb').close()
sc = OkapiSidecar(sidecar_dir=tmp)
seen = {}
class FakeProc:
    pid = 1
    stdout = None
    def poll(self): return None
def fake_popen(cmd, **kw):
    seen['cmd'], seen['env'] = cmd, kw.get('env')
    return FakeProc()
orig_popen = osc.subprocess.Popen
osc.subprocess.Popen = fake_popen
sc._find_java = lambda: JAVA
sc.is_running = lambda: False
sc._wait_for_ready = lambda: True
sc.get_version = lambda: OkapiSidecar.EXPECTED_VERSION
orig_atexit = osc.atexit.register
osc.atexit.register = lambda f: None
ok_start = sc.start()
osc.subprocess.Popen = orig_popen
osc.atexit.register = orig_atexit
check("T3 start ok (fake)", ok_start)
check("T3 token in env", seen.get('env', {}).get('SUPERVERTALER_SIDECAR_TOKEN') == sc._token)
check("T3 token not in argv", not any(sc._token in str(p) for p in seen.get('cmd', [])))
check("T3 port arg in argv", any(f"--port={sc.port}" in str(p) for p in seen.get('cmd', [])))

# ── T4 auth header on every request but health ─────────────────────
sc2 = OkapiSidecar(sidecar_dir=tmp)
calls = []
class Resp:
    status_code = 200
    content = b''
    text = ''
    def json(self): return {"segments": [], "filename": "a", "tuCount": 0,
                            "translationUnits": [], "valid": True, "issues": [],
                            "languages": [], "filters": [], "version": "0.2.0"}
def fake(method):
    def call(url, **kw):
        calls.append((method, url.rsplit('/', 1)[-1], kw.get('headers')))
        return Resp()
    return call
osc.requests = type('R', (), {'post': staticmethod(fake('post')),
                              'get': staticmethod(fake('get'))})
doc = os.path.join(tmp, 'a.html')
open(doc, 'w', encoding='utf-8').write('<p>x</p>')
for action in (lambda: sc2.extract(doc), lambda: sc2.read_tmx(doc),
               lambda: sc2.validate_tmx(doc), lambda: sc2.segment('x'),
               lambda: sc2.get_supported_filters(), lambda: sc2._stop_foreign_sidecar()):
    try: action()
    except Exception: pass
osc.requests = real_requests
sent = [c for c in calls if c[1] != 'health']
check("T4 endpoints covered",
      {c[1] for c in sent} >= {"extract", "read", "validate", "segment", "filters", "shutdown"},
      str(sorted({c[1] for c in sent})))
check("T4 all carry bearer",
      all(c[2] == {"Authorization": f"Bearer {sc2._token}"} for c in sent))

# ── T5 gate: pre-0.2.0 JAR refused ─────────────────────────────────
t5 = os.path.join(STAGE, 't5'); os.makedirs(t5, exist_ok=True)
# U2.2: a local placeholder jar — the gate refuses on the version stamp
# before the jar is opened, so no installed product JAR is needed.
open(os.path.join(t5, 'okapi-sidecar.jar'), 'wb').close()
open(os.path.join(t5, 'okapi-sidecar.version'), 'w').write('0.1.8')
sc3 = OkapiSidecar(sidecar_dir=t5)
check("T5 hint reads 0.1.8", sc3.installed_version_hint() == '0.1.8')
pids_before = run_text(['tasklist', '/FI', 'IMAGENAME eq java.exe']).count('java.exe')
ok = sc3.start()
check("T5 start refused", ok is False)
check("T5 version_too_old set", sc3.version_too_old is True)
check("T5 no java spawned", sc3._process is None)
time.sleep(0.5)
pids_after = run_text(['tasklist', '/FI', 'IMAGENAME eq java.exe']).count('java.exe')
check("T5 java process count unchanged", pids_before == pids_after,
      f"{pids_before}->{pids_after}")

# ── T6 version gate helper ─────────────────────────────────────────
va = OkapiSidecar._version_at_least
check("T6 0.2.0 allowed, 0.1.8 refused",
      va('0.2.0', (0, 2, 0)) and not va('0.1.8', (0, 2, 0)))
check("T6 0.1.9 refused", not va('0.1.9', (0, 2, 0)))
check("T6 unparseable allowed", va('weird', (0, 2, 0)) and va('', (0, 2, 0)))
check("T6 higher allowed", va('1.0.0', (0, 2, 0)))

# ── T7 basename_safe ───────────────────────────────────────────────
check("T7 rel traversal", basename_safe(r'..\..\x.bat') == 'x.bat')
check("T7 unix abs", basename_safe('/etc/passwd') == 'passwd')
check("T7 windows abs", basename_safe(r'C:\Users\D\Startup\evil.docx') == 'evil.docx')
check("T7 dotdot bare", basename_safe('..') == 'upload')
check("T7 empty", basename_safe('') == 'upload')
check("T7 reserved chars", basename_safe('a:b*c?"<>|d.docx') == 'a_b_c_____d.docx')
check("T7 normal kept", basename_safe('normal file.docx') == 'normal file.docx')
check("T7 control chars", basename_safe('bad\x01name.docx') == 'bad_name.docx')

# ── T8 checksum on download ────────────────────────────────────────
class FakeStreamResp:
    status_code = 200
    headers = {"Content-Length": "10"}
    def raise_for_status(self): pass
    def iter_content(self, chunk_size): return iter([b'0123456789'])
    def __enter__(self): return self
    def __exit__(self, *a): return False

good_sha = hashlib.sha256(b'0123456789').hexdigest()
bad_sha = 'f' * 64
dest = os.path.join(STAGE, 't8.bin')
osc.requests = type('R', (), {'get': staticmethod(lambda *a, **k: FakeStreamResp())})
try:
    OkapiSidecar._stream_to_file('https://example.invalid/x.zip', dest, None, good_sha)
    check("T8 correct digest accepted",
          os.path.exists(dest)
          and hashlib.sha256(open(dest, 'rb').read()).hexdigest() == good_sha)
except Exception as e:
    check("T8 correct digest accepted", False, repr(e))
try:
    OkapiSidecar._stream_to_file('https://example.invalid/x.zip', dest, None, bad_sha)
    check("T8 wrong digest rejected", False, "no exception")
except ValueError as e:
    check("T8 wrong digest rejected", True, str(e)[:60])
except Exception as e:
    check("T8 wrong digest rejected", False, repr(e))
osc.requests = real_requests
# old JAR preserved after a rejected download (jar-only path):
t8d = os.path.join(STAGE, 't8dir'); os.makedirs(t8d, exist_ok=True)
open(os.path.join(t8d, 'okapi-sidecar.jar'), 'wb').write(b'OLDJAR')
osc.requests = type('R', (), {'get': staticmethod(lambda *a, **k: FakeStreamResp())})
okd = OkapiSidecar()._download_install_jar_only('https://example.invalid/x.jar',
                                                Path(t8d), None)
osc.requests = real_requests
check("T8 failed download -> False", okd is False)
check("T8 old JAR preserved",
      open(os.path.join(t8d, 'okapi-sidecar.jar'), 'rb').read() == b'OLDJAR')

# ── T9 LIVE: pre-0.2.0 stamp via the fixed client start() refused ──
sc9 = OkapiSidecar(sidecar_dir=t5)
net_before = run_text(['netstat', '-ano', '-p', 'TCP'])
ok = sc9.start()
check("T9 live start refused (0.1.8 stamp)", ok is False and sc9.version_too_old)
net_after = run_text(['netstat', '-ano', '-p', 'TCP'])
check("T9 no listener spawned by us",
      sum('LISTENING' in l for l in net_after.splitlines()) <=
      sum('LISTENING' in l for l in net_before.splitlines()))

# ── T10 LIVE: fake 0.2.0 sidecar with token check; stop() by PID ───
sc10 = OkapiSidecar(sidecar_dir=tmp)
class TokenServer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/health':
            body = json.dumps({"status": "ok", "version": "0.2.0",
                               "token_required": True}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            auth = self.headers.get('Authorization')
            self.send_response(200 if auth == f"Bearer {sc10._token}" else 401)
            self.send_header('Content-Length', '2')
            self.end_headers()
            self.wfile.write(b'{}')
    def do_POST(self):
        self.do_GET()
    def log_message(self, *a): pass

srv = http.server.ThreadingHTTPServer(('127.0.0.1', sc10.port), TokenServer)
threading.Thread(target=srv.serve_forever, daemon=True).start()
check("T10 health ok", sc10.is_running() and sc10.get_version() == '0.2.0')
check("T10 token accepted", sc10._accepts_our_token())
r = real_requests.get(f"http://127.0.0.1:{sc10.port}/filters",
                      headers={"Authorization": "Bearer wrong"}, timeout=2)
check("T10 wrong token rejected", r.status_code == 401)
r = real_requests.get(f"http://127.0.0.1:{sc10.port}/filters", timeout=2)
check("T10 no token rejected", r.status_code == 401)
srv.shutdown()

# real JVM stopped by PID via stop() — self-built sleeper JAR (U2.2)
sleeper_jar = build_sleeper_jar(os.path.join(STAGE, 't10-jvm'))
proc = subprocess.Popen([JAVA, '-jar', sleeper_jar],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
sc11 = OkapiSidecar(sidecar_dir=tmp)
sc11._process = proc
sc11._started_by_us = True
pid = proc.pid
sc11.stop()
time.sleep(1)
alive = run_text(['tasklist', '/FI', f'PID eq {pid}'])
check("T10 stop by PID kills the JVM", str(pid) not in alive, f"pid {pid}")
check("T10 stop clears state", sc11._process is None and sc11._started_by_us is False)

print(f"\nSUITE U2.1: {len(PASS)} pass, {len(FAIL)} fail")
if FAIL:
    print("FAILED:", FAIL)
sys.exit(1 if FAIL else 0)
