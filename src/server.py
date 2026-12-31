"""The app's logic behind a small web server that only this PC, and only this app window, can reach."""
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

import engine
from model import Model

VERSION = "1.0.2"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("SHOBDO_DATA") or os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Shobdo")
DATA = os.path.normpath(DATA)
PROJECTS = os.path.join(DATA, "projects")


def worker_command(path):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--worker", path]
    return [sys.executable, os.path.join(HERE, "app.py"), "--worker", path]


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


class Settings(dict):
    def __init__(self):
        self.path = os.path.join(DATA, "settings.json")
        super().__init__(
            model_folder=os.path.join(DATA, "model"), model_checked="", auto_find=True, run_on="auto", device="cpu", gpu_ok=False,
            last_folder="", srt_folder="",  # srt_folder empty: next to the voice file
        )
        self.update(read_json(self.path, {}))

    def save(self):
        write_json(self.path, dict(self))


def gpu_name():
    """Name of the graphics card with the most memory."""
    import winreg

    best, root = (0, ""), r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for i in range(16):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{root}\\{i:04}") as k:
                name = winreg.QueryValueEx(k, "DriverDesc")[0]
                try:
                    size = int(winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0])
                except (OSError, TypeError, ValueError):
                    size = 1
                best = max(best, (size, name))
        except OSError:
            continue
    return best[1]


