<#
.SYNOPSIS
    Assina AstralVision.exe e distribui runtime, módulos e perfis no ZIP portátil.
.DESCRIPTION
    Build local: assina com certificado de assinatura de código deste PC com carimbo de tempo da DigiCert.
    Build de release (-Release): assina com o certificado fixo das releases vindo dos Secrets do repositório
    (SIGNING_PFX_BASE64 e SIGNING_PFX_PASSWORD) e carimbo de tempo da DigiCert.
.PARAMETER CertThumbprint
    Usa outro certificado de assinatura de código em Cert:\CurrentUser\My.
.PARAMETER BuildDir
    Pasta de trabalho com o venv e a saída do Nuitka.
.PARAMETER Python
    Python usado para criar o venv do build.
.PARAMETER Version
    Versão gravada nas propriedades do .exe, com quatro números.
.PARAMETER Release
    Gera o build de release com o certificado fixo.
.PARAMETER Stage
    All (padrão), Compile ou Sign. A release usa etapas separadas no GitHub Actions.
.PARAMETER ReleaseThumbprint
    Thumbprint do certificado das releases.
#>
param(
    [string]$CertThumbprint,
    [string]$BuildDir = (Join-Path $env:LOCALAPPDATA "AstralVisionBuild"),
    [string]$Python = "python",
    [string]$Version = "1.0.0.0",
    [switch]$Release,
    [ValidateSet("All", "Compile", "Sign")]
    [string]$Stage = "All",
    [string]$ReleaseThumbprint = "C9DED1BED29518F899115B0DB13A5FE46A25DDEA"
)
$ErrorActionPreference = "Stop"

$ExeName = "AstralVision.exe"
$CertSubject = "CN=Astral Vision Installer - Local Build"
$TimestampServer = "http://timestamp.digicert.com"
$Venv = Join-Path $BuildDir "venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"
$Output = Join-Path $BuildDir "nuitka"

