$root = Split-Path -Parent $MyInvocation.MyCommand.Path
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --factory-startup --python (Join-Path $root 'assetlib\inspect_assets.py') -- (Join-Path $root 'production-library') *>&1 | Tee-Object (Join-Path $root 'reports\library-inspect.txt')
