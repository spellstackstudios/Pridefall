@echo off
rem Builds "Maistro-Setup.exe" with the compiler that is part of Windows. No downloads.
setlocal
cd /d "%~dp0"
set "PY=..\AI.Me\.lite\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -B -X utf8 pack.py || exit /b 1
set "NET=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319"
"%NET%\csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 /win32manifest:app.manifest %* /out:"Maistro-Setup.exe" ^
 /resource:payload.zip,payload.zip /resource:catalog.json,catalog.json /resource:ui.xaml,ui.xaml ^
 /reference:"%NET%\WPF\PresentationCore.dll" /reference:"%NET%\WPF\PresentationFramework.dll" /reference:"%NET%\WPF\WindowsBase.dll" /reference:"%NET%\System.Xaml.dll" ^
 /reference:"%NET%\System.Web.Extensions.dll" /reference:"%NET%\System.IO.Compression.dll" /reference:"%NET%\System.IO.Compression.FileSystem.dll" ^
 /reference:"%NET%\System.Windows.Forms.dll" /reference:"%NET%\Microsoft.CSharp.dll" Engine.cs Updates.cs Window.cs Build.g.cs || exit /b 1
echo Built "%~dp0Maistro-Setup.exe"
