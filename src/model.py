"""Getting the speech model onto this PC: download with resume, check, test run, ready."""
import glob
import hashlib
import os
import shutil
import ssl
import threading
import time
import urllib.error
import urllib.request

import engine

REPO = "MahmoudAshraf/mms-300m-1130-forced-aligner"
REVISION = "49402e9577b1158620820667c218cd494cc44486"
URL = os.environ.get("SHOBDO_MODEL_URL") or f"https://huggingface.co/{REPO}/resolve/{REVISION}/model.safetensors"
SIZE = 1261930388
SHA = "9aa5229a1af4d7714285cfa14bcaab6af2a39a9e810b475722b24975d5cb1dab"
HERE = os.path.dirname(os.path.abspath(__file__))


def on_this_pc():
    """Copies of the model that other programs, or an earlier Shobdo, already put on this PC."""
    home, env = os.path.expanduser("~"), os.environ
    hubs = [env.get("HF_HUB_CACHE"), env.get("HUGGINGFACE_HUB_CACHE")]
    hubs += [os.path.join(p, "hub") for p in (env.get("HF_HOME"), os.path.join(env["XDG_CACHE_HOME"], "huggingface") if env.get("XDG_CACHE_HOME") else None) if p]
    hubs.append(os.path.join(home, ".cache", "huggingface", "hub"))
    looks = [os.path.join(glob.escape(h), "models--" + REPO.replace("/", "--"), "snapshots", "*", engine.WEIGHTS) for h in hubs if h]
    if env.get("LOCALAPPDATA"):
        looks.append(os.path.join(glob.escape(env["LOCALAPPDATA"]), "Shobdo", "model", engine.WEIGHTS))
    looks += [os.path.join(glob.escape(home), d, "*.safetensors") for d in ("Downloads", "Desktop")]
    out = []
    for path in (p for look in looks for p in glob.glob(look)):
        try:
            path = os.path.realpath(path)
            if os.path.getsize(path) == SIZE and path not in out:
                out.append(path)
        except OSError:
            pass
    return out


