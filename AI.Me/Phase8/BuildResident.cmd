@echo off
setlocal
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
set "CMAKE_BASE=C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake"
set "PATH=%CMAKE_BASE%\CMake\bin;%CMAKE_BASE%\Ninja;%PATH%"
cmake --build build --target zonos3-cli -j 3 || exit /b 1
copy /Y build\zonos3-cli.exe zonos3-resident.exe
