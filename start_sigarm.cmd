@echo off
REM ============================================================
REM  SIGARM - arranque automatico (Area Tecnica / catalogo)
REM  Puerto 8003  (8001 lo usa Packet Tracer; 8000 es otro proyecto)
REM ============================================================
setlocal

set "PROY=D:\PROYECTOS\GRECCOCLAUDE"
set "PUERTO=8003"
set "PY=%PROY%\venv\Scripts\python.exe"
set "LOG=%PROY%\logs\sigarm_8003.log"

if not exist "%PY%" (
  echo ERROR: no se encontro el interprete: %PY%
  exit /b 1
)

if not exist "%PROY%\logs" mkdir "%PROY%\logs" >nul 2>&1

cd /d "%PROY%"

REM --- Libera SOLO el puerto 8003 (nunca 8000 ni 8001 de Packet Tracer) ---
for /f "tokens=5" %%P in ('netstat -ano ^| findstr ":%PUERTO%" ^| findstr "LISTENING"') do (
  taskkill /PID %%P /F >nul 2>&1
)

REM --- Espera 2s (ping funciona en contexto no interactivo) ---
ping -n 3 127.0.0.1 >nul 2>&1

echo. >> "%LOG%"
echo ============================================================ >> "%LOG%"
echo  INICIO %DATE% %TIME%  ->  http://127.0.0.1:%PUERTO% >> "%LOG%"
echo  Puerto 8000 intacto (otro proyecto). 8001 reservado para Packet Tracer. >> "%LOG%"
echo ============================================================ >> "%LOG%"

"%PY%" manage.py runserver 127.0.0.1:%PUERTO% --noreload >> "%LOG%" 2>&1

echo  CODIGO DE SALIDA=%ERRORLEVEL%  %DATE% %TIME% >> "%LOG%"

endlocal
