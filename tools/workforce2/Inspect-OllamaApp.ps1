# Read-only: dumps the Ollama desktop app's settings (to find the "expose to network" switch) and the serve command line.
$out = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'reports\ollama-app-settings.txt'
$d = "$env:LOCALAPPDATA\Ollama"
"files:" | Out-File $out; Get-ChildItem $d | Out-String | Add-Content $out
Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'ollama*' } | Select ProcessId,Name,CommandLine | Format-List | Out-String | Add-Content $out
$py = 'C:\Python315\python.exe'
$code = @'
import sqlite3,sys,shutil,os,tempfile
src=os.path.join(os.environ["LOCALAPPDATA"],"Ollama","db.sqlite")
t=os.path.join(tempfile.gettempdir(),"ollama-db-copy.sqlite"); shutil.copy(src,t)
c=sqlite3.connect(t)
for (n,) in c.execute("select name from sqlite_master where type='table'"):
    if n=="settings":
        cols=[r[1] for r in c.execute("pragma table_info(settings)")]
        print(cols); [print(r) for r in c.execute("select * from settings")]
'@
$code | & $py - 2>&1 | Add-Content $out
# copy logs (read-only) so the server's effective OLLAMA_HOST can be read
Copy-Item "$d\server-1.log" (Join-Path (Split-Path $out) 'ollama-server-1.log') -ErrorAction SilentlyContinue
Copy-Item "$d\app-1.log" (Join-Path (Split-Path $out) 'ollama-app-1.log') -ErrorAction SilentlyContinue
"python exit: $LASTEXITCODE; exists: " + (Test-Path $py) | Add-Content $out
