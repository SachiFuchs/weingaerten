@echo off
rem Start, stop, restart, or manage the Weingaerten web server as a Windows service.
rem Usage: start.cmd [-port ####] [-home original^|training^|kauf^|<path>] [-browser | -b] [-start | -stop | -s | -restart | -r | -service start|stop|restart|auto|manual|status|uninstall]   (default port 8008, -start is default)
rem The generated server code lives in code\weingaerten_web (run weingaerten-web.md once to create it).
setlocal
set "HERE=%~dp0"
set "HERE=%HERE:~0,-1%"
set "PORT=8008"
set "PORT_EXPLICIT=0"
set "HOME_ARG=original"
set "ACTION="
set "SERVICE_CMD="
set "OPEN_BROWSER=0"
:args
if "%~1"=="" goto argsdone
if /i "%~1"=="-port" (
  if "%~2"=="" goto usage
  set "PORT=%~2"
  set "PORT_EXPLICIT=1"
  shift & shift
  goto args
)
if /i "%~1"=="-home" (
  if "%~2"=="" goto usage
  set "HOME_ARG=%~2"
  shift & shift
  goto args
)
if /i "%~1"=="-start" (
  if not "%ACTION%"=="" goto usage
  set "ACTION=start"
  shift
  goto args
)
if /i "%~1"=="-stop" (
  if not "%ACTION%"=="" goto usage
  set "ACTION=stop"
  shift
  goto args
)
if /i "%~1"=="-s" (
  if not "%ACTION%"=="" goto usage
  set "ACTION=stop"
  shift
  goto args
)
if /i "%~1"=="-restart" (
  if not "%ACTION%"=="" goto usage
  set "ACTION=restart"
  shift
  goto args
)
if /i "%~1"=="-r" (
  if not "%ACTION%"=="" goto usage
  set "ACTION=restart"
  shift
  goto args
)
if /i "%~1"=="-service" (
  if not "%ACTION%"=="" goto usage
  if "%~2"=="" goto usage
  set "ACTION=service"
  set "SERVICE_CMD=%~2"
  shift & shift
  goto args
)
if /i "%~1"=="-browser" (
  set "OPEN_BROWSER=1"
  shift
  goto args
)
if /i "%~1"=="-b" (
  set "OPEN_BROWSER=1"
  shift
  goto args
)
goto usage
:usage
echo Usage: start.cmd [-port ####] [-home original^|training^|kauf^|^<path^>] [-browser ^| -b] [-start ^| -stop ^| -s ^| -restart ^| -r ^| -service start^|stop^|restart^|auto]
exit /b 1
:argsdone
if "%ACTION%"=="" set "ACTION=start"
echo %PORT%| findstr /r "^[0-9][0-9]*$" >nul || goto usage
if "%ACTION%"=="stop" goto do_stop
if "%ACTION%"=="restart" goto do_restart
if "%ACTION%"=="service" goto do_service
goto start_server

:do_stop
call :stop_server
exit /b %errorlevel%

:do_restart
call :stop_server
if errorlevel 1 exit /b 1
goto start_server

:do_service
set "SVC_OK="
for %%A in (start stop restart auto manual status uninstall remove) do (
  if /i "%SERVICE_CMD%"=="%%A" set "SVC_OK=%%A"
)
if "%SVC_OK%"=="" goto usage
set "MGR=%HERE%\scripts\manage_service.py"
if not exist "%MGR%" (
  echo Service manager missing: %MGR%
  exit /b 1
)
set "PYTHON=python"
if exist "%HERE%\.env\Scripts\python.exe" set "PYTHON=%HERE%\.env\Scripts\python.exe"
set "PORT_FLAG="
if "%PORT_EXPLICIT%"=="1" set "PORT_FLAG=--port-explicit"
"%PYTHON%" "%MGR%" %SVC_OK% --port %PORT% %PORT_FLAG% --home "%HERE%"
exit /b %errorlevel%

:start_server
set "SERVER=%HERE%\code\weingaerten_web"
if not exist "%SERVER%\__main__.py" (
  echo Server code missing: %SERVER% - run weingaerten-web.md first.
  exit /b 1
)
set "WEINGAERTEN_HOME=%HERE%\homes\%HOME_ARG%"
if not exist "%WEINGAERTEN_HOME%" (
  if /i not "%HOME_ARG%"=="original" if /i not "%HOME_ARG%"=="training" if /i not "%HOME_ARG%"=="kauf" set "WEINGAERTEN_HOME=%HOME_ARG%"
)
set "PYTHON=python"
if exist "%HERE%\.env\Scripts\python.exe" set "PYTHON=%HERE%\.env\Scripts\python.exe"
set "PYTHONW="
if exist "%HERE%\.env\Scripts\pythonw.exe" (
  set "PYTHONW=%HERE%\.env\Scripts\pythonw.exe"
) else (
  where pythonw >nul 2>&1 && set "PYTHONW=pythonw"
)
"%PYTHON%" "%SERVER%" --check-lock
if errorlevel 1 exit /b 1
if not "%PYTHONW%"=="" (
  start "" /D "%HERE%" "%PYTHONW%" "%SERVER%" %PORT%
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%PYTHON%' -ArgumentList '\"%SERVER%\" %PORT%' -WorkingDirectory '%HERE%' -WindowStyle Hidden"
)
echo Weingaerten web server starting on http://localhost:%PORT%/haus3d [home=%WEINGAERTEN_HOME%]
if "%OPEN_BROWSER%"=="1" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$port = %PORT%; $url = 'http://localhost:' + $port; $pat = 'Digital Twin 4 Private Homes|Weing|localhost:' + $port; $opened = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -and ($_.MainWindowTitle -match $pat) }).Count -gt 0; if (-not $opened) { try { Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes -ErrorAction Stop; $root = [System.Windows.Automation.AutomationElement]::RootElement; $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::TabItem); $tabs = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond); foreach ($t in $tabs) { if ($t.Current.Name -match $pat) { $opened = $true; break } } } catch {} }; if (-not $opened) { Start-Process $url }"
)
endlocal
exit /b 0

