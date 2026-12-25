# Launch local public-audio research window. No installation or mic access.
$ErrorActionPreference = 'Stop'
Set-Location 'D:\code\CNYU-OSE'
. .\source\tools\Use-OSEStorage.ps1 | Out-Null
$env:OMP_NUM_THREADS='2'
$env:OPENBLAS_NUM_THREADS='2'
$env:MKL_NUM_THREADS='2'
$env:PYTHONPATH="$HOME\.octop-demo\portable\packages"
$python="$HOME\.octop-demo\portable\runtime\python.exe"
if (!(Test-Path -LiteralPath $python)) { throw 'Existing Octop research runtime not available' }
& $python -B source\engine\input_window.py
if ($LASTEXITCODE -ne 0) { throw "OSE window exited: $LASTEXITCODE" }
