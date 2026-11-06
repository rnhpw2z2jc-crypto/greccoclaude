$ErrorActionPreference = "Stop"

# La raíz del proyecto es la carpeta donde vive este script (no fijar discos/rutas).
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Frontend = Join-Path $Root "frontend"

Set-Location $Root

# Cierra una instancia previa de Django (evita "puerto en uso")
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like "*manage.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Write-Host "Compilando frontend..." -ForegroundColor Yellow
Set-Location $Frontend
npm run build
if ($LASTEXITCODE -ne 0) { throw "El build del frontend fallo." }

Write-Host "Encendiendo SIGARM (frontend + API en un solo servidor)..." -ForegroundColor Green
Set-Location $Root
$env:DJANGO_SETTINGS_MODULE = "config.settings.development"
Start-Process cmd.exe -ArgumentList "/k", ".\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000" -WorkingDirectory $Root

Start-Sleep -Seconds 2
Write-Host "SIGARM listo:  http://localhost:8000/" -ForegroundColor Cyan