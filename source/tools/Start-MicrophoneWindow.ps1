# Optional microphone UI. Device selection and explicit Start are required.
$ErrorActionPreference='Stop'
Set-Location 'D:\code\CNYU-OSE'
. .\source\tools\Use-OSEStorage.ps1 | Out-Null
$runtime=Join-Path $PWD 'data\workspace\sounddevice-0.5.6-runtime'
if (!(Test-Path -LiteralPath (Join-Path $runtime 'sounddevice.py'))) {throw 'Pinned sounddevice runtime unavailable'}
$env:PYTHONPATH="$runtime;$HOME\.octop-demo\portable\packages"
$env:OMP_NUM_THREADS='2';$env:OPENBLAS_NUM_THREADS='2';$env:MKL_NUM_THREADS='2'
$python="$HOME\.octop-demo\portable\runtime\python.exe"
& $python -B source\engine\microphone_window.py
if($LASTEXITCODE -ne 0){throw "OSE microphone UI exited: $LASTEXITCODE"}