:stop_server
powershell -NoProfile -ExecutionPolicy Bypass -Command "$port = %PORT%; $procs = @(Get-CimInstance Win32_Process -Filter 'Name=''python.exe'' OR Name=''pythonw.exe''' -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -match 'weingaerten_web' }); $byId = @{}; foreach ($p in $procs) { $byId[[int]$p.ProcessId] = $p }; $targets = New-Object 'System.Collections.Generic.HashSet[int]'; $conns = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue); foreach ($c in $conns) { $own = [int]$c.OwningProcess; if ($byId.ContainsKey($own)) { [void]$targets.Add($own); $ppid = [int]$byId[$own].ParentProcessId; if ($byId.ContainsKey($ppid)) { [void]$targets.Add($ppid) } } }; foreach ($p in $procs) { if ($p.CommandLine -match ('(^|\s)' + $port + '(\s|$)')) { [void]$targets.Add([int]$p.ProcessId) } }; if ($targets.Count -eq 0) { exit 2 }; foreach ($id in $targets) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }; $deadline = (Get-Date).AddSeconds(5); while ((Get-Date) -lt $deadline) { $alive = @($targets | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue }); $listening = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Where-Object { $byId.ContainsKey([int]$_.OwningProcess) }); if ($alive.Count -eq 0 -and $listening.Count -eq 0) { exit 0 }; Start-Sleep -Milliseconds 100 }; exit 1"
set "STOP_RC=%errorlevel%"
if "%STOP_RC%"=="2" (
  echo Weingaerten web server is not running on port %PORT%.
  exit /b 0
)
if not "%STOP_RC%"=="0" (
  echo Failed to stop Weingaerten web server on port %PORT%.
  exit /b 1
)
echo Weingaerten web server stopped on port %PORT%.
exit /b 0