class Model:
    """state: missing, download, paused, check, copy, test, ready"""

    def __init__(self, settings, run_test):
        self.settings, self.run_test = settings, run_test
        self.lock, self.stop = threading.Lock(), threading.Event()
        self.thread = None
        self.done, self.speed, self.error, self.state = 0, 0, "", "missing"
        self.found, self.local = [], False  # copies elsewhere on this PC; using one of them now
        self.look()

    @property
    def folder(self):
        return self.settings["model_folder"]

    @property
    def file(self):
        return os.path.join(self.folder, engine.WEIGHTS)

    def look(self):
        """Work out the state from what is on disk."""
        self.done, self.found = 0, []
        if os.path.isfile(self.file) and os.path.getsize(self.file) == SIZE:
            if self.settings["model_checked"] == self.file:
                self.place_graph()
                self.state, self.done = "ready", SIZE
            else:
                self.begin(self.finish)
            return
        self.state = "missing"
        if os.path.isfile(self.file + ".part"):
            self.state, self.done = "paused", os.path.getsize(self.file + ".part")
        self.found = on_this_pc()
        if self.found and self.settings["auto_find"]:
            self.begin(self.reuse)

    def info(self):
        return dict(state=self.state, done=self.done, size=SIZE, speed=self.speed, error=self.error, folder=self.folder, found=bool(self.found), local=self.local)

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def begin(self, job, *args):
        with self.lock:
            if self.busy():
                return
            self.stop.clear()
            self.error = ""
            self.thread = threading.Thread(target=self.guard, args=(job, *args), daemon=True)
            self.thread.start()

    def guard(self, job, *args):
        try:
            job(*args)
        except engine.Problem as e:
            self.error = str(e)
        except OSError as e:
            full = getattr(e, "winerror", 0) in (39, 112)
            self.error = "The disk is full. Free some space, or choose another folder." if full else f"The model folder cannot be used: {e.strerror or e}"
        except Exception as e:
            self.error = f"Setup stopped: {e}"
        self.speed, self.local = 0, False
        if self.state != "ready":
            part = self.file + ".part"
            self.done = os.path.getsize(part) if os.path.isfile(part) else 0
            self.state = "paused" if self.done else "missing"

    # ---- steps

    def reuse(self):
        """Use a copy that is already on this PC. True when that worked."""
        for src in self.found:
            self.local = True
            try:
                self.copy_in(src)
                return True
            except (engine.Problem, OSError):  # damaged or not readable: try the next one
                if self.stop.is_set():
                    return True
        self.local, self.found = False, []
        self.state = "missing"
        return False

    def get(self):
        """Download only when there is no good copy on this PC."""
        self.found = on_this_pc()
        if not self.reuse():
            self.download()

    def room(self, need):
        os.makedirs(self.folder, exist_ok=True)
        if shutil.disk_usage(self.folder).free < need + 200_000_000:
            raise engine.Problem("There is not enough free space. The model needs about 1.5 GB. Free some space, or choose another folder.")

    def download(self):
        part = self.file + ".part"
        self.done = os.path.getsize(part) if os.path.isfile(part) else 0
        self.state = "download"
        self.room(SIZE - self.done)
        fails = 0
        while self.done < SIZE:
            before = self.done
            try:
                self.fetch(part)
            except urllib.error.HTTPError as e:
                if e.code == 416:
                    os.remove(part)
                    self.done = 0
                elif e.code in (401, 403, 404, 410):
                    raise engine.Problem(f"The download page refused the request (code {e.code}). Try again later, or use a model file from another PC.")
            except (urllib.error.URLError, ssl.SSLError, TimeoutError, ConnectionError):
                pass
            except OSError as e:
                if getattr(e, "winerror", 0) in (39, 112) or e.errno == 28:
                    raise
            if self.stop.is_set():
                return
            if self.done >= SIZE:
                break
            fails = 0 if self.done > before else fails + 1
            if fails >= 5:
                raise engine.Problem("The internet connection stopped. What you have so far is kept. Press Resume when you are back online."
                                     if self.done else "The download could not start. Check your internet connection and try again.")
            self.speed = 0
            self.stop.wait(min(2**fails, 10))
            if self.stop.is_set():
                return
        os.replace(part, self.file)
        self.finish()

    def fetch(self, part):
        req = urllib.request.Request(URL, headers={"User-Agent": "Shobdo", "Range": f"bytes={self.done}-"})
        with urllib.request.urlopen(req, timeout=30) as r:
            if r.status != 206 and self.done:  # server sent the whole file again
                self.done = 0
            with open(part, "ab" if self.done else "wb") as f:
                mark, at = self.done, time.time()
                while not self.stop.is_set() and self.done < SIZE:
                    data = r.read(262144)
                    if not data:
                        return
                    f.write(data)
                    self.done += len(data)
                    gap = time.time() - at
                    if gap > 1:
                        now = (self.done - mark) / gap
                        self.speed = now if not self.speed else 0.7 * self.speed + 0.3 * now
                        mark, at = self.done, time.time()

    def finish(self, test=True):
        """Check the file, add the network graph, try it out."""
        self.state, self.speed, self.done = "check", 0, 0
        h = hashlib.sha256()
        with open(self.file, "rb") as f:
            while data := f.read(4 << 20):
                if self.stop.is_set():
                    raise engine.Problem("Setup was stopped before the model was checked.")
                h.update(data)
                self.done += len(data)
        if h.hexdigest() != SHA:
            os.remove(self.file)
            raise engine.Problem("The model file was damaged and has been removed. Please download it again.")
        self.place_graph()
        if test:
            self.state = "test"
            self.settings.update(self.run_test(self.folder))
        if os.path.isfile(self.file + ".part"):
            os.remove(self.file + ".part")
        self.settings.update(model_checked=self.file, auto_find=True)
        self.settings.save()
        self.state, self.done, self.found = "ready", SIZE, []

    def place_graph(self):
        src, dst = os.path.join(HERE, engine.GRAPH), os.path.join(self.folder, engine.GRAPH)
        if not os.path.isfile(dst) or open(src, "rb").read() != open(dst, "rb").read():
            shutil.copyfile(src, dst)

    def copy_in(self, src, move=False):
        """Bring in a model file that is already on a disk."""
        if os.path.getsize(src) != SIZE:
            raise engine.Problem("That is not the right model file. It should be model.safetensors, 1.26 GB.")
        self.state, self.done = "copy", 0
        if os.path.normcase(os.path.abspath(src)) != os.path.normcase(os.path.abspath(self.file)):
            tmp = self.file + ".copy"
            os.makedirs(self.folder, exist_ok=True)
            if os.path.isfile(tmp):
                os.remove(tmp)
            try:
                try:
                    os.link(os.path.realpath(src), tmp)  # same drive: shares the file, needs no extra space
                except OSError:
                    self.room(SIZE)
                    with open(src, "rb") as a, open(tmp, "wb") as b:
                        while data := a.read(4 << 20):
                            if self.stop.is_set():
                                raise engine.Problem("Copying was stopped.")
                            b.write(data)
                            self.done += len(data)
                os.replace(tmp, self.file)
            finally:
                if os.path.isfile(tmp):
                    os.remove(tmp)
            if move:
                self.wipe(os.path.dirname(src))
        self.finish(test=not move)  # this PC was tested before the move

    # ---- buttons

    def start(self):
        self.begin(self.get)

    def pause(self):
        self.stop.set()

    def use_file(self, src):
        self.begin(self.copy_in, src)

    def set_folder(self, folder):
        """Use another folder. A model that is already here moves along."""
        if self.busy():
            raise engine.Problem("Wait until the model setup is finished, or pause it first.")
        old = self.folder
        if os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(old)):
            return
        try:
            os.makedirs(folder, exist_ok=True)
            probe = os.path.join(folder, ".shobdo-test")
            open(probe, "w").close()
            os.remove(probe)
        except OSError:
            raise engine.Problem("Shobdo cannot write in that folder. Choose another one.")
        had = self.state == "ready"
        self.settings["model_folder"] = folder
        self.settings.save()
        self.error = ""
        if had and not os.path.isfile(self.file):
            self.begin(self.copy_in, os.path.join(old, engine.WEIGHTS), True)
        else:
            self.look()

    @staticmethod
    def wipe(folder):
        for name in (engine.WEIGHTS, engine.WEIGHTS + ".part", engine.GRAPH):
            p = os.path.join(folder, name)
            if os.path.isfile(p):
                os.remove(p)

    def delete(self):
        self.stop.set()
        if self.thread:
            self.thread.join(35)
        if self.busy():
            raise engine.Problem("The model is still in use. Try again in a moment.")
        self.wipe(self.folder)
        self.settings.update(model_checked="", auto_find=False)  # do not bring it back unasked
        self.settings.save()
        self.error = ""
        self.look()
