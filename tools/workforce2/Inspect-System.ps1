# Containment Shift Workforce 2.0 - STEP 1 read-only inspection.
# Changes nothing. Writes reports\system-inspection.txt next to this script.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out  = Join-Path $root 'reports\system-inspection.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
function Sec($t){ "`r`n===== $t =====" }
function Run($label,[scriptblock]$b){ Sec $label; try { & $b 2>&1 | Out-String -Width 200 } catch { "ERROR: $($_.Exception.Message)" } }
function Cmd($name,$args_){ $c = Get-Command $name -ErrorAction SilentlyContinue; if($c){ "$name -> $($c.Source)"; try{ & $c.Source @args_ 2>&1 | Out-String -Width 200 }catch{"ERROR: $($_.Exception.Message)"} } else { "$name : NOT FOUND on PATH" } }
& {
 "Inspection time: $(Get-Date -Format o)"
 Run 'Windows' { Get-CimInstance Win32_OperatingSystem | Select Caption,Version,BuildNumber,OSArchitecture | Format-List }
 Run 'Computer / CPU / RAM' {
   Get-CimInstance Win32_ComputerSystem | Select Manufacturer,Model,@{n='RAM_GB';e={[math]::Round($_.TotalPhysicalMemory/1GB,1)}} | Format-List
   Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors | Format-List
   Get-CimInstance Win32_OperatingSystem | Select @{n='FreeRAM_GB';e={[math]::Round($_.FreePhysicalMemory/1MB,1)}} | Format-List }
 Run 'GPU (WMI)' { Get-CimInstance Win32_VideoController | Select Name,DriverVersion,AdapterRAM | Format-List }
 Run 'GPU (nvidia-smi)' { Cmd 'nvidia-smi' @('--query-gpu=name,driver_version,memory.total,memory.used,memory.free,temperature.gpu,power.limit','--format=csv') }
 Run 'Disks' { Get-PSDrive -PSProvider FileSystem | Select Name,@{n='Used_GB';e={[math]::Round($_.Used/1GB,1)}},@{n='Free_GB';e={[math]::Round($_.Free/1GB,1)}} | Format-Table -AutoSize }
 Run 'Ollama' {
   Cmd 'ollama' @('--version'); Cmd 'ollama' @('list'); Cmd 'ollama' @('ps')
   try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 http://127.0.0.1:11434/api/version).Content } catch { "API 127.0.0.1:11434 not reachable: $($_.Exception.Message)" }
   Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | Select LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize
   "OLLAMA_MODELS env: $env:OLLAMA_MODELS"; "Models dir exists: $(Test-Path (Join-Path $env:USERPROFILE '.ollama\models'))" }
 Run 'Python / Git / uv / Node / Claude Code' { Cmd 'python' @('--version'); Cmd 'py' @('--version'); Cmd 'git' @('--version'); Cmd 'uv' @('--version'); Cmd 'node' @('--version'); Cmd 'claude' @('--version'); Cmd 'gh' @('--version') }
 Run 'Blender installs' {
   $paths = @("$env:ProgramFiles\Blender Foundation","${env:ProgramFiles(x86)}\Blender Foundation","$env:LOCALAPPDATA\Programs\Blender Foundation","$env:ProgramFiles\Steam\steamapps\common\Blender")
   foreach($p in $paths){ if(Test-Path $p){ "FOUND: $p"; Get-ChildItem $p -Directory | Select -Expand FullName } }
   Get-Command blender -ErrorAction SilentlyContinue | Select Source
   foreach($d in @("$env:APPDATA\Blender Foundation\Blender")){ if(Test-Path $d){ "Blender config dirs:"; Get-ChildItem $d -Directory | Select -Expand FullName } } }
 Run 'Claude Desktop / Claude Code config locations (names only, contents NOT read)' {
   foreach($p in @("$env:APPDATA\Claude","$env:LOCALAPPDATA\AnthropicClaude","$env:LOCALAPPDATA\Programs\claude","$env:USERPROFILE\.claude","$env:USERPROFILE\.claude.json")){ "$p : $(Test-Path $p)" }
   if(Test-Path "$env:APPDATA\Claude"){ Get-ChildItem "$env:APPDATA\Claude" -File -ErrorAction SilentlyContinue | Select Name,Length,LastWriteTime | Format-Table -AutoSize } }
 Run 'Installer zip search (Downloads/Desktop/Documents)' {
   Get-ChildItem "$env:USERPROFILE\Downloads","$env:USERPROFILE\Desktop","$env:USERPROFILE\Documents" -Recurse -Depth 3 -ErrorAction SilentlyContinue -Include 'ContainmentShift-Blender-MCP-Setup*' | Select FullName,Length,LastWriteTime | Format-Table -AutoSize -Wrap }
 Run 'Old workforce (PR #4) candidates' {
   Get-ChildItem "$env:USERPROFILE\Desktop","$env:USERPROFILE\Documents","$env:USERPROFILE\Downloads","$env:USERPROFILE" -Directory -Depth 1 -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'ContainmentShift|Containment-Shift|workforce' } | Select FullName,LastWriteTime | Format-Table -AutoSize -Wrap
   Get-ChildItem "$env:USERPROFILE\Desktop","$env:APPDATA\Microsoft\Windows\Start Menu\Programs" -Filter *.lnk -Recurse -Depth 2 -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'workforce|Containment' } | Select FullName | Format-Table -AutoSize -Wrap
   Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -match 'workforce|Containment|Annex|ollama' } | Select TaskName,TaskPath,State | Format-Table -AutoSize -Wrap }
 Run 'Running processes of interest' {
   Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match 'ollama|blender|Unity|claude|codex|python|node|git' } | Select ProcessName,Id,@{n='WS_MB';e={[math]::Round($_.WorkingSet64/1MB)}},Path | Format-Table -AutoSize -Wrap }
 Run 'Unity / Unity Hub' { foreach($p in @("$env:ProgramFiles\Unity\Hub","$env:ProgramFiles\Unity\Hub\Editor")){ "$p : $(Test-Path $p)" }; if(Test-Path "$env:ProgramFiles\Unity\Hub\Editor"){ Get-ChildItem "$env:ProgramFiles\Unity\Hub\Editor" -Directory | Select -Expand Name } }
} | Out-File -FilePath $out -Encoding utf8
Write-Host "Done. Report written to: $out"
Start-Sleep -Seconds 3
