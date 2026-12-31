"""Collect the license text of everything that ships inside the app."""
import glob, os, sys
site, out = sys.argv[1:3]
want = ["numpy", "onnxruntime_directml", "av", "pywebview", "uroman", "regex", "pythonnet", "clr_loader", "cffi", "pycparser", "bottle", "proxy_tools", "typing_extensions", "pyinstaller", "flatbuffers", "protobuf", "packaging"]
parts = ["""Shobdo uses the work of many people. Thank you.

SPEECH MODEL (downloaded by the user, not part of this installer)
MMS-300M forced aligner, https://huggingface.co/MahmoudAshraf/mms-300m-1130-forced-aligner
Creative Commons Attribution-NonCommercial 4.0, https://creativecommons.org/licenses/by-nc/4.0/

ROMANIZER
This project uses the universal romanizer software 'uroman' written by Ulf Hermjakob, USC Information Sciences Institute (2015-2020).

FFMPEG LIBRARIES (inside PyAV)
FFmpeg is licensed under the GNU LGPL version 3 or later, https://ffmpeg.org/legal.html
Source code and build scripts: https://github.com/PyAV-Org/pyav-ffmpeg
PyAV also brings the x264 and x265 libraries, licensed under the GNU GPL version 2 or later.
Source code: https://code.videolan.org/videolan/x264 and https://bitbucket.org/multicoreware/x265_git
The full GPL version 2, GPL version 3 and LGPL version 3 texts are further down in this file.

DIRECTML.DLL (inside ONNX Runtime) belongs to Microsoft and comes under Microsoft's own terms,
https://www.nuget.org/packages/Microsoft.AI.DirectML/1.15.4/license

MICROSOFT EDGE WEBVIEW2 is installed by Microsoft's own setup when it is missing.

PYTHON is licensed under the PSF License, https://docs.python.org/3/license.html
"""]
for w in want:
    for d in glob.glob(os.path.join(site, w + "-*.dist-info")):
        files = [f for f in glob.glob(d + "/**/*", recursive=True) if os.path.isfile(f) and any(k in os.path.basename(f).upper() for k in ("LICEN", "COPYING", "NOTICE"))]
        for f in files:
            parts.append("=" * 80 + f"\n{os.path.basename(d)[:-10]}: {os.path.basename(f)}\n" + "=" * 80 + "\n" + open(f, encoding="utf-8", errors="replace").read())
parts.append("=" * 80 + "\nGNU Lesser General Public License version 3\n" + "=" * 80 + "\n" + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lgpl-3.0.txt"), encoding="utf-8").read())
tp = os.path.join(site, "onnxruntime", "ThirdPartyNotices.txt")
if os.path.isfile(tp): parts.append("=" * 80 + "\nonnxruntime: third party notices\n" + "=" * 80 + "\n" + open(tp, encoding="utf-8", errors="replace").read())
parts.append("=" * 80 + "\nHind Siliguri font\n" + "=" * 80 + "\n" + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../src/ui/fonts/OFL.txt"), encoding="utf-8").read())
open(out, "w", encoding="utf-8").write("\n\n".join(parts))
