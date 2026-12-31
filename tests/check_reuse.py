"""Does Shobdo use a model that is already on this PC? python check_reuse.py <empty test folder> <real model file> <case>"""
import os, sys, time, shutil, http.server, threading, re
top, real, case = sys.argv[1:4]; box = os.path.join(top, case); shutil.rmtree(box, ignore_errors=True); os.makedirs(box)
hits = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        a = int(re.match(r"bytes=(\d+)", s.headers["Range"])[1]); hits.append(a); n = os.path.getsize(real)
        s.send_response(206); s.send_header("Content-Length", str(n - a)); s.end_headers()
        with open(real, "rb") as f: f.seek(a); shutil.copyfileobj(f, s.wfile, 1 << 20)
web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=web.serve_forever, daemon=True).start()
os.environ.update(SHOBDO_DATA=box + "/data", SHOBDO_MODEL_URL=f"http://127.0.0.1:{web.server_port}/m")
if case != "present":  # a PC without the model
    for k in ("HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "XDG_CACHE_HOME"): os.environ.pop(k, None)
    os.environ.update(USERPROFILE=box + "/user", LOCALAPPDATA=box + "/local")
if case == "damaged":
    d = box + "/user/.cache/huggingface/hub/models--MahmoudAshraf--mms-300m-1130-forced-aligner/snapshots/x"; os.makedirs(d); shutil.copyfile(real, d + "/model.safetensors")
    with open(d + "/model.safetensors", "r+b") as f: f.seek(9 * 10**8); f.write(b"broken")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")); import server
def app(): return server.App()
def wait(a, what):
    t, seen = time.time(), []
    while time.time() - t < 50:
        s = (a.model.state, a.model.local)
        if not seen or seen[-1] != s: seen.append(s)
        if not a.model.busy(): break
        time.sleep(.02)
    i = a.model.info(); print(f"[{case}] {what}: {' > '.join(x[0] + ('*' if x[1] else '') for x in seen)} | now {i['state']} found={i['found']} err={i['error']!r} | download requests {len(hits)} | {time.time()-t:.1f}s", flush=True)
a = app()
if case == "present":
    wait(a, "first start"); print("   shares the file, no extra space:", os.path.samefile(a.model.file, os.path.realpath(real)))
    a = app(); wait(a, "second start"); a.model.delete(); wait(a, "after Delete"); print("   original still there:", os.path.getsize(os.path.realpath(real)))
    a = app(); wait(a, "start after Delete"); a.model.start(); wait(a, "button pressed")
    a.model.wipe(a.model.folder); open(a.model.file + ".part", "wb").write(b"x" * 1000); a.settings["model_checked"] = ""; a.settings.save()
    a = app(); wait(a, "half download left over"); print("   files:", os.listdir(a.model.folder))
else:
    wait(a, "first start"); a.model.start() if a.model.state != "ready" else None; wait(a, "button pressed"); a = app(); wait(a, "second start")
    if case == "damaged": print("   damaged original untouched:", os.path.isfile(d + "/model.safetensors"))
