<p align="center">
  <img src="docs/banner.png" alt="Shobdo: word-by-word Bangla subtitles from a voice and its script" width="100%">
</p>

<p align="center">
  <a href="https://github.com/rokonmd111/shobdo/releases/latest"><img src="https://img.shields.io/github/v/release/rokonmd111/shobdo?label=download&color=f0a32a" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-3a3c44" alt="Windows 10 and 11">
  <a href="#license"><img src="https://img.shields.io/badge/app-MIT-3a3c44" alt="App license: MIT"></a>
  <a href="#license"><img src="https://img.shields.io/badge/speech%20model-non--commercial-b4442e" alt="Speech model license: non-commercial use only"></a>
</p>

<p align="center">
  <a href="#download-and-install"><b>Download</b></a> ·
  <a href="#how-to-use">How to use</a> ·
  <a href="#বাংলায়">বাংলায়</a> ·
  <a href="#license"><b>License</b></a> ·
  <a href="#build-it-yourself">Build it yourself</a>
</p>

Shobdo (শব্দ, "word") is a free Windows app for video editors. Give it a Bangla voice recording and the script that was read. It finds when every word starts and ends, and saves an SRT file with **one word in each subtitle**.

It does not guess the words. It uses your script, so the spelling in the subtitles is exactly yours.

<p align="center">
  <img src="docs/demo.gif" alt="Each word lights up on the waveform at the moment it is spoken" width="100%">
</p>

## Download and install

1. Download **`Shobdo-Setup-1.0.2.exe`** from the [latest release](https://github.com/rokonmd111/shobdo/releases/latest) and run it.
2. Open Shobdo, go to **Settings** and click **Download model**. This is one download of 1.26 GB. Shobdo then checks it and sets everything up by itself.
3. When Settings says **Ready**, you can start. From then on Shobdo works without internet.

If the model is already on your PC, Shobdo finds it and does not download it again.

**You need:** 64-bit Windows 10 (version 1809 or newer) or Windows 11, and about 2 GB of free space. A graphics card makes it faster, but is not required.

> [!NOTE]
> The installer is not signed, so Windows may show "Windows protected your PC". If you downloaded it from this page, click **More info**, then **Run anyway**. The SHA-256 of each installer is in its release notes, so you can check your file first.

## How to use

| 1. Choose the voice and the script | 2. Settings, only needed once |
| --- | --- |
| <img src="docs/home.png" alt="Home screen with a voice file and a script file chosen"> | <img src="docs/settings.png" alt="Settings screen with the speech model ready"> |

1. On **Home**, choose or drop the voice and the script.
2. Click **Make subtitles**. A 23-minute voice takes about 19 seconds on an RTX 5070 Ti. Without a graphics card it takes some minutes.
3. Listen and fix. Click a word to hear it, drag its edges to change the timing, or edit its text. Words where the voice and the script may differ are marked for you.
4. Click **Export SRT** and import the file into Premiere Pro, CapCut, DaVinci Resolve or any editor that reads SRT.

- **Voice files:** WAV, MP3, M4A, AAC, FLAC, OGG, OPUS, WMA, MP4, MKV, MOV, WEBM
- **Script files:** TXT or DOCX in Unicode Bangla (old Bijoy text must be converted first)

No files of your own yet? Try the ones in [`examples`](examples).

**Privacy:** your voice and script never leave your PC. Shobdo uses the internet only to download the speech model, and setup uses it to install Microsoft WebView2 if your PC does not have it.

## বাংলায়

Shobdo দিয়ে বাংলা ভয়েস আর তার স্ক্রিপ্ট থেকে প্রতিটি শব্দের আলাদা সাবটাইটেল (SRT) তৈরি করা যায়।

1. [এখান থেকে](https://github.com/rokonmd111/shobdo/releases/latest) `Shobdo-Setup-1.0.2.exe` ডাউনলোড করে ইনস্টল করুন।
2. অ্যাপ খুলে **Settings** থেকে **Download model** চাপুন। একবারই ১.২৬ GB ডাউনলোড হবে।
3. **Ready** দেখালে **Home**-এ গিয়ে ভয়েস আর স্ক্রিপ্ট দিন, তারপর **Make subtitles** চাপুন।
4. দরকার হলে শব্দের সময় ঠিক করে **Export SRT** চাপুন।

**লাইসেন্স:** অ্যাপটি ফ্রি ও ওপেন সোর্স (MIT)। কিন্তু স্পিচ মডেলটি শুধু **অবাণিজ্যিক** কাজে ব্যবহার করা যাবে (CC BY-NC 4.0)।

## License

> [!IMPORTANT]
> **The app is open source under the MIT License, but the speech model it needs is for non-commercial use only.**
> Do not use Shobdo with this model for commercial work.

| Part | License | Commercial use |
| --- | --- | --- |
| Shobdo source code | [MIT](LICENSE) | Yes |
| Speech model, downloaded inside the app: [MMS-300M forced aligner](https://huggingface.co/MahmoudAshraf/mms-300m-1130-forced-aligner) by Meta AI and Mahmoud Ashraf | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) | **No** |
| `src/mms_graph.onnx`, the model's network layout without its weights | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), like the model | **No** |
| Demo voice and script in `examples`, also seen in the pictures here, from [Google FLEURS](https://huggingface.co/datasets/google/fleurs) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Yes, with credit |
| [Hind Siliguri](https://github.com/itfoundry/hind-siliguri) font | [SIL OFL 1.1](src/ui/fonts/OFL.txt) | Yes |
| Libraries inside the installer, such as FFmpeg (LGPL), x264 and x265 (GPL), ONNX Runtime (MIT) and DirectML (Microsoft terms) | [Their own licenses](build/licenses.txt) | See each license |

The model is not in this repository or in the installer. Shobdo downloads it from Hugging Face when you ask it to.

This project uses the universal romanizer software 'uroman' written by Ulf Hermjakob, USC Information Sciences Institute (2015-2020).

## How it works

1. The script is split into words, and numbers are turned into the way they are spoken in Bangla.
2. [uroman](https://github.com/isi-nlp/uroman) writes the words in Latin letters, which the model understands.
3. The model listens to the voice and says how likely each letter is in every 20 ms of sound.
4. A CTC forced aligner, written in C, finds the best way to lay the whole script over the whole voice.
5. Quiet or unlikely places are marked, so you know which words to check.

The model runs through ONNX Runtime, on the graphics card (DirectML) or on the processor. Shobdo tests both during setup and picks the faster one.

## Build it yourself

You need Windows, Python 3.12, the Visual Studio C++ build tools and [Inno Setup 6](https://jrsoftware.org/isinfo.php) (installed for your user only, so it is in `%LOCALAPPDATA%\Programs`).

```bat
git clone https://github.com/rokonmd111/shobdo
cd shobdo
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-build.txt
build\build.bat
```

The installer appears in `release`. To run the app without building it, use `.venv\Scripts\python src\app.py`.

| Folder | What is in it |
| --- | --- |
| `src` | The app: `engine.py` (timing), `model.py` (model setup), `server.py` (app logic), `worker.py` (heavy work), `ctc.c` (aligner), `ui` (screens) |
| `build` | Scripts for the program, the installer and the license list |
| `tests` | Checks for the engine, the aligner, the app and the model setup |
| `examples` | A demo voice and script |

Found a problem or have an idea? [Open an issue](https://github.com/rokonmd111/shobdo/issues).
