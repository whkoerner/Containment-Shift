# STEP 3b - Install official Blender Lab MCP into an ISOLATED Blender profile + local server folder.
# Does NOT touch your normal Blender preferences. Backs them up first (read-only copy).
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep  = Join-Path $root 'reports'; New-Item -ItemType Directory -Force -Path $rep | Out-Null
$log  = Join-Path $rep 'blender-mcp-install.txt'
$ts   = Get-Date -Format 'yyyyMMdd-HHmmss'
function L($m){ $m | Tee-Object -FilePath $log -Append | Out-Null }
'' | Out-File $log -Encoding utf8
L "Started $(Get-Date -Format o)"
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$dl      = Join-Path $root 'downloads\blender-mcp'
$addon   = Join-Path $dl 'mcp-1.0.3.zip'
$mcpb    = Join-Path $dl 'blender-1.0.3.mcpb'
$srvDir  = Join-Path $root 'tools\blender-mcp-server'
$profile = Join-Path $root 'blender-profile'
# 1. hashes
$exp = @{ $addon='A7A9DA816192502E5A0A202A396444E266B47D8FC4F74AD4698048BD43040707'; $mcpb='D6FE04DD17767F7C7FB452142F1F0E6787DB575DB49F3976A166142683B5B97E' }
foreach($k in $exp.Keys){ $h=(Get-FileHash $k -Algorithm SHA256).Hash; if($h -ne $exp[$k]){ L "HASH MISMATCH $k $h"; exit 1 } else { L "hash ok: $(Split-Path $k -Leaf)" } }
if(-not (Test-Path $blender)){ L "Blender not found: $blender"; exit 1 }
L ("blender: " + (& $blender --version 2>&1 | Select-Object -First 2 | Out-String).Trim())
# 2. back up normal Blender user config (copy only)
$cfg = Join-Path $env:APPDATA 'Blender Foundation\Blender\5.3'
if(Test-Path $cfg){ $bk = Join-Path $root "backups\blender-user-config-$ts"; Copy-Item $cfg $bk -Recurse -Force; L "backed up $cfg -> $bk" } else { L "no user config at $cfg" }
# 3. extract server bundle
if(Test-Path $srvDir){ L "server dir exists, keeping: $srvDir" } else {
  $tmpzip = Join-Path $env:TEMP "blender-1.0.3-$ts.zip"; Copy-Item $mcpb $tmpzip
  Expand-Archive -Path $tmpzip -DestinationPath $srvDir -Force; Remove-Item $tmpzip
  L "extracted server bundle -> $srvDir" }
# 4. isolated profile + add-on install
New-Item -ItemType Directory -Force -Path $profile | Out-Null
$env:BLENDER_USER_RESOURCES = $profile
$env:BMCP_ADDON_ZIP = $addon
L "--- blender add-on install (isolated profile $profile) ---"
$out = & $blender --background --factory-startup --python (Join-Path $root 'tools\install_addon.py') 2>&1 | Out-String
L $out
# 5. server dependencies via uv
L "--- uv sync ---"
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if($uv){
  $o1 = & $uv sync --project $srvDir 2>&1 | Out-String; L $o1
  $o2 = & $uv run --project $srvDir python -c "import blmcp, mcp; print('blmcp OK', blmcp.__file__); print('mcp OK')" 2>&1 | Out-String; L $o2
} else { L "uv not found" }
L "Finished $(Get-Date -Format o)"
Start-Sleep -Seconds 3
