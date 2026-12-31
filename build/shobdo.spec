import os
from PyInstaller.utils.hooks import collect_data_files
root = os.path.dirname(SPECPATH)
src = os.path.join(root, "src")
a = Analysis([os.path.join(src, "app.py")], pathex=[src],
    binaries=[(os.path.join(src, "ctc.dll"), ".")],
    datas=[(os.path.join(src, "ui"), "ui"), (os.path.join(src, "mms_graph.onnx"), ".")] + collect_data_files("uroman", excludes=["mini-test/**"]),
    hiddenimports=["worker", "server", "model", "engine", "webview.platforms.edgechromium", "webview.platforms.winforms"],
    excludes=["onnx", "sympy", "mpmath", "PIL", "ml_dtypes", "tkinter", "matplotlib", "setuptools", "pip", "webview.platforms.qt", "webview.platforms.gtk", "webview.platforms.cocoa", "webview.platforms.cef", "PyQt5", "PyQt6", "PySide6"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Shobdo", console=False, upx=False,
    icon=os.path.join(SPECPATH, "shobdo.ico"), version=os.path.join(SPECPATH, "version.txt"))
COLLECT(exe, a.binaries, a.datas, upx=False, name="Shobdo")
