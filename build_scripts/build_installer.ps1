# Script para recompilar la aplicación de escritorio, el instalador Setup.exe y su archivo .sha256
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Version = & .\.venv\Scripts\python.exe -c "from app.version import APP_VERSION; print(APP_VERSION)"
Write-Host "==> Compilando Transcriptor Cono Sur & Andino v$Version" -ForegroundColor Cyan

Write-Host "==> 1. Generando ícono..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe build_scripts\make_icon.py

Write-Host "==> 2. Empaquetando ejecutable autocontenido (PyInstaller)..." -ForegroundColor Cyan
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean build_scripts\TranscriptorConoSur.spec

Write-Host "==> 3. Verificando ejecutable compilado (--smoke-test)..." -ForegroundColor Cyan
$proc = Start-Process -FilePath ".\dist\TranscriptorConoSur\TranscriptorConoSur.exe" -ArgumentList "--smoke-test" -Wait -PassThru
if ($proc.ExitCode -ne 0) {
    throw "El smoke-test del ejecutable falló con código $($proc.ExitCode)"
}

Write-Host "==> 4. Compilando instalador de Windows (Inno Setup)..." -ForegroundColor Cyan
$isccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    throw "No se encontró ISCC.exe (Inno Setup 6)."
}

& $iscc "/DMyAppVersion=$Version" "build_scripts\installer.iss"

$setupExe = Join-Path $Root "release\TranscriptorConoSur_Setup_v$Version.exe"
if (Test-Path $setupExe) {
    $hash = (Get-FileHash -Path $setupExe -Algorithm SHA256).Hash.ToLower()
    $shaFile = "$setupExe.sha256"
    "$hash  $(Split-Path -Leaf $setupExe)" | Set-Content -Path $shaFile -Encoding ASCII
    Write-Host "==> SHA-256 generado: $shaFile" -ForegroundColor Green
    Write-Host "    $hash" -ForegroundColor Gray
}

Write-Host "==> ¡Listo! Archivos para subir a GitHub Releases en .\release\" -ForegroundColor Green
