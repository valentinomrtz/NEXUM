# Sincroniza esta carpeta con el repositorio y descarga el ultimo programa compilado.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"      # Invoke-WebRequest es lentisimo con la barra de progreso
Set-Location $PSScriptRoot
$url = "https://github.com/valentinomrtz/NEXUM/releases/download/windows-latest/NEXUM-windows.zip"

if (Get-Process NEXUM, VJVisuals -ErrorAction SilentlyContinue) {
    Write-Host "Cierra NEXUM antes de actualizar." -ForegroundColor Yellow
    exit 1
}
if ((Get-Command git -ErrorAction SilentlyContinue) -and (Test-Path .git)) {
    Write-Host "Sincronizando con el repositorio..."
    git pull --ff-only
    if ($LASTEXITCODE -ne 0) { Write-Host "No se pudo sincronizar el codigo (tienes cambios locales?). Sigo con el programa." -ForegroundColor Yellow }
}

Write-Host "Descargando el programa..."
$zip = Join-Path $env:TEMP "NEXUM-windows.zip"
$new = Join-Path $PSScriptRoot "dist\nuevo"
Invoke-WebRequest $url -OutFile $zip -UseBasicParsing
if (Test-Path $new) { Remove-Item $new -Recurse -Force }
Expand-Archive $zip $new                      # se instala solo si la descarga y el zip son buenos
$app = Join-Path $PSScriptRoot "dist\NEXUM"
if (Test-Path $app) { Remove-Item $app -Recurse -Force }
Move-Item (Join-Path $new "NEXUM") $app
Remove-Item $new, $zip -Recurse -Force
Get-ChildItem $app -Recurse | Unblock-File

# restos del nombre antiguo
foreach ($old in (Join-Path $PSScriptRoot "dist\VJVisuals"), (Join-Path $PSScriptRoot "VJ Visuals.lnk")) {
    if (Test-Path $old) { Remove-Item $old -Recurse -Force }
}
$exe = Join-Path $app "NEXUM.exe"
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $PSScriptRoot "NEXUM.lnk"))
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = $app
$lnk.Save()
Write-Host "Listo. Abre 'NEXUM' en esta carpeta." -ForegroundColor Green
Start-Process $exe
