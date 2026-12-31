"""Heavy work in its own process: a graphics driver crash or low memory never takes the app down.

shobdo.exe --worker <job.json>. Progress goes to <log> as one JSON object per line.
"""
import json
import os
import time
import wave

import numpy as np

import engine


class Log:
    def __init__(self, path):
        self.path, self.last = path, (None, 0)

    def __call__(self, **data):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")

    def step(self, stage, part):
        """At most five lines a second."""
        now = time.time()
        if stage != self.last[0] or now - self.last[1] > 0.2:
            self.last = (stage, now)
            self(stage=stage, part=round(float(part), 4))


def make(job, log):
    """Voice and script to words.json, audio.wav and peaks.bin in the project folder."""
    out = job["project"]
    log.step("read", 0)
    words, tokens = engine.tokenize(engine.read_script(job["script"]))
    log.step("read", 0.5)
    pcm = engine.decode(job["audio"])
    with wave.open(os.path.join(out, "audio.wav"), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(engine.RATE)
        f.writeframes(pcm.tobytes())
    with open(os.path.join(out, "peaks.bin"), "wb") as f:
        f.write(engine.peaks(pcm))
    device = job["device"]
    while True:
        try:
            log.step("load", 0)
            net = engine.open_network(job["model"], device)
            em = engine.listen(net, pcm, lambda i, n: log.step("listen", i / n))
            break
        except engine.Problem:
            raise
        except Exception as e:
            if device == "cpu":
                raise
            log(note=f"graphics card failed: {e}"[:300])
            device = "cpu"
    del net
    length = len(pcm) / engine.RATE
    result, mean = engine.align(em, words, tokens, length, lambda f: log.step("align", f))
    with open(os.path.join(out, "words.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    log(done=True, length=length, count=len(result), mean=mean, device=device, fits=mean > -1.2)


def test(job, log):
    """Which is faster here, and does it give right numbers? Compares graphics card and processor."""
    rng = np.random.default_rng(0)
    t = np.arange(engine.RATE * 4) / engine.RATE
    pcm = np.sin(2 * np.pi * 140 * t) * (np.sin(2 * np.pi * 3 * t) > 0) + 0.05 * rng.standard_normal(len(t))
    wave = (pcm * 0.27).astype(np.float32)[None]
    got = {}
    for n, dev in enumerate(("cpu", "gpu")):
        log.step("test", n / 2)
        try:
            net = engine.open_network(job["model"], dev)
            em = net.run(None, {"wave": wave})[0]
            t0 = time.time()
            net.run(None, {"wave": wave})
            got[dev] = (time.time() - t0, em)
            del net
        except Exception as e:
            log(note=f"{dev} failed: {e}"[:300])
    if "cpu" not in got:
        raise engine.Problem("The speech model does not run on this PC. Delete it and download it again.")
    ok = "gpu" in got and np.isfinite(got["gpu"][1]).all() and np.abs(np.exp(got["gpu"][1]) - np.exp(got["cpu"][1])).max() < 0.05
    best = "gpu" if ok and got["gpu"][0] < got["cpu"][0] else "cpu"
    log(done=True, device=best, gpu_ok=bool(ok), seconds={k: round(v[0], 3) for k, v in got.items()})


def main(path):
    with open(path, encoding="utf-8") as f:
        job = json.load(f)
    log = Log(job["log"])
    try:
        {"make": make, "test": test}[job["kind"]](job, log)
    except engine.Problem as e:
        log(error=str(e))
    except MemoryError:
        log(error="There is not enough free memory. Close other programs and try again.")
    except Exception as e:
        log(error="Something went wrong while making the subtitles.", detail=f"{type(e).__name__}: {e}"[:500])
