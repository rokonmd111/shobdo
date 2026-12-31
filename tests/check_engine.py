"""Engine against the reference: python check_engine.py <scratch> <gpu|cpu> <voice> <script> <reference.srt>"""
import re, sys, time, tracemalloc, numpy as np
sys.path.insert(0, sys.path[0] + "/../src")
import engine as g
d, dev, voice, script, ref = sys.argv[1:6]
t0 = time.time()
def lap(name):
    global t0; print(f"{name}: {time.time()-t0:.1f}s"); t0 = time.time()
words, tokens = g.tokenize(g.read_script(script)); lap(f"script, {len(words)} words, {sum(map(len,tokens))} letters")
pcm = g.decode(voice); lap(f"decode, {len(pcm)/g.RATE:.2f}s of sound")
if dev == "ref": em = np.load(d + "/em.npy")[:, :31]
else:
    net = g.open_network(d + "/model", dev); lap("open network"); em = g.listen(net, pcm); lap("listen"); np.save(d + "/em_app.npy", em)
res, mean = g.align(em, words, tokens, len(pcm) / g.RATE); lap(f"align, mean score {mean:.3f}")
b = [x.split("\n") for x in open(ref, encoding="utf-8").read().strip().split("\n\n")]
sec = lambda s: sum(int(x) * y for x, y in zip(re.split("[:,]", s), (3600, 60, 1, .001)))
r = np.array([[sec(y) for y in x[1].split(" --> ")] for x in b]); a = np.array([[w["s"], w["e"]] for w in res])
print("words same", [x[2] for x in b] == [w["w"] for w in res], "count", len(b), len(res))
if len(r) == len(a):
    x = abs(r - a); print("start diff: max", x[:, 0].max().round(3), "over 0.021s:", int((x[:, 0] > .021).sum()), "| end diff over 0.021s:", int((x[:, 1] > .021).sum()))
print("overlaps", int((a[1:, 0] < a[:-1, 1] - 1e-6).sum()), "flagged", sum(w["c"] for w in res), [(g.stamp(w["s"])[3:8], w["w"]) for w in res if w["c"]][:12])
