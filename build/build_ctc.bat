@echo off
setlocal
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set VS=%%i
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0..\src"
cl /nologo /O2 /MT /LD ctc.c /Fe:ctc.dll /Fo:"%TEMP%\ctc.obj" /link /IMPLIB:"%TEMP%\ctc.lib"
