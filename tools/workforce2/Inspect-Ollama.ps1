# STEP 5a - read-only Ollama capability inspection (no changes).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = New-Object System.Collections.ArrayList
function L($m){ [void]$out.Add([string]$m) }
L "OLLAMA_HOST user env: [$([Environment]::GetEnvironmentVariable('OLLAMA_HOST','User'))] machine: [$([Environment]::GetEnvironmentVariable('OLLAMA_HOST','Machine'))] process: [$env:OLLAMA_HOST]"
L "OLLAMA_* env (user): " 
[Environment]::GetEnvironmentVariables('User').GetEnumerator() | Where-Object { $_.Key -like 'OLLAMA*' } | ForEach-Object { L ("  {0}={1}" -f $_.Key,$_.Value) }
try { $tags = Invoke-RestMethod -TimeoutSec 10 http://127.0.0.1:11434/api/tags
  foreach($m in $tags.models){
    $s = Invoke-RestMethod -TimeoutSec 20 -Method Post -Uri http://127.0.0.1:11434/api/show -ContentType 'application/json' -Body (@{model=$m.name}|ConvertTo-Json)
    L ("{0} | {1} GB | family={2} params={3} quant={4} ctx={5} | capabilities={6}" -f $m.name,[math]::Round($m.size/1GB,1),$s.details.family,$s.details.parameter_size,$s.details.quantization_level,(($s.model_info.PSObject.Properties | Where-Object {$_.Name -like '*context_length'} | Select -First 1).Value),($s.capabilities -join ','))
  } } catch { L "API error: $($_.Exception.Message)" }
L "--- netstat 11434 ---"
L ((Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue | Select LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize | Out-String))
L "--- firewall rules mentioning ollama ---"
L ((Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -match 'ollama' } | Select DisplayName,Enabled,Direction,Action,Profile | Format-Table -AutoSize | Out-String))
$out | Out-File (Join-Path $root 'reports\ollama-inspection.txt') -Encoding utf8
