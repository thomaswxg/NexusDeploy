$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ProjectDir

$Python = Join-Path $ProjectDir "venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    throw "找不到项目 Python: $Python"
}

& $Python -m PyInstaller --noconfirm --clean "NexusDeploy.spec"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败，退出码: $LASTEXITCODE"
}

$AppExe = Join-Path $ProjectDir "dist\NexusDeploy.exe"
if (-not (Test-Path -LiteralPath $AppExe)) {
    throw "未生成应用程序: $AppExe"
}

$IsccCandidates = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)

$Iscc = $IsccCandidates |
    Where-Object { Test-Path -LiteralPath $_ } |
    Select-Object -First 1

if (-not $Iscc) {
    throw "找不到 Inno Setup 编译器 ISCC.exe"
}

& $Iscc (Join-Path $ProjectDir "installer\NexusDeploy.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup 构建失败，退出码: $LASTEXITCODE"
}

$SetupExe = Join-Path $ProjectDir "installer\output\NexusDeploy_Setup_1.0.0.exe"
if (-not (Test-Path -LiteralPath $SetupExe)) {
    throw "未生成安装包: $SetupExe"
}

$ReleaseDir = Join-Path $ProjectDir "release"
New-Item -ItemType Directory -Path $ReleaseDir -Force | Out-Null

$ReleaseApp = Join-Path $ReleaseDir "NexusDeploy.exe"
$ReleaseSetup = Join-Path $ReleaseDir "NexusDeploy_Setup_1.0.0.exe"
Copy-Item -LiteralPath $AppExe -Destination $ReleaseApp -Force
Copy-Item -LiteralPath $SetupExe -Destination $ReleaseSetup -Force

$HashLines = @()
foreach ($File in @($ReleaseApp, $ReleaseSetup)) {
    $Hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash
    $HashLines += "$Hash  $([System.IO.Path]::GetFileName($File))"
}
$HashFile = Join-Path $ReleaseDir "SHA256SUMS.txt"
Set-Content -LiteralPath $HashFile -Value $HashLines -Encoding ASCII

Get-Item -LiteralPath $ReleaseApp, $ReleaseSetup, $HashFile |
    Select-Object FullName, Length, LastWriteTime

Get-FileHash -Algorithm SHA256 -LiteralPath $ReleaseApp, $ReleaseSetup |
    Select-Object Path, Hash
