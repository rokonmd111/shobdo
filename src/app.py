"""Shobdo: word-by-word Bangla subtitles from a voice file and its script."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TITLE = "Shobdo"


def show_running():
    """If Shobdo is already open, bring it to the front."""
    import ctypes

    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    show_running.mutex = k.CreateMutexW(None, False, "Local\\ShobdoSubtitleApp")
    if ctypes.get_last_error() != 183:
        return False
    w = u.FindWindowW(None, TITLE)
    if w:
        u.ShowWindow(w, 9)
        u.SetForegroundWindow(w)
    return bool(w)


def message(text):
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        import worker

        return worker.main(sys.argv[2])

    import server

    if len(sys.argv) >= 2 and sys.argv[1] == "--serve":  # for development, in a normal browser
        import time

        print(server.serve(server.App(), int(sys.argv[2]), "dev"), flush=True)
        while True:
            time.sleep(60)

    if show_running():
        return
    import webview
    from webview.dom import DOMEventHandler

    app = server.App()
    url = server.serve(app)
    win = webview.create_window(TITLE, url, width=1240, height=780, min_size=(940, 620), background_color="#17181B")
    app.window = win

    def dropped(e):
        files = e.get("dataTransfer", {}).get("files", [])
        app.dropped += [f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")]

    def ready():
        win.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, False, debounce=500)
        win.dom.document.events.drop += DOMEventHandler(dropped, True, False)

    win.events.loaded += ready
    win.events.closed += app.cancel
    try:
        webview.start(gui="edgechromium", private_mode=False, storage_path=os.path.join(server.DATA, "window"))
    except Exception as e:
        message(f"Shobdo could not open its window. Install Microsoft Edge WebView2 Runtime and try again.\n\n{e}")
    app.cancel()
    app.model.pause()


if __name__ == "__main__":
    main()
