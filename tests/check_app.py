"""Whole app logic with tricky files, without a window. python check_app.py <data folder with a ready model> <folder with test files>"""
import os, sys, time, json, shutil
os.environ["SHOBDO_DATA"], x = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import server, engine
a = server.App(); t0 = time.time()
while a.model.state != "ready" and time.time() - t0 < 60: time.sleep(.2)
print("model", a.model.state)
f = lambda n: os.path.join(x, n)
def go(audio, script, cancel=0, **s):
    a.settings.update(run_on="auto", **{}); a.settings.update(s); t = time.time()
    try: j = a.start(f(audio), f(script))
    except engine.Problem as e: print(f"{audio} + {script}: REFUSED {e}"); return
    while j["state"] == "run":
        if cancel and time.time() - t > cancel: a.cancel(); break
        time.sleep(.05)
    if cancel: a.proc.wait(); time.sleep(.6); print(f"cancel: {j['state']}, folder left: {os.path.exists(a.folder(j['id']))}"); return
    print(f"{audio} + {script}: {j['state']} {time.time()-t:.1f}s on {j['device']} {j['error']} {j['detail']}")
    return j["id"] if j["state"] == "done" else None
base = go("short.mp3", "short.txt"); W = a.words(base)
for v, s in (("ছোট ভয়েস.m4a", "স্ক্রিপ্ট.docx"), ("short.mp3", "utf16.txt")):
    w = a.words(go(v, s)); print("  same words", [k["w"] for k in w] == [k["w"] for k in W], "max start diff", round(max(abs(p["s"] - q["s"]) for p, q in zip(w, W)), 3))
c = a.words(go("short.mp3", "short.txt", run_on="cpu")); print("  cpu vs gpu max start diff", round(max(abs(p["s"] - q["s"]) for p, q in zip(c, W)), 3))
o = go("short.mp3", "other.txt"); print("  wrong script noticed:", o and not a.project(o)["fits"], "flags", o and sum(k["c"] for k in a.words(o)), "| right one fits:", a.project(base)["fits"])
for v, s in (("nosound.mp4", "short.txt"), ("silent.wav", "short.txt"), ("short.txt", "short.txt"), ("short.mp3", "bijoy.txt"), ("short.mp3", "ansi.txt"), ("short.mp3", "empty.txt"), ("gone.mp3", "short.txt")): go(v, s)
shutil.copy(f("../t/bangla script.txt"), f("long.txt")); go("short.mp3", "long.txt"); go("short.mp3", "short.txt", cancel=1.5)
p1 = a.export(base); p2 = a.export(base); print("export", os.path.basename(p1), "again same file", p1 == p2)
open(p1, "a").write("x"); p3 = a.export(base); print("after someone changed it:", os.path.basename(p3))
w = a.words(base); w[3]["w"] = "নতুন"; del w[5]; a.save_words(base, w); print("edited", a.words(base)[3]["w"], len(W), "->", a.project(base)["count"])
for bad in ([dict(w="a", s=1, e=.5, c=0)], [dict(w=" ", s=0, e=1, c=0)], []):
    try: a.save_words(base, bad); print("BAD SAVED")
    except engine.Problem as e: print("refused:", e)
os.remove(p1), os.remove(p3)
for p in a.projects():
    if p["name"] in ("short", "ছোট ভয়েস"): a.call("remove", {"id": p["id"]})
print("projects left", [p["name"] for p in a.projects()])
