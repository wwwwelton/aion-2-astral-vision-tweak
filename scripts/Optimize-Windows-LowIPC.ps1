<#
.SYNOPSIS
    Otimizador reversível do Windows para CPUs de baixo IPC (ex.: Xeon E5-2699 v3) + RTX 5070 no AION 2.
.DESCRIPTION
    -Check   : Somente leitura; audita plano de energia, Core Parking, VBS/HVCI, HAGS, Game Mode, MMCSS, RAM e GPU.
    -Apply   : Salva backup JSON, prepara o plano Desempenho Máximo (Core Parking OFF, clock mín. 100%,
               PCIe ASPM OFF) SEM alterar o plano de energia ativo do usuário, define AION2.exe para abrir
               sempre em prioridade Alta (IFEO PerfOptions\CpuPriorityClass=3), aplica HAGS ON,
               Game Mode ON, Game DVR OFF, MMCSS Games, remove HPET forçado, desliga Isolamento de Núcleo (HVCI)
               e desliga mitigações Spectre/Meltdown (FeatureSettingsOverride=3) por padrão
               (passe -KeepHVCI e/ou -KeepMitigations para manter ativos). Requer Administrador.
    -Revert  : Restaura exatamente os valores originais salvos no backup JSON. Requer Administrador.
#>
param(
    [switch]$Check,
    [switch]$Apply,
    [switch]$Revert,
    [switch]$KeepHVCI,
    [switch]$KeepMitigations,
    [string]$BackupPath = (Join-Path $env:LOCALAPPDATA "AstralVision\windows_lowipc_backup.json")
)
$ErrorActionPreference = "Stop"

if (-not ($Check -or $Apply -or $Revert)) {
    $Check = $true
}

$UltimateGuid = "e9a42b02-d5df-448d-aa00-03f14749eb61"
$HighPerfGuid = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
$HvciPath     = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
$MemMgmtPath  = "HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management"
$HagsPath     = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
$GameBarPath  = "HKCU:\Software\Microsoft\GameBar"
$GameDvrPath  = "HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR"
$GameCfgPath  = "HKCU:\System\GameConfigStore"
$MmcssPath    = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
$GamesPath    = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games"
$IfeoAion2    = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AION2.exe\PerfOptions"
$IfeoAion2Sh  = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AION2-Win64-Shipping.exe\PerfOptions"

function Test-IsAdmin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-RegSnapshot($Path, $Name) {
    if (Test-Path $Path) {
        $props = Get-ItemProperty -Path $Path -ErrorAction SilentlyContinue
        if ($null -ne $props -and ($props.PSObject.Properties.Name -contains $Name)) {
            return @{ path = $Path; name = $Name; existed = $true; value = $props.$Name }
        }
    }
    return @{ path = $Path; name = $Name; existed = $false; value = $null }
}

function Set-RegValue($Path, $Name, $Value, $Type = "DWord") {
    if (-not (Test-Path $Path)) { New-Item -Path $Path -Force | Out-Null }
    New-ItemProperty -Path $Path -Name $Name -Value $Value -PropertyType $Type -Force | Out-Null
}

function Get-ActivePowerGuid {
    $out = (powercfg /getactivescheme | Out-String)
    if ($out -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
        return $Matches[1].ToLower()
    }
    return $null
}

function Get-PowerAcValue($SchemeGuid, $SubGroup, $Setting) {
    $out = (powercfg /query $SchemeGuid $SubGroup $Setting 2>$null | Out-String)
    foreach ($line in ($out -split "`r?`n")) {
        if ($line -match 'Current AC Power Setting Index|corrente alternada atual|correntes alternadas atuais') {
            if ($line -match '0x([0-9a-fA-F]+)') { return [Convert]::ToInt32($Matches[1], 16) }
        }
    }
    return $null
}

