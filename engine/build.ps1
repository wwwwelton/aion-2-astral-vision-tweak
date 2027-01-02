<#
.SYNOPSIS
    Compila o motor nativo do DLSS 5 ao vivo (astral_nvngx.dll) com o MSVC.
.PARAMETER OutDir
    Pasta que recebe astral_nvngx.dll. Padrão: dlss5 na raiz do projeto, onde o Python procura ao rodar do código-fonte.
#>
param(
    [string]$OutDir = (Join-Path (Split-Path $PSScriptRoot -Parent) "dlss5")
)
$ErrorActionPreference = "Stop"

$VsWhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$VsPath = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $VsPath) { throw "MSVC (ferramentas C++ x64) não encontrado." }
$VcVars = Join-Path $VsPath "VC\Auxiliary\Build\vcvars64.bat"

$Work = Join-Path ([IO.Path]::GetTempPath()) "astral-dlss5-obj"
$null = New-Item -ItemType Directory -Force $OutDir, $Work
$Source = Join-Path $PSScriptRoot "astral_dlss5.cpp"
$Dll = Join-Path $OutDir "astral_nvngx.dll"

# /MT: sem depender do runtime do Visual C++ no PC do jogador. Os objetos e a .lib ficam fora da pasta de saída.
$Lines = @(
    "@echo off"
    "chcp 65001 >nul"
    "call `"$VcVars`" >nul || exit /b 1"
    "cl /nologo /O2 /EHsc /W3 /MT /utf-8 /std:c++17 /LD `"$Source`" /Fo`"$Work\\`" /Fe`"$Dll`" /link /IMPLIB:`"$Work\astral_nvngx.lib`" d3d12.lib dxgi.lib d3d11.lib dcomp.lib d3dcompiler.lib dwmapi.lib user32.lib windowsapp.lib || exit /b 1"
)
$Script = Join-Path $Work "build.cmd"
[IO.File]::WriteAllLines($Script, $Lines, [Text.UTF8Encoding]::new($false))
& cmd.exe /c $Script
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Dll)) { throw "A compilação do motor DLSS 5 falhou (código $LASTEXITCODE)." }
Get-Item -LiteralPath $Dll | Select-Object FullName, Length
