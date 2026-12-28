@echo off
setlocal
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
set "CMAKE_BASE=C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake"
set "PATH=%CMAKE_BASE%\CMake\bin;%CMAKE_BASE%\Ninja;%PATH%"
"..\.lite\Scripts\python.exe" -B build.py || exit /b 1
cmake -S native -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_OPENMP=OFF -DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON || exit /b 1
cmake --build build --target zonos3-cli -j 6 || exit /b 1
copy /Y build\zonos3-cli.exe zonos3-cli.exe
