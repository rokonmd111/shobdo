@echo off
rem Builds release\Shobdo-Setup-<version>.exe. Needs: .venv (Python 3.12), Visual Studio C++ tools, Inno Setup 6.
cd /d "%~dp0.."
if not exist redist\MicrosoftEdgeWebview2Setup.exe (
  mkdir redist 2>nul
  curl -fL -o redist\MicrosoftEdgeWebview2Setup.exe "https://go.microsoft.com/fwlink/p/?LinkId=2124703" || exit /b 1
)
call build\build_ctc.bat || exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --log-level ERROR --distpath out --workpath "%TEMP%\shobdo-build" build\shobdo.spec || exit /b 1
copy /y build\licenses.txt out\Shobdo\ >nul
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" /Q build\shobdo.iss
