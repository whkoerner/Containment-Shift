# Adds the official Blender Lab MCP server (v1.0.3) to Claude Desktop's config (backup first). Does NOT restart Claude Desktop.
# The Blender side is a localhost-only bridge (127.0.0.1:9876) started on demand by Start-BlenderBridge.ps1.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$rep = Join-Path $root 'reports'; $log = Join-Path $rep 'claude-blender-config.txt'
function L($m){ Add-Content $log ("$(Get-Date -Format HH:mm:ss) $m"); Write-Host $m }
$uv = (Get-Command uv -ErrorAction Stop).Source
$proj = Join-Path $root 'tools\blender-mcp-server'
$cands = @("$env:APPDATA\Claude\claude_desktop_config.json") + (Get-ChildItem "$env:LOCALAPPDATA\Packages\Claude_*\LocalCache\Roaming\Claude" -Directory -ErrorAction SilentlyContinue | % { Join-Path $_.FullName "claude_desktop_config.json" })
$cands = $cands | Where-Object { Test-Path (Split-Path $_) } | Select -Unique
if (-not $cands) { L "no Claude Desktop config folder found"; exit 1 }
foreach ($f in $cands) {
  $bk = Join-Path $root ("backups\claude-config-" + (Get-Date -Format 'yyyyMMdd-HHmm')); New-Item -ItemType Directory -Force $bk | Out-Null
  $j = if (Test-Path $f) { Copy-Item $f (Join-Path $bk ((Split-Path (Split-Path $f -Parent) -Parent | Split-Path -Leaf) + '-' + (Split-Path $f -Leaf))); Get-Content $f -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
  if (-not $j.PSObject.Properties['mcpServers']) { $j | Add-Member mcpServers ([pscustomobject]@{}) }
  $entry = [pscustomobject]@{ command = $uv; args = @('run','--project',$proj,'blender-mcp'); env = [pscustomobject]@{ BLENDER_MCP_HOST='127.0.0.1'; BLENDER_MCP_PORT='9876' } }
  if ($j.mcpServers.PSObject.Properties['blender']) { $j.mcpServers.blender = $entry } else { $j.mcpServers | Add-Member blender $entry }
  ($j | ConvertTo-Json -Depth 10) | Set-Content $f -Encoding UTF8
  L "updated $f (backup in $bk). Other servers preserved: $(($j.mcpServers.PSObject.Properties.Name) -join ', ')"
}
L "Claude Desktop must be restarted by you to load it. Rollback: remove the 'blender' entry or restore the backup."
