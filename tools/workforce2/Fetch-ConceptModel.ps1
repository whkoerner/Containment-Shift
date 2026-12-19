# Fetch-ConceptModel.ps1 - download Stable Diffusion XL base 1.0 (text-to-image, CreativeML OpenRAIL++-M: commercial use permitted with use restrictions)
# into the ISOLATED workforce ComfyUI checkpoints folder only. Resumable (curl -C -), size + SHA-256 verified. No other software is installed.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$dir = Join-Path $root 'comfyui\portable\ComfyUI_windows_portable\ComfyUI\models\checkpoints'
$dest = Join-Path $dir 'sd_xl_base_1.0.safetensors'
$part = Join-Path $root 'comfyui\_dl\sd_xl_base_1.0.safetensors.part'
$url = 'https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors'
$size = 6938078334; $sha = '31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b'
$log = Join-Path $root 'reports\concept-model-fetch.txt'
New-Item -ItemType Directory -Force -Path $dir, (Split-Path $part), (Split-Path $log) | Out-Null
function L($m) { $s = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $s; Add-Content -Path $log -Value $s }
Set-Content -Path $log -Value "SDXL fetch $(Get-Date -Format s)"
if ((Test-Path $dest) -and ((Get-Item $dest).Length -eq $size)) { L 'already present with the right size' }
else {
    L "downloading to $part (resumes if interrupted)"
    & curl.exe -L --fail --retry 5 --retry-delay 5 -C - -o $part $url 2>&1 | ForEach-Object { if ($_ -match '\d') { Write-Host $_ -NoNewline "`r" } }
    Write-Host ''
    if (-not (Test-Path $part) -or (Get-Item $part).Length -ne $size) { L ("INCOMPLETE: have " + ($(if (Test-Path $part) { (Get-Item $part).Length } else { 0 })) + " of $size bytes; run this launcher again to resume"); Read-Host 'Press Enter'; exit 1 }
    L 'verifying SHA-256 (about a minute)'
    $h = (Get-FileHash -Algorithm SHA256 $part).Hash.ToLower()
    if ($h -ne $sha) { L "HASH MISMATCH: $h (expected $sha). File kept as .part, NOT installed."; Read-Host 'Press Enter'; exit 1 }
    Move-Item -Force $part $dest; L "installed $dest"
}
L ("final size " + (Get-Item $dest).Length + " bytes, sha256 verified")
L 'DONE'
