@echo off
setlocal
set "SRC=%~dp0astral_live_flow.cpp"
set "OUT=%~dp0..\..\AstralLiveFlow.exe"
if not "%~1"=="" set "OUT=%~1"

call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 (
    call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
)
if errorlevel 1 (
    echo MSVC vcvars64.bat nao encontrado.
    exit /b 1
)

set "BUILD_TMP=%TEMP%\astral_live_flow_build"
if not exist "%BUILD_TMP%" mkdir "%BUILD_TMP%"

cl /nologo /O2 /EHsc /W3 /MD /utf-8 /std:c++17 ^
    "%SRC%" ^
    /Fo:"%BUILD_TMP%\astral_live_flow.obj" ^
    /Fe:"%OUT%" ^
    /link /SUBSYSTEM:CONSOLE ^
    kernel32.lib user32.lib gdi32.lib dwmapi.lib winmm.lib ^
    d3d11.lib d3d12.lib dxgi.lib windowsapp.lib
if errorlevel 1 exit /b 1
echo Compilado: %OUT%
exit /b 0
