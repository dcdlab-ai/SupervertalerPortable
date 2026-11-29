"""BATCH U2.1 recon 'before': our client (HEAD before the fix) + real JAR 0.1.8.
Runs on the HEAD worktree to pin the insecure behavior:
- client sends NO Authorization header on any request;
- client uses fixed port 8090;
- sidecar listens on 0.0.0.0 (all interfaces), reachable from a non-loopback IP;
- no checksum on download (_stream_to_file has no digest logic).
"""
import hashlib, json, socket, subprocess, sys, time, urllib.request

sys.path.insert(0, sys.argv[1])
from modules.okapi_sidecar import OkapiSidecar

JAR = r'D:\Supervertaler_clean\Supervertaler\okapi-sidecar\okapi-sidecar.jar'
JAVA = r'C:\Program Files\Eclipse Adoptium\jdk-25.0.3.9-hotspot\bin\java.exe'
results = {}

# 1. Client code state (static pins on the BEFORE code)
sc = OkapiSidecar(sidecar_dir='.')
results['port_is_default_8090'] = sc.port == 8090
results['has_token_attr'] = hasattr(sc, '_token')
results['expected_version'] = OkapiSidecar.EXPECTED_VERSION

import inspect, modules.okapi_sidecar as osc
src = inspect.getsource(osc)
results['download_has_sha256_check'] = 'hexdigest' in src and 'expected_sha256' in src
results['env_token_passed'] = 'SUPERVERTALER_SIDECAR_TOKEN' in src

# 2. Live: run the real JAR 0.1.8 the way our client does, measure socket
proc = subprocess.Popen([JAVA, '-jar', JAR, '--port=8090'],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
health = None
for _ in range(60):
    try:
        with urllib.request.urlopen('http://127.0.0.1:8090/health', timeout=1) as r:
            health = json.loads(r.read().decode()); break
    except Exception:
        time.sleep(0.5)
results['health'] = health

time.sleep(1)
netstat = subprocess.run(['netstat', '-ano', '-p', 'TCP'],
                         capture_output=True, text=True).stdout
listens = [l.strip() for l in netstat.splitlines()
           if ':8090' in l and 'LISTENING' in l]
results['listening_addrs'] = listens
results['listens_on_wildcard'] = any('0.0.0.0:8090' in l for l in listens)
results['listens_on_v6_wildcard'] = any('[::]:8090' in l for l in listens)

# 3. No-auth request reaches a protected-ish endpoint
try:
    with urllib.request.urlopen('http://127.0.0.1:8090/filters', timeout=3) as r:
        results['filters_no_auth_status'] = r.status
except Exception as e:
    results['filters_no_auth_status'] = f'err {e}'

# 4. Non-loopback reachability: bind to a local LAN IP and connect
lan_ip = None
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    s.connect(('8.8.8.8', 80))
    lan_ip = s.getsockname()[0]
except Exception:
    pass
finally:
    s.close()
results['lan_ip'] = lan_ip
if lan_ip:
    try:
        with urllib.request.urlopen(f'http://{lan_ip}:8090/health', timeout=3) as r:
            results['lan_reachable_status'] = r.status
    except Exception as e:
        results['lan_reachable_status'] = f'err {type(e).__name__}'

proc.terminate()
try:
    proc.wait(timeout=5)
except subprocess.TimeoutExpired:
    proc.kill()

print(json.dumps(results, indent=1))
ok = (results['port_is_default_8090'] and not results['has_token_attr']
      and results['listens_on_wildcard']
      and results.get('filters_no_auth_status') == 200
      and results.get('lan_reachable_status') == 200
      and not results['download_has_sha256_check']
      and not results['env_token_passed'])
print('BEFORE-VERDICT:', 'EXPECTED-INSECURE' if ok else 'MISMATCH')
sys.exit(0 if ok else 1)