if ($Check) {
    Write-Host "=== Diagnóstico Windows Low-IPC (Somente Leitura) ===" -ForegroundColor Cyan
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    $ht  = if ($cpu.NumberOfLogicalProcessors -gt $cpu.NumberOfCores) { "HT ON" } else { "HT OFF (núcleos físicos puros)" }
    Write-Host "CPU: $($cpu.Name.Trim()) | $($cpu.NumberOfCores)c/$($cpu.NumberOfLogicalProcessors)t ($ht) | $($cpu.CurrentClockSpeed)/$($cpu.MaxClockSpeed) MHz"

    $ram = @(Get-CimInstance Win32_PhysicalMemory)
    $ramGb = [math]::Round((($ram | Measure-Object Capacity -Sum).Sum / 1GB), 1)
    $chHint = if ($ram.Count -ge 4) { "4+ pentes (Quad-Channel possível)" } else { "$($ram.Count) pente(s) (verifique Quad-Channel no Xeon)" }
    Write-Host "RAM: $ramGb GB ($($ram.Count)x @ $(($ram | Select-Object -First 1).ConfiguredClockSpeed) MHz) — $chHint"

    $nv = (nvidia-smi --query-gpu=name,driver_version,pcie.link.gen.current,pcie.link.gen.max,pcie.link.width.current,pcie.link.width.max --format=csv,noheader 2>$null | Select-Object -First 1)
    if ($nv) {
        Write-Host "GPU / PCIe (nvidia-smi): $nv"
    } else {
        $gpu = Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1
        Write-Host "GPU: $($gpu.Name) | Driver $($gpu.DriverVersion)"
    }

    $activeGuid = Get-ActivePowerGuid
    Write-Host "Plano de energia ativo: $((powercfg /getactivescheme | Out-String).Trim())"
    $minCpu = Get-PowerAcValue $activeGuid "54533251-82be-4824-96c1-47b60b740d00" "893dee8e-2bef-41e0-89c6-b55d0929964c"
    $minCor = Get-PowerAcValue $activeGuid "54533251-82be-4824-96c1-47b60b740d00" "0cc5b647-c1df-4637-891a-dec35c318583"
    $aspm   = Get-PowerAcValue $activeGuid "501a4d13-42af-4429-9fd1-a8218c268e20" "ee12f906-d277-404b-b6da-e5fa1a576df5"
    Write-Host "Core Parking / Clock: Clock mín=$minCpu% | Core Parking mín=$minCor% | PCIe ASPM=$aspm"

    $dg   = Get-CimInstance -ClassName Win32_DeviceGuard -Namespace root\Microsoft\Windows\DeviceGuard -ErrorAction SilentlyContinue
    $hvci = Get-RegSnapshot $HvciPath "Enabled"
    $fso  = Get-RegSnapshot $MemMgmtPath "FeatureSettingsOverride"
    $fsm  = Get-RegSnapshot $MemMgmtPath "FeatureSettingsOverrideMask"
    $hags = Get-RegSnapshot $HagsPath "HwSchMode"
    $gm   = Get-RegSnapshot $GameBarPath "AutoGameModeEnabled"
    $dvr  = Get-RegSnapshot $GameDvrPath "AppCaptureEnabled"
    $sr   = Get-RegSnapshot $MmcssPath "SystemResponsiveness"
    $gp   = Get-RegSnapshot $GamesPath "GPU Priority"
    $pr   = Get-RegSnapshot $GamesPath "Priority"
    $sc   = Get-RegSnapshot $GamesPath "Scheduling Category"
    $prio = Get-RegSnapshot $IfeoAion2 "CpuPriorityClass"
    $hpet = ((bcdedit /enum "{current}" 2>$null | Out-String) -match "useplatformclock")
    Write-Host "VBS Status (0=OFF, 2=ON): $($dg.VirtualizationBasedSecurityStatus) | HVCI Enabled: $($hvci.value)"
    Write-Host "Mitigações Spectre/Meltdown: Override=$($fso.value) | Mask=$($fsm.value) (3/3 = DESLIGADAS)"
    Write-Host "HAGS HwSchMode (2=ON): $($hags.value)"
    Write-Host "Game Mode: $($gm.value) | Game DVR AppCapture: $($dvr.value)"
    Write-Host "MMCSS Games: Resp=$($sr.value) | GPU=$($gp.value) | Pri=$($pr.value) | Cat=$($sc.value)"
    Write-Host "Prioridade CPU (AION2.exe): $(if ($prio.value -eq 3) { 'ALTA (3)' } else { 'Padrão' })"
    Write-Host "HPET (useplatformclock): $(if ($hpet) { 'FORÇADO' } else { 'Padrão (OK)' })"
    Write-Host "Backup JSON: $(if (Test-Path $BackupPath) { $BackupPath } else { 'nenhum' })"
    return
}

