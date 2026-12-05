@echo off
setlocal
set "ROOT=%~dp0"
set "BACKEND=%ROOT%agentix_backend"
set "FRONTEND=%ROOT%agentix_frontend"
set "PYTHON=%ROOT%.venv-ml\Scripts\python.exe"
set "WSL_DISTRO=Ubuntu"
set "AGENTIX_DEV_API_TARGET=http://127.0.0.1:8000"

cd /d "%ROOT%"

if not exist "%ROOT%.env" (
    echo Missing root .env file. Configure it before starting Agentix.
    goto :failed
)
if not exist "%PYTHON%" (
    echo Missing .venv-ml Python. Create the virtual environment and install requirements first.
    goto :failed
)
if not exist "%FRONTEND%\node_modules\vite\bin\vite.js" (
    echo Missing frontend dependencies. Run npm ci from agentix_frontend first.
    goto :failed
)
where.exe npm >nul 2>&1
if errorlevel 1 (
    echo npm is not available on PATH. Install Node.js and npm before starting Agentix.
    goto :failed
)

sc query "postgresql-x64-18" | findstr /C:"RUNNING" >nul
if errorlevel 1 (
    echo Starting PostgreSQL...
    net start "postgresql-x64-18"
    if errorlevel 1 (
        echo Could not start PostgreSQL. If it is stopped, run this file as Administrator.
        goto :failed
    )
)
call :wait_for_port 5432
if errorlevel 1 (
    echo PostgreSQL is not accepting connections on 127.0.0.1:5432.
    goto :failed
)

wsl.exe --distribution %WSL_DISTRO% --exec redis-cli ping 2>nul | findstr /C:"PONG" >nul
if errorlevel 1 (
    echo Starting Redis in WSL distro %WSL_DISTRO%...
    wsl.exe --distribution %WSL_DISTRO% --user root --exec /bin/bash -lc "service redis-server start"
    if errorlevel 1 (
        echo Could not start Redis in WSL distro %WSL_DISTRO%.
        goto :failed
    )
)
wsl.exe --distribution %WSL_DISTRO% --exec redis-cli ping 2>nul | findstr /C:"PONG" >nul
if errorlevel 1 (
    echo Redis did not respond inside WSL.
    goto :failed
)
powershell.exe -NoProfile -Command "$needle = '--distribution %WSL_DISTRO% --exec sleep infinity'; if (Get-CimInstance Win32_Process | Where-Object { $_.Name -ieq 'wsl.exe' -and $_.CommandLine -and $_.CommandLine.Contains($needle) }) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo Keeping WSL available so Windows services can reach Redis...
    start "Agentix Redis Keepalive" /min cmd.exe /d /k "wsl.exe --distribution %WSL_DISTRO% --exec sleep infinity"
    timeout /t 2 /nobreak >nul
)
call :wait_for_port 6379
if errorlevel 1 (
    echo Redis is not reachable from Windows at 127.0.0.1:6379.
    goto :failed
)

call :port_open 8000
if errorlevel 1 (
    echo Starting Django ASGI backend...
    start "Agentix Backend" /D "%BACKEND%" cmd.exe /k ""%PYTHON%" -m uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --ws websockets-sansio --ws-max-size 8192"
    call :wait_for_port 8000
    if errorlevel 1 (
        echo Django did not start listening on 127.0.0.1:8000.
        goto :failed
    )
) else (
    echo Django backend is already listening on port 8000.
)

powershell.exe -NoProfile -Command "$needle = 'manage.py' + ' run_workspace_worker'; if (Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($needle) }) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo Starting the Supervisor execution worker...
    start "Agentix Worker" /D "%BACKEND%" cmd.exe /k ""%PYTHON%" manage.py run_workspace_worker"
) else (
    echo Supervisor execution worker is already running.
)

call :port_open 5173
if errorlevel 1 (
    echo Starting React frontend...
    start "Agentix Frontend" /D "%FRONTEND%" cmd.exe /k "npm run dev -- --host 127.0.0.1"
    call :wait_for_port 5173
    if errorlevel 1 (
        echo Frontend did not start listening on 127.0.0.1:5173.
        goto :failed
    )
) else (
    echo React frontend is already listening on port 5173.
)

echo.
echo Agentix is running at http://127.0.0.1:5173/
echo Close the Agentix Backend, Agentix Worker, Agentix Frontend, and Agentix Redis Keepalive windows to stop them.
pause
exit /b 0

:port_open
powershell.exe -NoProfile -Command "$client = New-Object System.Net.Sockets.TcpClient; try { $client.Connect('127.0.0.1', %~1); exit 0 } catch { exit 1 } finally { $client.Dispose() }" >nul 2>&1
exit /b %errorlevel%

:wait_for_port
set "WAIT_PORT=%~1"
set /a WAIT_COUNT=0
:wait_for_port_loop
call :port_open %WAIT_PORT%
if not errorlevel 1 exit /b 0
set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 60 exit /b 1
timeout /t 1 /nobreak >nul
goto :wait_for_port_loop

:failed
echo.
echo Agentix startup failed. Review the message above and try again.
pause
exit /b 1
