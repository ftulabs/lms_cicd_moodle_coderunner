@echo off
:: Join this PC to the FTU Docker Swarm for Moodle CodeRunner
:: Run as Administrator (right-click → Run as administrator)

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Run this script as Administrator!
    echo Right-click the file and select "Run as administrator"
    pause
    exit /b 1
)

echo === FTU Lab — Swarm Join ===

echo [1/3] Opening firewall ports...
netsh advfirewall firewall add rule name="Docker Swarm TCP" dir=in action=allow protocol=tcp localport=2377,7946 >nul 2>&1
netsh advfirewall firewall add rule name="Docker Swarm UDP" dir=in action=allow protocol=udp localport=7946,4789 >nul 2>&1
echo       OK

echo [2/3] Leaving old swarm (if any)...
docker swarm leave --force >nul 2>&1
echo       OK

echo [3/3] Joining swarm...
docker swarm join --token ***REDACTED-ROTATE-THIS-TOKEN*** <registry-host>:2377
if %errorlevel% equ 0 (
    echo.
    echo === SUCCESS: This PC is now a Jobe sandbox node ===
    echo     Moodle CodeRunner will use this machine automatically.
) else (
    echo.
    echo === FAILED: Could not join swarm ===
    echo     Check that Docker Desktop is running and you're on the lab network.
)

pause
