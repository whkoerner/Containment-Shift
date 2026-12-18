<#
.SYNOPSIS
  P01-M03-T06 door validation on Windows: EditMode tests, test scene, Windows player build, scripted
  host/client runs with separate logs, and a PASS / FAIL / NOT RUN summary.

.DESCRIPTION
  Run from a clean worktree of the door branch, with no Unity Editor open on that project.
  Windows PowerShell 5.1 compatible. Automated checks call RequestToggle directly; the aim prompt, the E key,
  the corner readout and a look at both windows stay MANUAL (listed in summary.md).

.EXAMPLE
  .\tools\validation\Invoke-DoorValidation.ps1 -Players 4
#>
[CmdletBinding()]
param(
    [string]$ProjectPath = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
    [string]$UnityExe = 'C:\Program Files\Unity\Hub\Editor\6000.6.7f1\Editor\Unity.exe',
    [string]$OutDir = (Join-Path $env:TEMP ('ContainmentShiftValidation\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))),
    [ValidateRange(2, 4)][int]$Players = 2,
    [int]$Port = 7777,
    [int]$TimeoutSec = 300,
    [switch]$SkipEditMode,
    [switch]$SkipBuild,
    [switch]$Windowed,
    # Simulated-local network profile via tools/validation/udp_impair.py (one proxy per client). One-way values; RTT is about twice the delay.
    #   none      no proxy, direct loopback
    #   baseline  proxy with no impairment (control: proves the proxy itself changes nothing)
    #   moderate  50 ms +-20 ms, 1% loss  (about 100 ms RTT)
    #   high      100 ms +-40 ms, 3% loss (about 200 ms RTT)
    #   jitter    25 ms +-20 ms, 0% loss
    #   loss      0 ms, 5% loss
    [ValidateSet('none', 'baseline', 'moderate', 'high', 'jitter', 'loss')][string]$Profile = 'none',
    [string]$Python = 'python',
    [string]$ExePath
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$results = New-Object System.Collections.ArrayList

function Add-Result([string]$Name, [string]$Status, [string]$Detail) {
    [void]$results.Add([pscustomobject]@{ Name = $Name; Status = $Status; Detail = $Detail })
    Write-Host ('{0,-8} {1}  {2}' -f $Status, $Name, $Detail)
}

function Read-SharedLog([string]$Path) {
    if (-not (Test-Path $Path)) { return '' }
    $stream = [System.IO.File]::Open($Path, 'Open', 'Read', 'ReadWrite')
    try { $reader = New-Object System.IO.StreamReader($stream); return $reader.ReadToEnd() }
    finally { $stream.Dispose() }
}

function Wait-LogLine([string]$Path, [string]$Pattern, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ((Read-SharedLog $Path) -match $Pattern) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Invoke-Unity([string]$UnityArgs, [string]$Log) {
    $p = Start-Process -FilePath $UnityExe -ArgumentList $UnityArgs -Wait -PassThru -NoNewWindow
    return $p.ExitCode
}

$profiles = @{
    baseline = @(0, 0, 0); moderate = @(50, 20, 1); high = @(100, 40, 3); jitter = @(25, 20, 0); loss = @(0, 0, 5)
}
$proxies = @()
$timeoutScale = 1
if ($Profile -ne 'none') { $timeoutScale = 3 }

function Start-Proxy([int]$ListenPort, [string]$Name) {
    $cfg = $profiles[$Profile]
    $stats = Join-Path $OutDir ($Name + '.proxy.json')
    $argText = ('"{0}" --listen {1} --target {2} --delay-ms {3} --jitter-ms {4} --loss-pct {5} --seed 1 --stats-file "{6}"' -f (Join-Path $PSScriptRoot 'udp_impair.py'), $ListenPort, $Port, $cfg[0], $cfg[1], $cfg[2], $stats)
    $proc = Start-Process -FilePath $Python -ArgumentList $argText -PassThru -WindowStyle Hidden
    return [pscustomobject]@{ Name = $Name; Port = $ListenPort; Stats = $stats; Process = $proc; Delay = $cfg[0]; Jitter = $cfg[1]; Loss = $cfg[2] }
}

function Start-Player([string]$Role, [string]$Scenario, [string]$Name, [int]$ConnectPort = 0) {
    if ($ConnectPort -eq 0) { $ConnectPort = $Port }
    $log = Join-Path $OutDir ($Name + '.log')
    if ($Windowed) { $mode = '-screen-fullscreen 0 -screen-width 800 -screen-height 450' } else { $mode = '-batchmode -nographics' }
    $argText = ('{0} -logFile "{1}" -csDoorRole {2} -csDoorScenario {3} -csDoorPort {4} -csDoorExpect {5} -csDoorTimeoutScale {6}' -f $mode, $log, $Role, $Scenario, $ConnectPort, $Players, $timeoutScale)
    $proc = Start-Process -FilePath $script:Exe -ArgumentList $argText -PassThru
    return [pscustomobject]@{ Name = $Name; Role = $Role; Scenario = $Scenario; Log = $log; Process = $proc }
}

function Wait-Players($Started, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        $running = @($Started | Where-Object { -not $_.Process.HasExited })
        if ($running.Count -eq 0) { return }
        Start-Sleep -Seconds 1
    }
    foreach ($s in $Started) {
        if (-not $s.Process.HasExited) { Write-Warning ('Timeout, stopping ' + $s.Name); Stop-Process -Id $s.Process.Id -Force }
    }
}

# ---- 0. what is being tested ----
$sha = (& git -C $ProjectPath rev-parse HEAD).Trim()
$pinned = ((Get-Content (Join-Path $ProjectPath 'ProjectSettings\ProjectVersion.txt') | Select-Object -First 1) -replace 'm_EditorVersion:\s*', '').Trim()
$os = Get-CimInstance Win32_OperatingSystem
Write-Host "Evidence folder: $OutDir"
Write-Host "Commit $sha  Unity pin $pinned  $($os.Caption) $($os.Version)"
if (-not (Test-Path $UnityExe)) { throw "Unity not found: $UnityExe" }
if ($UnityExe -notmatch [regex]::Escape($pinned)) { Write-Warning "UnityExe path does not mention the pinned version $pinned" }
$dirty = & git -C $ProjectPath status --porcelain
if ($dirty) { Write-Warning 'Worktree has uncommitted changes; results will not match the recorded SHA.' }

# ---- 1. EditMode tests ----
if ($SkipEditMode) { Add-Result 'editmode_tests' 'NOT RUN' 'skipped by switch' }
else {
    $xml = Join-Path $OutDir 'editmode.xml'
    $code = Invoke-Unity ('-batchmode -projectPath "{0}" -runTests -testPlatform EditMode -assemblyNames "ContainmentShift.Door.Tests" -testResults "{1}" -logFile "{2}"' -f $ProjectPath, $xml, (Join-Path $OutDir 'editmode.log')) 'editmode'
    if (Test-Path $xml) {
        $run = ([xml](Get-Content $xml)).'test-run'
        $ok = ($code -eq 0) -and ([int]$run.failed -eq 0) -and ([int]$run.passed -ge 12)
        $st = 'FAIL'; if ($ok) { $st = 'PASS' }
        Add-Result 'editmode_tests' $st ("unity exit $code; passed=$($run.passed) failed=$($run.failed) total=$($run.total) (12 expected)")
    }
    else { Add-Result 'editmode_tests' 'FAIL' "no result file; unity exit $code; read editmode.log (compile errors?)" }
}

# ---- 2. scene and player build ----
$script:Exe = $ExePath
if (-not $script:Exe) { $script:Exe = Join-Path $OutDir 'build\ContainmentShift.exe' }
if ($SkipBuild) {
    if (Test-Path $script:Exe) { Add-Result 'build' 'NOT RUN' 'skipped; using existing player' } else { Add-Result 'build' 'FAIL' "no player at $($script:Exe)" }
}
else {
    $code = Invoke-Unity ('-batchmode -quit -projectPath "{0}" -executeMethod ContainmentShift.Door.DoorValidationBuild.Build -csOut "{1}" -logFile "{2}"' -f $ProjectPath, $script:Exe, (Join-Path $OutDir 'build.log')) 'build'
    $st = 'FAIL'; if (($code -eq 0) -and (Test-Path $script:Exe)) { $st = 'PASS' }
    Add-Result 'build' $st "unity exit $code; $($script:Exe)"
}

# ---- 3. scripted runs ----
$started = @()
if (Test-Path $script:Exe) {
    # basic: host interaction, client interaction, simultaneous presses, range and obstruction rejection, restart reset
    $host1 = Start-Player 'host' 'basic' 'basic-host'
    $started += $host1
    $listening = Wait-LogLine $host1.Log '\[DoorTest\] host started' 90
    if (-not $listening) { Add-Result 'basic_host_start' 'FAIL' 'host never logged "started"' }
    else {
        $clientNames = @('basic-client1')
        for ($i = 2; $i -lt $Players; $i++) { $clientNames += ("basic-observer$i") }
        for ($i = 0; $i -lt $clientNames.Count; $i++) {
            $cport = $Port
            if ($Profile -ne 'none') { $px = Start-Proxy ($Port + 1 + $i) $clientNames[$i]; $proxies += $px; $cport = $px.Port; Start-Sleep -Milliseconds 500 }
            $scen = 'basic'; if ($i -gt 0) { $scen = 'observer' }
            $started += Start-Player 'client' $scen $clientNames[$i] $cport
        }
    }
    Wait-Players $started $TimeoutSec
    Start-Sleep -Seconds 3
    foreach ($px in $proxies) { if (-not $px.Process.HasExited) { Stop-Process -Id $px.Process.Id -Force } }
    # A killed proxy cannot write its summary; ask politely first in a later revision. For now the proxy also exits on --duration.

    # late join: the door is already open before the client connects
    $late = @()
    $lateHost = Start-Player 'host' 'latejoin' 'latejoin-host'
    $late += $lateHost
    if (Wait-LogLine $lateHost.Log 'READY_FOR_LATE_CLIENT' 90) { $late += Start-Player 'client' 'latejoin' 'latejoin-client' }
    else { Add-Result 'latejoin_host_ready' 'FAIL' 'host never reached READY_FOR_LATE_CLIENT' }
    Wait-Players $late $TimeoutSec
    $started += $late
}
else { Add-Result 'scripted_runs' 'NOT RUN' 'no player build' }

# ---- 4. judge ----
$found = @{}
foreach ($s in $started) {
    $text = Read-SharedLog $s.Log
    foreach ($m in [regex]::Matches($text, '\[DoorTest\] RESULT role=(\S+) scenario=(\S+) name=(\S+) pass=(True|False) detail=([^\r\n]*)')) {
        $key = ($s.Name + ':' + $m.Groups[3].Value)
        $found[$key] = $m
    }
}
$expected = @(
    @('basic-host', 'players_connected'), @('basic-host', 'host_toggle'), @('basic-host', 'client_toggle_seen_by_host'),
    @('basic-host', 'simultaneous_single_toggle'), @('basic-host', 'restart_resets_door'),
    @('basic-client1', 'sees_host_toggle'), @('basic-client1', 'client_toggle'), @('basic-client1', 'simultaneous_view_agrees'),
    @('basic-client1', 'range_rejected'), @('basic-client1', 'obstruction_rejected'),
    @('latejoin-host', 'host_open_before_join'), @('latejoin-client', 'latejoin_state'), @('latejoin-client', 'latejoin_pose_snapped')
)
for ($i = 2; $i -lt $Players; $i++) { $expected += , @(("basic-observer$i"), 'observer_sees_final') }
foreach ($e in $expected) {
    $key = $e[0] + ':' + $e[1]
    $ran = @($started | Where-Object { $_.Name -eq $e[0] }).Count -gt 0
    if ($found.ContainsKey($key)) {
        $m = $found[$key]
        $st = 'FAIL'; if ($m.Groups[4].Value -eq 'True') { $st = 'PASS' }
        Add-Result $key $st $m.Groups[5].Value
    }
    elseif ($ran) { Add-Result $key 'FAIL' 'process ran but logged no result (crash, timeout or earlier failure; read its log)' }
    else { Add-Result $key 'NOT RUN' 'process never started' }
}

# host-side evidence that the server, not the client, refused
$hostText = Read-SharedLog (Join-Path $OutDir 'basic-host.log')
foreach ($reason in @('OutOfRange', 'Obstructed')) {
    $st = 'FAIL'; if ($hostText -match ('\[Door\] reject .*reason=' + $reason)) { $st = 'PASS' }
    if (-not $hostText) { $st = 'NOT RUN' }
    Add-Result ('host_log_reject_' + $reason) $st 'host log contains the rejection line'
}
$st = 'FAIL'; if ($hostText -match '\[Door\] reject .*reason=(StaleRevision|TooSoon)') { $st = 'PASS' }
if (-not $hostText) { $st = 'NOT RUN' }
Add-Result 'host_log_reject_simultaneous_loser' $st 'host log shows one of the two simultaneous presses refused'

# every state a client saw must be a state the host wrote
$pair = '\[Door\] state door=.+? role=\S+ client=\d+ open=(True|False) rev=(\d+)'
$hostPairs = @{}
foreach ($m in [regex]::Matches($hostText, $pair)) { $hostPairs[$m.Groups[2].Value + ':' + $m.Groups[1].Value] = $true }
$clientLog = Join-Path $OutDir 'basic-client1.log'
if ($hostPairs.Count -gt 0 -and (Test-Path $clientLog)) {
    $bad = @()
    foreach ($m in [regex]::Matches((Read-SharedLog $clientLog), $pair)) {
        $k = $m.Groups[2].Value + ':' + $m.Groups[1].Value
        if (-not $hostPairs.ContainsKey($k)) { $bad += $k }
    }
    $st = 'FAIL'; if ($bad.Count -eq 0) { $st = 'PASS' }
    Add-Result 'client_states_subset_of_host_states' $st ('host wrote ' + ($hostPairs.Keys -join ',') + '; client-only: ' + ($bad -join ','))
}
else { Add-Result 'client_states_subset_of_host_states' 'NOT RUN' 'missing host or client state lines' }

if ($Profile -eq 'none') {
    Add-Result 'impaired_network' 'NOT RUN' 'run again with -Profile baseline|moderate|high|jitter|loss'
}
else {
    # SIMULATED LOCAL evidence only (loopback + udp_impair.py); not a real-network result.
    foreach ($px in $proxies) {
        $cfg = $profiles[$Profile]
        if (-not (Test-Path $px.Stats)) { Add-Result ('proxy_stats_' + $px.Name) 'FAIL' 'proxy wrote no stats file (python missing or crashed)'; continue }
        $st = Get-Content $px.Stats -Raw | ConvertFrom-Json
        $traffic = [int]$st.packets_up + [int]$st.packets_down
        $okTraffic = $traffic -gt 50
        $tr = 'FAIL'; if ($okTraffic) { $tr = 'PASS' }
        Add-Result ('proxy_carried_game_traffic_' + $px.Name) $tr "packets up=$($st.packets_up) down=$($st.packets_down) (client really went through the proxy)"
        if ($okTraffic) {
            $dOk = [math]::Abs([double]$st.added_delay_ms.p50 - $cfg[0]) -le (5 + $cfg[1])
            $d = 'FAIL'; if ($dOk) { $d = 'PASS' }
            Add-Result ('proxy_added_delay_matches_' + $px.Name) $d "configured one-way $($cfg[0]) ms +-$($cfg[1]); measured p50=$($st.added_delay_ms.p50) p95=$($st.added_delay_ms.p95)"
            if ($cfg[2] -gt 0 -and $traffic -ge 400) {
                $lOk = ([double]$st.loss_pct_observed -ge ($cfg[2] / 3.0)) -and ([double]$st.loss_pct_observed -le ($cfg[2] * 3.0))
                $l = 'FAIL'; if ($lOk) { $l = 'PASS' }
                Add-Result ('proxy_loss_matches_' + $px.Name) $l "configured $($cfg[2])%; observed $($st.loss_pct_observed)% of $traffic packets"
            }
            elseif ($cfg[2] -gt 0) { Add-Result ('proxy_loss_matches_' + $px.Name) 'NOT RUN' "only $traffic packets; too few to judge a $($cfg[2])% rate" }
        }
        # independent check: RTT measured inside the game by the transport, not by the proxy
        $clog = Join-Path $OutDir ($px.Name + '.log')
        $m = [regex]::Match((Read-SharedLog $clog), '\[DoorTest\] NET_SUMMARY role=client samples=(\d+) median_ms=(\d+) p95_ms=(\d+) max_ms=(\d+)')
        if ($m.Success) {
            $median = [int]$m.Groups[2].Value
            $expected = 2 * $cfg[0]
            $rOk = ($median -ge ($expected - 20)) -and ($median -le ($expected + 2 * $cfg[1] + 60))
            $r = 'FAIL'; if ($rOk) { $r = 'PASS' }
            Add-Result ('ingame_rtt_matches_' + $px.Name) $r "transport-measured RTT median=$median ms p95=$($m.Groups[3].Value) ms over $($m.Groups[1].Value) samples; expected about $expected ms"
        }
        else { Add-Result ('ingame_rtt_matches_' + $px.Name) 'NOT RUN' 'client logged no NET_SUMMARY' }
    }
}
Add-Result 'real_network' 'NOT RUN' 'two machines on a real network are out of scope here; all impairment above is simulated local'
Add-Result 'aim_prompt_and_E_key' 'NOT RUN' 'manual: RequestToggle is called directly by the scripts'
Add-Result 'visual_door_agrees_on_both_windows' 'NOT RUN' 'manual: run with -Windowed and compare screenshots'

# ---- 5. summary ----
$results | ConvertTo-Json -Depth 3 | Set-Content (Join-Path $OutDir 'results.json')
$lines = @("# Door validation", "", "- Commit: $sha", "- Unity: $pinned ($UnityExe)", "- OS: $($os.Caption) $($os.Version)", "- Players: $Players, port $Port, network profile: $Profile (simulated local)", "- Evidence: $OutDir", "", "| Check | Result | Detail |", "|---|---|---|")
foreach ($r in $results) { $lines += ('| {0} | {1} | {2} |' -f $r.Name, $r.Status, ($r.Detail -replace '\|', '/')) }
$lines | Set-Content (Join-Path $OutDir 'summary.md')
$failCount = @($results | Where-Object { $_.Status -eq 'FAIL' }).Count
$notRun = @($results | Where-Object { $_.Status -eq 'NOT RUN' }).Count
Write-Host "`nFAIL=$failCount NOT RUN=$notRun  summary: $(Join-Path $OutDir 'summary.md')"
if ($failCount -gt 0) { exit 1 }
if ($notRun -gt 0) { exit 2 }
exit 0