if ($Stage -ne "Sign") {
    # --- Ambiente de build isolado (pula pip install quando versão Python, build.ps1 e requirements já batem)
    if (-not (Test-Path $VenvPython)) {
        & $Python -m venv $Venv
        if ($LASTEXITCODE -ne 0) { throw ('Virtual environment creation failed with exit code ' + $LASTEXITCODE) }
    }
    $ReqFile = Join-Path $PSScriptRoot "requirements.txt"
    $ReqHash = (Get-FileHash $ReqFile -Algorithm SHA256).Hash
    $PyVer = (& $VenvPython -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')" | Out-String).Trim()
    $DepsStamp = "$PyVer|nuitka==4.5.2|zstandard==0.26.0|$ReqHash"
    $StampFile = Join-Path $Venv ".deps.stamp"
    $CurrentStamp = if (Test-Path -LiteralPath $StampFile) { (Get-Content -LiteralPath $StampFile -Raw).Trim() } else { "" }
    if ($CurrentStamp -ne $DepsStamp) {
        & $VenvPython -m pip install --quiet --disable-pip-version-check --upgrade --upgrade-strategy eager pip "nuitka==4.5.2" "zstandard==0.26.0" -r $ReqFile
        if ($LASTEXITCODE -ne 0) { throw ('Pip installation failed with exit code ' + $LASTEXITCODE) }
        Set-Content -LiteralPath $StampFile -Value $DepsStamp -NoNewline
    }

    # Perfis e opções distribuídos na pasta profiles ao lado do executável.
    $Data = Join-Path $BuildDir "data\profiles"
    if (Test-Path $Data) {
        Remove-Item $Data -Recurse -Force
    }
    $null = New-Item -ItemType Directory $Data
    foreach ($Level in Get-ChildItem $PSScriptRoot -Directory | Where-Object Name -Match '^(?:[0-9W]|PT|LI|R5)-') {
        Copy-Item -LiteralPath $Level.FullName -Destination $Data -Recurse
    }
    foreach ($BundleDir in "7- Ultra Realistic", "W- Mass PvP Max Vision", "LI- CPU Low IPC Tunning", "R5- RTX 5070 Ultra Smooth") {
        foreach ($File in "GameUserSettings.ini", "Scalability.ini") {
            $Companion = Join-Path $Data "$BundleDir\$File"
            if (-not (Test-Path -LiteralPath $Companion -PathType Leaf)) {
                throw "Arquivo complementar ausente em ${BundleDir}: $File"
            }
        }
    }
    # Sem Test-Path: se um arquivo faltar, o build falha em vez de publicar um .exe sem a opção.
    foreach ($File in "Additions.txt", "FSR Frame Generation.txt", "FSR, DLSS, XESS.txt", "Ultra Realistic DLSS 310.6.txt", "Reduce Stutters.txt", "UE5.3 Cine.txt", "CPU Extreme Mass Vision.txt", "Lumen Performance.txt", "Foliage Reflections.txt", "Crowd Shadows.txt", "Extended Distance.txt", "Distance View Low.txt", "Experimental.txt", "Experimental UE5.txt", "Experimental Shader Compile.txt", "Experimental Movement.txt") {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $File) -Destination $Data
    }
    Get-ChildItem $Data -Recurse -Force -Filter desktop.ini | Remove-Item -Force

    # --- Compilação (somente widgets Textual realmente usados; evita 397 arquivos C de pygments/markdown_it)
    $Jobs = [Math]::Max(1, [Math]::Min(8, [Environment]::ProcessorCount))
    $WidgetModules = @(
        "textual.widgets",
        "textual.widgets._button",
        "textual.widgets._content_switcher",
        "textual.widgets._data_table",
        "textual.widgets._directory_tree",
        "textual.widgets._footer",
        "textual.widgets._input",
        "textual.widgets._key_panel",
        "textual.widgets._label",
        "textual.widgets._loading_indicator",
        "textual.widgets._option_list",
        "textual.widgets._placeholder",
        "textual.widgets._select",
        "textual.widgets._selection_list",
        "textual.widgets._static",
        "textual.widgets._switch",
        "textual.widgets._tab_pane",
        "textual.widgets._tabbed_content",
        "textual.widgets._tabs",
        "textual.widgets._toast",
        "textual.widgets._toggle_button",
        "textual.widgets._tooltip",
        "textual.widgets._tree",
        "textual.widgets.option_list",
        "textual.widgets.selection_list"
    )
    $IncludeArgs = @("--include-module=astral_tui", "--include-module=dlss5_neural", "--include-module=dlss_swapper", "--include-module=fsr_swapper", "--include-module=nvidia_drs", "--include-module=updater", "--include-module=windows_optimizer", "--include-package=rich._unicode_data", "--include-distribution-metadata=textual")
    foreach ($Mod in $WidgetModules) {
        $IncludeArgs += "--include-module=$Mod"
    }
    $DistDir = Join-Path $Output "astral_vision.dist"
    if (Test-Path -LiteralPath $DistDir) {
        Remove-Item -LiteralPath $DistDir -Recurse -Force
    }
    & $VenvPython -m nuitka `
        --mode=standalone `
        --msvc=latest `
        --assume-yes-for-downloads `
        --windows-console-mode=force `
        --windows-uac-admin `
        --lto=no `
        "--jobs=$Jobs" `
        @IncludeArgs `
        --nofollow-import-to=textual.demo `
        --nofollow-import-to=textual.cli `
        --nofollow-import-to=textual._doc `
        --nofollow-import-to=pygments `
        --nofollow-import-to=markdown_it `
        --nofollow-import-to=mdurl `
        --nofollow-import-to=linkify_it `
        --nofollow-import-to=textual.widgets._markdown `
        --nofollow-import-to=textual.widgets._markdown_viewer `
        --nofollow-import-to=textual.widgets._text_area `
        --nofollow-import-to=textual.widgets._help_panel `
        --nofollow-import-to=textual.widgets._pretty `
        --nofollow-import-to=textual.widgets._rich_log `
        --nofollow-import-to=textual.widgets._log `
        --nofollow-import-to=textual.widgets._sparkline `
        --nofollow-import-to=textual.widgets._digits `
        --nofollow-import-to=textual.widgets._collapsible `
        --nofollow-import-to=textual.widgets._header `
        --nofollow-import-to=textual.widgets._rule `
        --output-dir=$Output `
        --output-filename=$ExeName `
        --product-name="Astral Vision Installer" `
        --file-description="Instalador de perfis Astral Vision para AION 2 Global (Steam)" `
        --product-version=$Version `
        --file-version=$Version `
        "--include-data-dir=$Data=profiles" `
        (Join-Path $PSScriptRoot "astral_vision.py")
    if ($LASTEXITCODE -ne 0) { throw ('Nuitka compilation failed with exit code ' + $LASTEXITCODE) }

    # OptiScaler DLSS-NR embutido: o mesmo ZIP fixado por SHA-256 que a F2 instala, com os avisos de licença.
    $Payload = Join-Path $DistDir "payload"
    $null = New-Item -ItemType Directory $Payload
    Copy-Item -Path (Join-Path $PSScriptRoot "payload\*.txt") -Destination $Payload
    Push-Location $PSScriptRoot
    try {
        & $VenvPython -c "import shutil, sys, dlss5_neural; shutil.copy2(dlss5_neural.payload_zip(), sys.argv[1])" $Payload
        if ($LASTEXITCODE -ne 0) { throw ('OptiScaler payload failed with exit code ' + $LASTEXITCODE) }
    } finally {
        Pop-Location
    }
}

if ($Stage -eq "Compile") {
    return
}
# --- Certificado
if ($CertThumbprint) {
    $Cert = Get-Item "Cert:\CurrentUser\My\$CertThumbprint"
} elseif ($Release) {
    if (-not $ReleaseThumbprint) {
        throw "Certificado das releases não configurado."
    }
    if (-not $env:SIGNING_PFX_BASE64 -or -not $env:SIGNING_PFX_PASSWORD) {
        throw "Faltam as variáveis de ambiente SIGNING_PFX_BASE64 e SIGNING_PFX_PASSWORD."
    }
    $Cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new(
        [Convert]::FromBase64String($env:SIGNING_PFX_BASE64), $env:SIGNING_PFX_PASSWORD)
    if ($Cert.Thumbprint -ne $ReleaseThumbprint) {
        throw "O certificado fornecido é $($Cert.Thumbprint), mas o esperado é $ReleaseThumbprint."
    }
} else {
    $Cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
        Where-Object { $_.Subject -eq $CertSubject -and $_.NotAfter -gt (Get-Date) -and $_.HasPrivateKey } |
        Sort-Object NotAfter -Descending |
        Select-Object -First 1
    if (-not $Cert) {
        $Cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $CertSubject `
            -CertStoreLocation Cert:\CurrentUser\My -KeyAlgorithm RSA -KeyLength 3072 `
            -KeyExportPolicy NonExportable -HashAlgorithm SHA256 -NotAfter (Get-Date).AddYears(5)
    }
}

$DistDir = Join-Path $Output "astral_vision.dist"
$Built = Join-Path $DistDir $ExeName
if (-not (Test-Path -LiteralPath $Built)) {
    throw "Executável compilado não encontrado em: $Built"
}
$Signature = Set-AuthenticodeSignature -FilePath $Built -Certificate $Cert -HashAlgorithm SHA256 `
    -TimestampServer $TimestampServer

# --- Conferência: 'UnknownError' é o esperado enquanto o autoassinado não estiver instalado
$Signature = Get-AuthenticodeSignature $Built
if ($Signature.SignerCertificate.Thumbprint -ne $Cert.Thumbprint -or
    $Signature.Status -in "NotSigned", "HashMismatch") {
    throw "Assinatura inválida: $($Signature.Status) - $($Signature.StatusMessage)"
}
if (-not $Signature.TimeStamperCertificate) {
    throw "O carimbo de tempo da DigiCert não foi aplicado."
}

@(
    "Extraia o ZIP inteiro antes de abrir AstralVision.exe. Mantenha as DLLs, profiles/ e payload/ ao lado dele."
    "Assinante: $($Cert.Subject)"
    "Thumbprint: $($Cert.Thumbprint)"
    "Confira a assinatura com Get-AuthenticodeSignature .\AstralVision.exe"
    "Em caso de alerta, verifique a origem. Não desative as proteções do Windows."
) | Set-Content -LiteralPath (Join-Path $DistDir "INSTALL-WINDOWS.txt") -Encoding utf8

Add-Type -AssemblyName System.IO.Compression.FileSystem
$Artifact = Join-Path $PSScriptRoot "AstralVision.zip"
$TempZip = Join-Path $PSScriptRoot ([IO.Path]::GetRandomFileName())
try {
    [System.IO.Compression.ZipFile]::CreateFromDirectory($DistDir, $TempZip)
    Move-Item -LiteralPath $TempZip -Destination $Artifact -Force
} finally {
    if (Test-Path -LiteralPath $TempZip) { Remove-Item -LiteralPath $TempZip }
}
[pscustomobject]@{
    PacoteZip  = $Artifact
    Executavel = $Built
    TamanhoMB  = [math]::Round((Get-Item $Artifact).Length / 1MB, 1)
    Assinante  = $Cert.Subject
    Thumbprint = $Cert.Thumbprint
    Carimbo    = $Signature.TimeStamperCertificate.Subject
    Status     = $Signature.Status
    Mensagem   = $Signature.StatusMessage
} | Format-List
