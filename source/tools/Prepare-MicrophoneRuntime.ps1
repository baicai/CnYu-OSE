# Explicit optional dependency setup only; no installation on window launch.
$ErrorActionPreference='Stop'
Set-Location 'D:\code\CNYU-OSE'
. .\source\tools\Use-OSEStorage.ps1 | Out-Null
$wheel=Join-Path $PWD 'data\workspace\_tmp\sounddevice-0.5.6-py3-none-win_amd64.whl'
$target=Join-Path $PWD 'data\workspace\sounddevice-0.5.6-runtime'
if(Test-Path -LiteralPath $target){throw 'Runtime already exists; not overwriting'}
if(Test-Path -LiteralPath $wheel){throw 'Prior wheel exists; not overwriting'}
curl.exe --fail --silent --show-error --max-time 25 --max-filesize 2000000 'https://files.pythonhosted.org/packages/8d/3e/cbc593c31a5f0d817b3fe97e64aa8461bd0f55cb07b67ce1b776296ae336/sounddevice-0.5.6-py3-none-win_amd64.whl' -o $wheel
if($LASTEXITCODE -ne 0){throw 'Official wheel unavailable'}
if((Get-FileHash -Algorithm SHA256 -LiteralPath $wheel).Hash -ne '7f4162f514f007b0bf25a3ccfed3f1705bc2ec311888a90232729eec4f57a4f4'){throw 'Official SHA mismatch'}
$env:PYTHONPATH="$HOME\.octop-demo\portable\packages"
$py="$HOME\.octop-demo\portable\runtime\python.exe"
& $py -B -c 'import cffi, _cffi_backend'
if($LASTEXITCODE -ne 0){throw 'Existing CFFI runtime unavailable; no automatic install'}
& $py -B -m pip --disable-pip-version-check install --no-index --no-deps --no-compile --target $target $wheel
if($LASTEXITCODE -ne 0){throw 'Install failed'}
$env:PYTHONPATH="$target;$env:PYTHONPATH"
& $py -B -c "import sounddevice as sd; assert sd.__version__=='0.5.6'"
if($LASTEXITCODE -ne 0){throw 'Import failed'}
Remove-Item -LiteralPath $wheel
