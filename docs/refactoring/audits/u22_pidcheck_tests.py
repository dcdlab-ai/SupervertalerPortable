"""BATCH U2.2 suite — sidecar PID identity check hardening (BEFORE/AFTER).

Covers modules/okapi_sidecar.py:
  T1  _decode_process_output: invalid bytes -> replacement chars, no raise;
  T2  wmic output with invalid bytes that still names java + our jar + our
      dir -> identity True (errors="replace" instead of UnicodeDecodeError);
  T3  wmic missing (FileNotFoundError) -> PowerShell Get-CimInstance fallback
      is used and a matching PS listing -> True;
  T4  wmic exits with empty output -> PowerShell fallback is attempted;
  T5  every identity query raises (OSError/timeout) -> False, never raises;
  T6  undecodable / foreign-dir listing -> False (left alone);
  T7  _stop_foreign_sidecar with a foreign PID does NOT run taskkill;
  T8  real process: _pid_is_our_sidecar(os.getpid()) -> False, no exception
      (exercises the real wmic/PowerShell path on this machine).

Code exit: 0 = all PASS, 1 = any FAIL. No Qt, no network.
"""
import os
import shutil
import subprocess
import sys
import types

STAGE = os.path.join(r"E:\Dev\Work_temp\SupervertalerPortable", "u22", "pidcheck")
if os.path.exists(STAGE):
    shutil.rmtree(STAGE)
os.makedirs(STAGE, exist_ok=True)

REPO = r"E:\Dev\SupervertalerPortable"
sys.path.insert(0, REPO)

import modules.okapi_sidecar as osc
from modules.okapi_sidecar import OkapiSidecar

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL") + f"  {name}" +
          (f"  [{detail}]" if detail and not cond else ""), flush=True)


def fake_run(stdout=b"", exc=None, record=None):
    def _run(cmd, **kw):
        if record is not None:
            record.append(list(cmd))
        if exc is not None:
            raise exc
        return types.SimpleNamespace(returncode=0, stdout=stdout, stderr=b"")
    return _run


OUR_DIR = os.path.join(STAGE, "our-sidecar-dir")
os.makedirs(OUR_DIR, exist_ok=True)
sc = OkapiSidecar(sidecar_dir=OUR_DIR)
OUR = str(sc.sidecar_dir.resolve()).lower()

real_run = osc.subprocess.run
real_sleep = osc.time.sleep
real_monotonic = osc.time.monotonic

# ── T1 decode ──────────────────────────────────────────────────────────
try:
    decoded = OkapiSidecar._decode_process_output(b"java\x81\xff-jar")
    check("T1 decode invalid bytes (no raise)", "\ufffd" in decoded, repr(decoded))
    check("T1 decode bytes keeps text", "java" in decoded, repr(decoded))
    check("T1 decode str passthrough",
          OkapiSidecar._decode_process_output("ok") == "ok")
    check("T1 decode None -> ''", OkapiSidecar._decode_process_output(None) == "")
except Exception as e:
    check("T1 decode invalid bytes (no raise)", False, repr(e))

# ── T2 wmic invalid bytes, still our sidecar ───────────────────────────
calls = []
line = f'javaw.exe -jar {OUR}\\okapi-sidecar.jar --port=1234'
osc.subprocess.run = fake_run(stdout=b"\xff\xfe" + line.encode() + b"\x81", record=calls)
try:
    check("T2 invalid bytes + our jar -> True", sc._pid_is_our_sidecar(4242) is True)
    check("T2 wmic queried first", calls and calls[0][0] == "wmic", str(calls[:1]))
except Exception as e:
    check("T2 invalid bytes + our jar -> True", False, repr(e))

# ── T3 wmic missing -> PowerShell fallback ─────────────────────────────
calls = []
ps_out = (f"Name       : javaw.exe\n"
          f"CommandLine : javaw.exe -jar \"{OUR}\\okapi-sidecar.jar\"\n").encode()


def run_wmic_missing(cmd, **kw):
    calls.append(list(cmd))
    if cmd[0] == "wmic":
        raise FileNotFoundError(2, "The system cannot find the file specified")
    return types.SimpleNamespace(returncode=0, stdout=ps_out, stderr=b"")