if (-not (Test-IsAdmin)) {
    throw "Execute o PowerShell como Administrador para usar -Apply ou -Revert."
}

if ($Apply) {
    $dir = Split-Path -Parent $BackupPath
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }

    $targets = @(
        @{ path = $HagsPath;    name = "HwSchMode";            val = 2;      type = "DWord" }
        @{ path = $GameBarPath; name = "AutoGameModeEnabled";  val = 1;      type = "DWord" }
        @{ path = $GameDvrPath; name = "AppCaptureEnabled";    val = 0;      type = "DWord" }
        @{ path = $GameCfgPath; name = "GameDVR_Enabled";      val = 0;      type = "DWord" }
        @{ path = $MmcssPath;   name = "SystemResponsiveness"; val = 10;     type = "DWord" }
        @{ path = $GamesPath;   name = "GPU Priority";         val = 8;      type = "DWord" }
        @{ path = $GamesPath;   name = "Priority";             val = 6;      type = "DWord" }
        @{ path = $GamesPath;   name = "Scheduling Category";  val = "High"; type = "String" }
        @{ path = $IfeoAion2;   name = "CpuPriorityClass";     val = 3;      type = "DWord" }
        @{ path = $IfeoAion2Sh; name = "CpuPriorityClass";     val = 3;      type = "DWord" }
    )
    if (-not $KeepHVCI) {
        $targets += @{ path = $HvciPath; name = "Enabled";      val = 0; type = "DWord" }
        $targets += @{ path = $HvciPath; name = "WasEnabledBy"; val = 0; type = "DWord" }
    }
    if (-not $KeepMitigations) {
        $targets += @{ path = $MemMgmtPath; name = "FeatureSettingsOverride";     val = 3; type = "DWord" }
        $targets += @{ path = $MemMgmtPath; name = "FeatureSettingsOverrideMask"; val = 3; type = "DWord" }
    }

    # Plano Desempenho Máximo -> Alto Desempenho
    $list = (powercfg /list | Out-String)
    $targetGuid = $null
    foreach ($line in ($list -split "`r?`n")) {
        if ($line -match '([0-9a-fA-F-]{36})\s+\(([^)]+)\)') {
            if ($Matches[2] -match 'Ultimate Performance|Desempenho M') { $targetGuid = $Matches[1]; break }
        }
    }
    if (-not $targetGuid) {
        $dup = (powercfg -duplicatescheme $UltimateGuid 2>$null | Out-String)
        if ($dup -match '([0-9a-fA-F-]{36})') { $targetGuid = $Matches[1] } else { $targetGuid = $HighPerfGuid }
    }

    if (-not (Test-Path $BackupPath)) {
        $bcd = (bcdedit /enum "{current}" | Out-String)
        $backup = @{
            created_at           = (Get-Date).ToString("s")
            power_scheme         = (Get-ActivePowerGuid)
            power_settings       = @{
                scheme          = $targetGuid
                procthrottlemin = (Get-PowerAcValue $targetGuid "54533251-82be-4824-96c1-47b60b740d00" "893dee8e-2bef-41e0-89c6-b55d0929964c")
                cpmincores      = (Get-PowerAcValue $targetGuid "54533251-82be-4824-96c1-47b60b740d00" "0cc5b647-c1df-4637-891a-dec35c318583")
                pcie_aspm       = (Get-PowerAcValue $targetGuid "501a4d13-42af-4429-9fd1-a8218c268e20" "ee12f906-d277-404b-b6da-e5fa1a576df5")
            }
            had_useplatformclock = ($bcd -match "useplatformclock")
            registry             = @($targets | ForEach-Object { Get-RegSnapshot $_.path $_.name })
        }
        $backup | ConvertTo-Json -Depth 5 | Set-Content -Path $BackupPath -Encoding UTF8
    }

    # Mantém o plano de energia ativo original do usuário; apenas ajusta o plano Desempenho Máximo para o Boost.
    powercfg /setacvalueindex $targetGuid 54533251-82be-4824-96c1-47b60b740d00 893dee8e-2bef-41e0-89c6-b55d0929964c 100 | Out-Null
    powercfg /setacvalueindex $targetGuid 54533251-82be-4824-96c1-47b60b740d00 0cc5b647-c1df-4637-891a-dec35c318583 100 | Out-Null
    powercfg /setacvalueindex $targetGuid 501a4d13-42af-4429-9fd1-a8218c268e20 ee12f906-d277-404b-b6da-e5fa1a576df5 0   | Out-Null

    foreach ($t in $targets) { Set-RegValue $t.path $t.name $t.val $t.type }

    if ((bcdedit /enum "{current}" | Out-String) -match "useplatformclock") {
        bcdedit /deletevalue useplatformclock | Out-Null
    }

    Write-Host "Otimizações aplicadas com backup em $BackupPath." -ForegroundColor Green
    Write-Host "Reinicie o Windows para efetivar HAGS e Isolamento de Núcleo (HVCI)." -ForegroundColor Yellow
    return
}

