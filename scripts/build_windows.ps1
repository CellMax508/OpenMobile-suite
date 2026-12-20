#!/usr/bin/env pwsh
# scripts/build_windows.ps1 — Construye el paquete Windows de OpenMobile Suite (PyInstaller).
#
# Requisitos (Windows):
#   - Python 3.13 en PATH.
#   - PySide6 6.12, PySide6-Pdf, pyinstaller, ruff, mypy.
#   - Microsoft Visual C++ Redistributable (x64) para runtime de Python (en el equipo destino).
#
# Produce:
#   dist/openmobile-suite/openmobile-suite.exe
#   dist/OpenMobileSuite-0.1.0-windows-x64.zip
#
# Nota: este script se ejecuta en el job `windows` de CI (windows-latest).
# El ejecutable solo funciona en Windows 10 1809+ / Windows 11 (ver app.py).
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path "$PSScriptRoot/.."
$DistDir = Join-Path $RepoRoot "dist"
$WorkDir = Join-Path $RepoRoot "build"
$SpecFile = Join-Path $RepoRoot "packaging/windows/openmobile-suite.spec"
$Version = "0.1.0"
$ZipName = "OpenMobileSuite-${Version}-windows-x64.zip"

Set-Location $RepoRoot

Write-Host "== Construyendo paquete Windows de OpenMobile Suite v$Version =="
Write-Host "Repo: $RepoRoot"

# 1. Verificar Python y PyInstaller.
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python no encontrado en PATH."
    exit 1
}
python --version

if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    Write-Host "Instalando pyinstaller ..."
    pip install pyinstaller
}

# 2. Limpiar dist/ previo.
if (Test-Path $DistDir) { Remove-Item $DistDir -Recurse -Force }
New-Item -ItemType Directory -Path $DistDir | Out-Null

# 3. Ejecutar PyInstaller con el spec.
Write-Host "Ejecutando PyInstaller sobre $SpecFile ..."
pyinstaller --noconfirm --clean --distpath $DistDir --workpath $WorkDir $SpecFile
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller falló con código $LASTEXITCODE"
    exit 1
}

# 4. Verificar que el exe existe.
$ExePath = Join-Path $DistDir "openmobile-suite/openmobile-suite.exe"
if (-not (Test-Path $ExePath)) {
    Write-Error "No se generó el ejecutable: $ExePath"
    exit 1
}
Write-Host "Ejecutable generado: $ExePath"

# 5. Empaquetar ZIP portable.
$ZipPath = Join-Path $DistDir $ZipName
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $DistDir "openmobile-suite/*") -DestinationPath $ZipPath
Write-Host "ZIP generado: $ZipPath"

# 6. Smoke test del ejecutable: --version y --self-test.
Write-Host "Ejecutando smoke test (--version) ..."
$proc = Start-Process -FilePath $ExePath -ArgumentList "--version" -Wait -PassThru
if ($proc.ExitCode -ne 0) { Write-Error "--version falló (código $($proc.ExitCode))"; exit 1 }

Write-Host "Ejecutando smoke test (--self-test) ..."
$proc = Start-Process -FilePath $ExePath -ArgumentList "--self-test" -Wait -PassThru
if ($proc.ExitCode -ne 0) { Write-Error "--self-test falló (código $($proc.ExitCode))"; exit 1 }

Write-Host "== Paquete Windows listo: $ZipPath =="
