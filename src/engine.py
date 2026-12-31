"""Turn a Bangla voice file and its script into word times.

decode -> listen (MMS network through ONNX Runtime) -> align (CTC forced alignment) -> word times
"""
import ctypes
import os
import re
import threading
import unicodedata
import zipfile
from xml.etree import ElementTree

import numpy as np

RATE = 16000
FRAME = 0.02  # seconds per network frame
WINDOW, EDGE = 30 * RATE, 2 * RATE
LETTERS = dict(zip("a i e n o u t s r m k l d g h y b p w c v j z f ' q x".split(), range(4, 31)))
STAR = 31  # matches anything; used only before the first and after the last word
GRAPH, WEIGHTS = "mms_graph.onnx", "model.safetensors"
AUDIO_TYPES = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".mp4", ".mkv", ".mov", ".webm")
SCRIPT_TYPES = (".txt", ".docx")


class Problem(Exception):
    """An error whose text is shown to the user as it is."""


# ---------------------------------------------------------------- script

NUM = """শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোলো সতেরো আঠারো উনিশ
বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আটাশ ঊনত্রিশ ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ ঊনচল্লিশ
চল্লিশ একচল্লিশ বিয়াল্লিশ তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ ঊনপঞ্চাশ পঞ্চাশ একান্ন বায়ান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন ঊনষাট
ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি ঊনসত্তর সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর ঊনআশি
আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি আটাশি ঊননব্বই নব্বই একানব্বই বিরানব্বই তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই""".split()


def say(n):
    """Number to spoken Bangla."""
    if n < 100:
        return NUM[n]
    if 1100 <= n < 2000:  # years: 1997 = উনিশশো সাতানব্বই
        return NUM[n // 100] + "শো" + (" " + NUM[n % 100] if n % 100 else "")
    for size, name in ((10**7, " কোটি"), (10**5, " লাখ"), (1000, " হাজার"), (100, "শো")):
        if n >= size:
            return say(n // size) + name + (" " + say(n % size) if n % size else "")


def spoken(word):
    """What the narrator says for a word that has digits in it. Only used for timing."""
    word = re.sub(r"(?<=\d),(?=\d)", "", word)
    word = re.sub(r"100\s*%|১০০\s*%", " হান্ড্রেড পার্সেন্ট ", word)
    word = re.sub(r"\d+", lambda m: " " + say(int(m.group()) % 10**12) + " ", word)
    return word.replace("%", " পার্সেন্ট ")


def read_script(path):
    try:
        raw = open(path, "rb").read()
    except OSError:
        raise Problem("The script file could not be opened. It may have been moved or deleted.")
    if path.lower().endswith(".docx"):
        try:
            root = ElementTree.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
        except (KeyError, zipfile.BadZipFile, ElementTree.ParseError):
            raise Problem("This Word file could not be read. Save the script as a .txt file and try again.")
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        text = "\n".join("".join(t.text or "" for t in p.iter(ns + "t")) for p in root.iter(ns + "p"))
    else:
        text = None
        for enc in ["utf-16"] if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ["utf-8-sig"]:
            try:
                text = raw.decode(enc)
            except UnicodeDecodeError:
                pass
        if text is None:
            raise Problem("The script is not saved as Unicode text. In Notepad choose Save as, then Encoding: UTF-8.")
    if not text.strip():
        raise Problem("The script file is empty.")
    bangla = len(re.findall(r"[\u0980-\u09ff]", text))
    letters = sum(c.isalpha() for c in text)
    if bangla < 0.3 * max(1, letters):
        raise Problem("The script is not in Unicode Bangla. If it was typed in Bijoy (SutonnyMJ), convert it to Unicode first.")
    return text


def plain(word):
    """Letters only, so that punctuation never becomes a sound."""
    word = unicodedata.normalize("NFKC", word).lower()
    return "".join(c if unicodedata.category(c)[0] in "LM" or c in "\u200c\u200d" else " " for c in word)


def tokenize(text):
    """Script text to (words, letter ids per word). A lone symbol joins the word before it."""
    from uroman import Uroman

    roman, words, tokens, seen = Uroman(), [], [], {}
    for w in text.split():
        if w not in seen:
            r = roman.romanize_string(plain(spoken(w)), lcode="ben").lower()
            seen[w] = [LETTERS[c] for c in r if c in LETTERS]
        if seen[w]:
            words.append(w)
            tokens.append(seen[w])
        elif words:
            words[-1] += " " + w
    if not words:
        raise Problem("No words were found in the script.")
    return words, tokens


# ---------------------------------------------------------------- audio


def decode(path):
    """Any audio or video file to 16 kHz mono float32."""
    import av

    try:
        with av.open(path) as box:
            if not box.streams.audio:
                raise Problem("This file has no sound in it.")
            pipe = av.AudioResampler(format="s16", layout="mono", rate=RATE)
            parts = []
            for frame in box.decode(box.streams.audio[0]):
                parts += [f.to_ndarray().reshape(-1) for f in pipe.resample(frame)]
            parts += [f.to_ndarray().reshape(-1) for f in pipe.resample(None)]
    except (av.FFmpegError, OSError):
        raise Problem("The voice file could not be read. Save it as WAV or MP3 and try again.")
    pcm = np.concatenate(parts) if parts else np.zeros(0, np.int16)
    if len(pcm) < RATE // 2:
        raise Problem("The voice file is too short.")
    if np.abs(pcm[:: 16].astype(np.int32)).max() < 30:
        raise Problem("The voice file is silent.")
    return pcm


# ---------------------------------------------------------------- network


def open_network(folder, device):
    import onnxruntime as ort

    ort.set_default_logger_severity(3)
    so = ort.SessionOptions()
    path = os.path.join(folder, GRAPH)
    if device == "gpu":
        so.enable_mem_pattern = False
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        opt = {"performance_preference": "high_performance", "device_filter": "gpu"}
        s = ort.InferenceSession(path, so, providers=[("DmlExecutionProvider", opt)])
        if s.get_providers()[0] != "DmlExecutionProvider":
            raise RuntimeError("no graphics card support")
        return s
    so.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)
    return ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])