if ($Revert) {
    if (-not (Test-Path $BackupPath)) { throw "Backup não encontrado: $BackupPath" }
    $backup = Get-Content -Path $BackupPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($backup.power_settings -and $backup.power_settings.scheme) {
        $s = $backup.power_settings.scheme
        if ($null -ne $backup.power_settings.procthrottlemin) {
            powercfg /setacvalueindex $s 54533251-82be-4824-96c1-47b60b740d00 893dee8e-2bef-41e0-89c6-b55d0929964c $backup.power_settings.procthrottlemin | Out-Null
        }
        if ($null -ne $backup.power_settings.cpmincores) {
            powercfg /setacvalueindex $s 54533251-82be-4824-96c1-47b60b740d00 0cc5b647-c1df-4637-891a-dec35c318583 $backup.power_settings.cpmincores | Out-Null
        }
        if ($null -ne $backup.power_settings.pcie_aspm) {
            powercfg /setacvalueindex $s 501a4d13-42af-4429-9fd1-a8218c268e20 ee12f906-d277-404b-b6da-e5fa1a576df5 $backup.power_settings.pcie_aspm | Out-Null
        }
    }
    if ($backup.power_scheme) { powercfg /setactive $backup.power_scheme | Out-Null }
    foreach ($entry in $backup.registry) {
        if ($entry.existed) {
            $type = if ($entry.value -is [string]) { "String" } else { "DWord" }
            Set-RegValue $entry.path $entry.name $entry.value $type
        } elseif (Test-Path $entry.path) {
            Remove-ItemProperty -Path $entry.path -Name $entry.name -ErrorAction SilentlyContinue
        }
    }
    if ($backup.had_useplatformclock) { bcdedit /set useplatformclock true | Out-Null }
    Remove-Item -Path $BackupPath -Force
    Write-Host "Configurações originais do Windows restauradas. Reinicie o Windows." -ForegroundColor Green
}