osc.subprocess.run = run_wmic_missing
try:
    ok = sc._pid_is_our_sidecar(4343)
    check("T3 missing wmic -> True via PowerShell", ok is True)
    check("T3 PowerShell fallback invoked",
          len(calls) >= 2 and calls[1][0] == "powershell"
          and "Get-CimInstance" in " ".join(calls[1]), str(calls))
except Exception as e:
    check("T3 missing wmic -> True via PowerShell", False, repr(e))

# ── T4 wmic empty output -> PowerShell attempted ───────────────────────
calls = []


def run_wmic_empty(cmd, **kw):
    calls.append(list(cmd))
    if cmd[0] == "wmic":
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
    return types.SimpleNamespace(returncode=0, stdout=ps_out, stderr=b"")


osc.subprocess.run = run_wmic_empty
try:
    ok = sc._pid_is_our_sidecar(4444)
    check("T4 empty wmic -> PowerShell", ok is True and len(calls) == 2, str(calls))
except Exception as e:
    check("T4 empty wmic -> PowerShell", False, repr(e))

# ── T5 every query raises -> False, no raise ───────────────────────────
osc.subprocess.run = fake_run(exc=subprocess.TimeoutExpired(cmd="wmic", timeout=5))
try:
    check("T5 all queries fail -> False", sc._pid_is_our_sidecar(4555) is False)
except Exception as e:
    check("T5 all queries fail -> False", False, repr(e))
osc.subprocess.run = fake_run(exc=OSError("spawn exploded"))
try:
    check("T5 spawn error -> False", sc._pid_is_our_sidecar(4556) is False)
except Exception as e:
    check("T5 spawn error -> False", False, repr(e))

# ── T6 foreign dir / garbage listing -> False ──────────────────────────
foreign = b"javaw.exe -jar C:\\Other\\tools\\okapi-sidecar.jar\n"
osc.subprocess.run = fake_run(stdout=foreign)
check("T6 foreign sidecar dir -> False", sc._pid_is_our_sidecar(4666) is False)
osc.subprocess.run = fake_run(stdout=b"\xff\xfe\xfe\xff")
check("T6 garbage listing -> False", sc._pid_is_our_sidecar(4667) is False)

# ── T7 _stop_foreign_sidecar with a foreign PID: no taskkill ───────────
osc.subprocess.run = real_run
kill_calls = []
orig_system = osc.platform.system
orig_post = osc.requests.post if osc.requests is not None else None
try:
    osc.platform.system = lambda: "Windows"
    if osc.requests is not None:
        osc.requests.post = lambda *a, **k: (_ for _ in ()).throw(OSError("down"))
    # Fast clock: monotonic advances 1s per call, sleeps are free.
    _clock = {"t": 0.0}
    osc.time.monotonic = lambda: _clock.__setitem__("t", _clock["t"] + 1.0) or _clock["t"]
    osc.time.sleep = lambda s: None
    sc7 = OkapiSidecar(sidecar_dir=OUR_DIR)
    sc7.is_running = lambda: True
    sc7._find_port_pid = lambda port: 4777
    sc7._pid_is_our_sidecar = lambda pid: False
    osc.subprocess.run = fake_run(stdout=b"", record=kill_calls)
    sc7._stop_foreign_sidecar()
    flat = " ".join(" ".join(c) for c in kill_calls)
    check("T7 foreign PID not killed", "taskkill" not in flat.lower(), flat[:200])
except Exception as e:
    check("T7 foreign PID not killed", False, repr(e))
finally:
    osc.platform.system = orig_system
    if osc.requests is not None and orig_post is not None:
        osc.requests.post = orig_post
    osc.time.monotonic = real_monotonic
    osc.time.sleep = real_sleep
    osc.subprocess.run = real_run

# ── T8 real path on this machine ───────────────────────────────────────
try:
    ok = sc._pid_is_our_sidecar(os.getpid())
    check("T8 own python PID -> False (real read)", ok is False)
    ident = OkapiSidecar._query_process_identity(os.getpid())
    check("T8 real identity read returns str", isinstance(ident, str))
except Exception as e:
    check("T8 own python PID -> False (real read)", False, repr(e))

print(f"\nSUITE U2.2 pidcheck: {len(PASS)} pass, {len(FAIL)} fail", flush=True)
if FAIL:
    print("FAILED:", FAIL, flush=True)
sys.exit(1 if FAIL else 0)
