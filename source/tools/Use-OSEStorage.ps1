# Dot-source in the current PowerShell session before OSE research commands.
# Does not alter Windows user/machine environment, installed Octop or other models.
[CmdletBinding()]
param([switch]$CheckOnly)

$oseProjectRoot = 'D:\code\CNYU-OSE'
$oseModelRoot = 'D:\models\CnYu-OSE'
$oseWorkRoot = Join-Path $oseProjectRoot 'data\workspace'
$oseCacheRoot = Join-Path $oseWorkRoot '_cache'
$oseTempRoot = Join-Path $oseWorkRoot '_tmp'
$oseVenvRoot = Join-Path $oseWorkRoot '_venvs'

function Assert-OSESafeDDirectory([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if (-not $full.StartsWith('D:\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "OSE requires D-drive local storage: $full"
    }
    # Inspect every existing ancestor before creating a directory. A junction,
    # symlink or other reparse point could put D-looking writes on C or elsewhere.
    $cursor = $full
    while ($cursor) {
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "OSE storage cannot use a file or reparse directory: $cursor"
            }
        }
        $parent = Split-Path -Parent $cursor
        if (!$parent -or $parent -eq $cursor) { break }
        $cursor = $parent
    }
    return $full
}

$oseLocations = [ordered]@{
    CNYU_OSE_PROJECT_ROOT = $oseProjectRoot
    CNYU_OSE_MODEL_ROOT = $oseModelRoot
    CNYU_OSE_WORK_ROOT = $oseWorkRoot
    CNYU_OSE_CACHE_ROOT = $oseCacheRoot
    CNYU_OSE_VENV_ROOT = $oseVenvRoot
    TEMP = $oseTempRoot
    TMP = $oseTempRoot
    TMPDIR = $oseTempRoot
    XDG_CACHE_HOME = $oseCacheRoot
    HF_HOME = (Join-Path $oseCacheRoot 'huggingface')
    HF_HUB_CACHE = (Join-Path $oseCacheRoot 'huggingface\hub')
    HUGGINGFACE_HUB_CACHE = (Join-Path $oseCacheRoot 'huggingface\hub')
    HF_ASSETS_CACHE = (Join-Path $oseCacheRoot 'huggingface\assets')
    HF_DATASETS_CACHE = (Join-Path $oseCacheRoot 'huggingface\datasets')
    HF_XET_CACHE = (Join-Path $oseCacheRoot 'huggingface\xet')
    TRANSFORMERS_CACHE = (Join-Path $oseCacheRoot 'huggingface\transformers')
    MODELSCOPE_CACHE = (Join-Path $oseCacheRoot 'modelscope')
    TORCH_HOME = (Join-Path $oseCacheRoot 'torch')
    NUMBA_CACHE_DIR = (Join-Path $oseCacheRoot 'numba')
    PIP_CACHE_DIR = (Join-Path $oseCacheRoot 'pip')
    PYTHONPYCACHEPREFIX = (Join-Path $oseCacheRoot 'pycache')
    MPLCONFIGDIR = (Join-Path $oseCacheRoot 'matplotlib')
    LIBROSA_CACHE_DIR = (Join-Path $oseCacheRoot 'librosa')
}
if (!(Test-Path -LiteralPath (Join-Path $oseProjectRoot '.git'))) {
    throw 'Formal CnYu-OSE Git checkout not found; do not create a second checkout.'
}
foreach ($key in $oseLocations.Keys) {
    $null = Assert-OSESafeDDirectory $oseLocations[$key]
}
if ($CheckOnly) {
    # No filesystem or environment writes.
    [pscustomobject]$oseLocations
    return
}
foreach ($key in $oseLocations.Keys) {
    $path = $oseLocations[$key]
    if (!(Test-Path -LiteralPath $path)) { New-Item -Path $path -ItemType Directory -Force | Out-Null }
    $null = Assert-OSESafeDDirectory $path
    [Environment]::SetEnvironmentVariable($key,$path,'Process')
}
# Never install to the user site or create Python bytecode in a C-based,
# already-installed read-only runtime. Package-cache use must be explicit.
[Environment]::SetEnvironmentVariable('PYTHONDONTWRITEBYTECODE','1','Process')
[Environment]::SetEnvironmentVariable('PYTHONNOUSERSITE','1','Process')
[Environment]::SetEnvironmentVariable('PIP_NO_CACHE_DIR','1','Process')
[Environment]::SetEnvironmentVariable('PIP_DISABLE_PIP_VERSION_CHECK','1','Process')
[pscustomobject]$oseLocations
