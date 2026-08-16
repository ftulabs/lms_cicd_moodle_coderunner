@echo off
:: Join this PC to the Docker Swarm as a Jobe sandbox node.
:: Run as Administrator (right-click -> Run as administrator)
::
:: The join token is a credential: anyone holding it can attach a node to the
:: swarm. Do not hardcode it here. Fetch it from a manager at run time:
::
::     docker swarm join-token -q worker
::
:: Pass both values as arguments, or set them in the environment:
::     join-swarm.bat <manager-host:2377> <token>

setlocal

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Run this script as Administrator!
    echo Right-click the file and select "Run as administrator"
    pause
    exit /b 1
)

if "%~1"=="" (set "MANAGER=%SWARM_MANAGER%") else (set "MANAGER=%~1")
if "%~2"=="" (set "TOKEN=%SWARM_TOKEN%")     else (set "TOKEN=%~2")

if "%MANAGER%"=="" (
    echo ERROR: no manager address.
    echo Usage: join-swarm.bat ^<manager-host:2377^> ^<token^>
    pause
    exit /b 1
)
if "%TOKEN%"=="" (
    echo ERROR: no join token.
    echo Get one from a manager with:  docker swarm join-token -q worker
    pause
    exit /b 1
)

echo === Swarm Join ===

echo [1/3] Opening firewall ports...
netsh advfirewall firewall add rule name="Docker Swarm TCP" dir=in action=allow protocol=tcp localport=2377,7946 >nul 2>&1
netsh advfirewall firewall add rule name="Docker Swarm UDP" dir=in action=allow protocol=udp localport=7946,4789 >nul 2>&1
echo       OK

echo [2/3] Leaving old swarm (if any)...
docker swarm leave --force >nul 2>&1
echo       OK

echo [3/3] Joining swarm...
docker swarm join --token %TOKEN% %MANAGER%
if %errorlevel% equ 0 (
    echo.
    echo === SUCCESS: this PC is now a Jobe sandbox node ===
) else (
    echo.
    echo === FAILED: could not join swarm ===
    echo     Check that Docker is running and you can reach the manager.
)

endlocal
pause