class App:
    def __init__(self):
        os.makedirs(PROJECTS, exist_ok=True)
        self.settings = Settings()
        self.window = None  # set by app.py
        self.dropped = []  # files dropped on the window
        self.job = None
        self.proc = None
        self.lock = threading.Lock()
        self.gpu = gpu_name()
        self.clean()
        self.model = Model(self.settings, self.run_test)

    def clean(self):
        """Remove projects that never finished."""
        for name in os.listdir(PROJECTS):
            if not os.path.isfile(os.path.join(PROJECTS, name, "project.json")):
                shutil.rmtree(os.path.join(PROJECTS, name), ignore_errors=True)

    # ---- worker

    def work(self, job, folder, on_line=lambda d: None):
        """Run a job in its own process and return its last line."""
        job["log"] = os.path.join(folder, "log.jsonl")
        path = os.path.join(folder, "job.json")
        if os.path.isfile(job["log"]):
            os.remove(job["log"])
        write_json(path, job)
        proc = subprocess.Popen(worker_command(path), creationflags=subprocess.CREATE_NO_WINDOW,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.proc = proc
        last, at, rest = {}, 0, ""
        while True:
            ended = proc.poll() is not None
            if os.path.isfile(job["log"]):
                with open(job["log"], encoding="utf-8") as f:
                    f.seek(at)
                    rest += f.read()
                    at = f.tell()
                *lines, rest = rest.split("\n")
                for line in lines:
                    d = json.loads(line)
                    if "note" not in d:
                        last = d
                        on_line(d)
            if ended:
                break
            time.sleep(0.15)
        if "done" not in last and "error" not in last:
            last = {"crash": True, "code": proc.returncode}
        return last

    def run_test(self, folder):
        tmp = os.path.join(DATA, "test")
        os.makedirs(tmp, exist_ok=True)
        r = self.work({"kind": "test", "model": folder}, tmp)
        if "error" in r:
            raise engine.Problem(r["error"])
        # A crash here is almost always the graphics driver: the processor still works.
        return {"device": r.get("device", "cpu"), "gpu_ok": r.get("gpu_ok", False)}

    def device(self):
        on = self.settings["run_on"]
        return self.settings["device"] if on == "auto" else on

    # ---- making subtitles

    def start(self, audio, script):
        if self.model.state != "ready":
            raise engine.Problem("Download the speech model first. You find it in Settings.")
        for p in (audio, script):
            if not os.path.isfile(p):
                raise engine.Problem(f"This file is no longer there: {os.path.basename(p)}")
        with self.lock:
            if self.job and self.job["state"] == "run":
                raise engine.Problem("Subtitles are already being made.")
            pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
            self.job = dict(id=pid, state="run", stage="read", part=0, error="", detail="", name=os.path.basename(audio), device=self.device())
        threading.Thread(target=self.run, args=(self.job, audio, script), daemon=True).start()
        return self.job

    def run(self, job, audio, script):
        folder = os.path.join(PROJECTS, job["id"])
        ok = False
        try:
            os.makedirs(folder)
            task = dict(kind="make", project=folder, audio=audio, script=script, model=self.model.folder, device=job["device"])
            line = lambda d: job.update({k: d[k] for k in ("stage", "part") if k in d})
            r = self.work(task, folder, line)
            if "crash" in r and task["device"] == "gpu" and job["state"] == "run":
                task["device"] = job["device"] = "cpu"
                r = self.work(task, folder, line)
            if job["state"] == "cancel":
                return
            if "done" in r:
                write_json(os.path.join(folder, "project.json"), dict(
                    id=job["id"], name=os.path.splitext(os.path.basename(audio))[0], audio=audio, script=script, made=time.time(),
                    length=r["length"], count=r["count"], fits=r["fits"], export="", export_size=0, export_time=0))
                for name in ("log.jsonl", "job.json"):
                    os.remove(os.path.join(folder, name))
                ok = True
                job["state"] = "done"
            else:
                job.update(error=r.get("error", "The app ran out of memory or was stopped by Windows. Close other programs and try again."),
                           detail=r.get("detail", ""), state="error")
        except Exception as e:
            job.update(state="error", error="The subtitles could not be saved on this PC.", detail=str(e))
        finally:
            if not ok:
                shutil.rmtree(folder, ignore_errors=True)

    def cancel(self):
        if self.job and self.job["state"] == "run":
            self.job["state"] = "cancel"
            if self.proc and self.proc.poll() is None:
                self.proc.kill()

    # ---- projects

    def folder(self, pid):
        if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}", pid):
            raise engine.Problem("Unknown project.")
        return os.path.join(PROJECTS, pid)

    def project(self, pid):
        p = read_json(os.path.join(self.folder(pid), "project.json"))
        if p is None:
            raise engine.Problem("This project is no longer on this PC.")
        return p

    def projects(self):
        out = []
        for name in sorted(os.listdir(PROJECTS), reverse=True):
            p = read_json(os.path.join(PROJECTS, name, "project.json"))
            if p:
                files = os.scandir(os.path.join(PROJECTS, name))
                out.append(dict(id=p["id"], name=p["name"], made=p["made"], length=p["length"], count=p["count"], size=sum(f.stat().st_size for f in files)))
        return out

    def words(self, pid):
        return read_json(os.path.join(self.folder(pid), "words.json"), [])

    def save_words(self, pid, words):
        p, new, last = self.project(pid), [], 0.0
        for x in words:
            w, s, e = " ".join(str(x["w"]).split()), round(float(x["s"]), 3), round(float(x["e"]), 3)
            if not w:
                raise engine.Problem("A word is empty.")
            if not (last - 0.002 <= s < e <= p["length"] + 0.01):
                raise engine.Problem("The timing could not be saved, because two words overlap.")
            new.append(dict(w=w, s=s, e=e, c=int(bool(x["c"]))))
            last = e
        if not new:
            raise engine.Problem("There are no words to save.")
        write_json(os.path.join(self.folder(pid), "words.json"), new)
        p["count"] = len(new)
        write_json(os.path.join(self.folder(pid), "project.json"), p)

    def export(self, pid):
        p = self.project(pid)
        folder = self.settings["srt_folder"] or os.path.dirname(p["audio"])
        if not os.path.isdir(folder):
            raise engine.Problem("The folder for subtitles is not there. Choose another one in Settings.")
        path = os.path.join(folder, p["name"] + ".srt")
        old = p["export"]
        # Replace only a file that this project wrote and nobody has changed since.
        if old and os.path.isfile(old) and os.path.dirname(old) == os.path.normpath(folder) and (os.path.getsize(old), os.path.getmtime(old)) == (p["export_size"], p["export_time"]):
            path = old
        else:
            n = 2
            while os.path.exists(path):
                path = os.path.join(folder, f"{p['name']} ({n}).srt")
                n += 1
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(engine.srt(self.words(pid)))
        except OSError:
            raise engine.Problem("The SRT could not be saved in that folder. Choose another one in Settings.")
        path = os.path.normpath(path)
        p.update(export=path, export_size=os.path.getsize(path), export_time=os.path.getmtime(path))
        write_json(os.path.join(self.folder(pid), "project.json"), p)
        return path

    # ---- windows dialogs

    def pick(self, kind):
        if not self.window:  # development in a normal browser
            return os.environ.get("SHOBDO_PICK_" + kind.upper(), "")
        import webview

        start = self.settings["last_folder"]
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        star = lambda types: ";".join("*" + t for t in types)
        if kind == "folder":
            r = self.window.create_file_dialog(webview.FileDialog.FOLDER, directory=start)
        else:
            types = {"audio": f"Voice files ({star(engine.AUDIO_TYPES)})", "script": f"Script files ({star(engine.SCRIPT_TYPES)})",
                     "model": "Speech model (*.safetensors)"}[kind]
            r = self.window.create_file_dialog(webview.FileDialog.OPEN, directory=start, file_types=(types, "All files (*.*)"))
        path = (r if isinstance(r, str) else r[0]) if r else ""
        if path and kind in ("audio", "script"):
            self.settings["last_folder"] = os.path.dirname(path)
            self.settings.save()
        return path

    def state(self):
        s = self.settings
        return dict(version=VERSION, model=self.model.info(), gpu=self.gpu, gpu_ok=s["gpu_ok"], run_on=s["run_on"], device=self.device(),
                    srt_folder=s["srt_folder"], job=self.job, dropped=self.take_dropped())

    def take_dropped(self):
        d, self.dropped = self.dropped, []
        return d

    # ---- requests from the window

    def call(self, name, a):
        if name == "state":
            return self.state()
        if name == "pick":
            return dict(path=self.pick(a["kind"]))
        if name == "start":
            return self.start(a["audio"], a["script"])
        if name == "cancel":
            return self.cancel()
        if name == "projects":
            return self.projects()
        if name == "open":
            return dict(self.project(a["id"]), words=self.words(a["id"]))
        if name == "save":
            return self.save_words(a["id"], a["words"])
        if name == "export":
            return dict(path=self.export(a["id"]))
        if name == "remove":
            self.project(a["id"])
            return shutil.rmtree(self.folder(a["id"]), ignore_errors=True)
        if name == "reveal":
            p = self.project(a["id"])["export"]
            if p and os.path.isfile(p):
                subprocess.Popen(f'explorer /select,"{os.path.normpath(p)}"')
            return None
        if name == "settings":
            if a.get("run_on") in ("auto", "gpu", "cpu"):
                self.settings["run_on"] = a["run_on"]
            if "srt_folder" in a:
                self.settings["srt_folder"] = a["srt_folder"]
            self.settings.save()
            return self.state()
        if name == "model":
            m = self.model
            if self.job and self.job["state"] == "run" and a["do"] != "start":
                raise engine.Problem("Wait until the subtitles are finished.")
            {"start": m.start, "pause": m.pause, "delete": m.delete,
             "file": lambda: m.use_file(a["path"]), "folder": lambda: m.set_folder(a["path"])}[a["do"]]()
            time.sleep(0.05)
            return self.state()
        raise KeyError(name)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    app = token = None

    def log_message(self, *a):
        pass

    def send(self, code, body, kind="application/json", extra=()):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        """Every address starts with a secret that only our window knows."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        parts = urlsplit(self.path).path.split("/", 2)
        if host != "127.0.0.1" or len(parts) < 3 or not secrets.compare_digest(parts[1], self.token):
            self.send(404, b"")
            return None
        return unquote(parts[2])

    def do_GET(self):
        path = self.allowed()
        if path is None:
            return
        m = re.fullmatch(r"project/([\w-]+)/(audio\.wav|peaks\.bin)", path)
        try:
            if m:
                return self.file(os.path.join(self.app.folder(m[1]), m[2]))
        except engine.Problem:
            return self.send(404, b"")
        full = os.path.normpath(os.path.join(HERE, "ui", path or "index.html"))
        if not full.startswith(os.path.join(HERE, "ui") + os.sep) or not os.path.isfile(full):
            return self.send(404, b"")
        self.file(full)

    def file(self, path):
        if not os.path.isfile(path):
            return self.send(404, b"")
        size, kind = os.path.getsize(path), mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".js"):
            kind = "text/javascript"
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        a, z = (int(m[1]), min(int(m[2] or size - 1), size - 1)) if m else (0, size - 1)
        if a > z:
            return self.send(416, b"", extra=[("Content-Range", f"bytes */{size}")])
        with open(path, "rb") as f:
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(z - a + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            if m:
                self.send_header("Content-Range", f"bytes {a}-{z}/{size}")
            self.end_headers()
            f.seek(a)
            left = z - a + 1
            try:
                while left > 0:
                    data = f.read(min(262144, left))
                    if not data:
                        break
                    self.wfile.write(data)
                    left -= len(data)
            except ConnectionError:
                self.close_connection = True

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        path = self.allowed()
        if path is None:
            return
        try:
            r = self.app.call(path.removeprefix("api/"), json.loads(body or b"{}"))
            self.send(200, json.dumps(r, ensure_ascii=False).encode())
        except engine.Problem as e:
            self.send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode())
        except Exception as e:
            self.send(500, json.dumps({"error": "Something went wrong. Please try again.", "detail": f"{type(e).__name__}: {e}"}).encode())


def serve(app, port=0, token=None):
    Handler.app, Handler.token = app, token or secrets.token_urlsafe(24)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{httpd.server_port}/{Handler.token}/"
