$root = Split-Path -Parent $MyInvocation.MyCommand.Path
& 'C:\Python315\python.exe' -u (Join-Path $root 'tests\hybrid_windows.py') *>&1 | Tee-Object (Join-Path $root 'reports\hybrid-acceptance.txt')
