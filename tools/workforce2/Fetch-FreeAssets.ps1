# Downloads a small curated CC0 starter set (Poly Haven) into library\originals (kept OUT of git) and updates library\registry.json. Nothing is added to Unity.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = 'C:\Python315\python.exe'
& $py -u (Join-Path $root 'assetlib\fetch_polyhaven.py') --lib (Join-Path $root 'production-library') *>&1 | Tee-Object (Join-Path $root 'reports\library-fetch.txt')