def listen(net, pcm, step=lambda done, total: None):
    """Log probability of every letter for every 20 ms of sound."""
    total = -(-len(pcm) // WINDOW)
    wave = np.pad(pcm, (EDGE, EDGE + total * WINDOW - len(pcm))).astype(np.float32) / 32768
    out = []
    for i in range(total):
        step(i, total)
        r = net.run(None, {"wave": wave[None, i * WINDOW : (i + 1) * WINDOW + 2 * EDGE]})[0]
        out.append(r[0, EDGE // 320 : (EDGE + WINDOW) // 320].astype(np.float32))
    step(total, total)
    em = np.concatenate(out)[: len(pcm) // 320]
    if not np.isfinite(em).all():
        raise RuntimeError("the network gave bad numbers")
    return em


# ---------------------------------------------------------------- alignment


def viterbi(em, target, step=lambda f: None):
    """Best CTC path. Returns the first and last frame and the mean score of every target token."""
    T, L = len(em), len(target)
    tok = np.asarray(target, np.int32)
    if T < L + int((tok[1:] == tok[:-1]).sum()):
        raise Problem("The script is much longer than the voice. Check that the two files belong together.")
    em = np.ascontiguousarray(em, np.float32)
    first, last, total = np.zeros(L, np.int32), np.zeros(L, np.int32), np.zeros(L)
    lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ctc.dll"))
    done, ptr = ctypes.c_float(0), lambda a: a.ctypes.data_as(ctypes.c_void_p)
    width = 4096  # tokens followed around the best position; wider only if that fails
    while True:
        got = []
        run = threading.Thread(target=lambda: got.append(lib.ctc_path(
            ptr(em), T, em.shape[1], ptr(tok), L, width, ptr(first), ptr(last), ptr(total), ctypes.byref(done))))
        run.start()
        while run.is_alive():
            run.join(0.2)
            step(done.value)
        if got[0] == 0:
            return first, last, total / np.maximum(1, last - first)
        if got[0] == 2:
            raise Problem("There is not enough free memory for this voice file. Close other programs and try again.")
        if width >= L:
            return None
        width *= 4


def align(em, words, tokens, length, step=lambda f: None):
    """Word list with start, end and a flag for places where voice and script seem to differ."""
    target, owner = [STAR], [-1]
    for i, tok in enumerate(tokens):
        target += tok
        owner += [i] * len(tok)
    target.append(STAR)
    owner.append(-1)
    path = viterbi(em, target, step)
    if path is None:
        raise Problem("The script does not fit the voice. Check that the two files belong together.")
    first, last, score = path
    owner = np.array(owner)
    a = np.searchsorted(owner[1:-1], np.arange(len(words))) + 1
    z = np.append(a[1:], len(owner) - 1) - 1
    start, end = first[a] * FRAME, last[z] * FRAME
    frames = (last - first).astype(float)
    s = np.array([np.average(score[i : k + 1], weights=frames[i : k + 1]) for i, k in zip(a, z)])
    nxt = np.append(start[1:], length)
    stop = np.minimum(np.where(nxt - end <= 0.25, nxt, end + 0.08), length)
    low = np.array([s[max(0, i - 2) : i + 3].mean() for i in range(len(s))])
    flag = (low < -1.5) & (s < -1.0)
    return [
        {"w": w, "s": round(float(p), 3), "e": round(float(q), 3), "c": int(f)}
        for w, p, q, f in zip(words, start, stop, flag)
    ], float(s.mean())


# ---------------------------------------------------------------- output


def stamp(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def srt(words):
    return "".join(f"{i + 1}\n{stamp(w['s'])} --> {stamp(w['e'])}\n{w['w']}\n\n" for i, w in enumerate(words))


def peaks(pcm):
    """Lowest and highest sample of every 10 ms, as signed bytes, for the waveform."""
    n = -(-len(pcm) // 160)
    x = np.pad(pcm, (0, n * 160 - len(pcm))).reshape(n, 160)
    return (np.stack([x.min(1), x.max(1)], 1) >> 8).astype(np.int8).tobytes()
