@echo off
setlocal EnableExtensions DisableDelayedExpansion
title CSE 429 CV project setup - WSL2 + Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic
REM =============================================================================
REM  Windows 11 setup for the CSE 429 computer vision project.
REM  Keep this file and setup_wsl.sh in the SAME folder, then double-click this file.
REM
REM  Run it once: it installs WSL2 + a SEPARATE Ubuntu 24.04 named CSE429-Ubuntu
REM  (other WSL instances, such as Ubuntu-24.04, are not touched), then stops so you can create
REM  your Linux user. Run it a second time: it installs everything inside Ubuntu.
REM  It is safe to run again at any time.
REM
REM  Optional argument:  setup_windows.bat --with-torch   (PyTorch for Stage 9)
REM =============================================================================
REM  SOURCE_DISTRO = the Ubuntu release to download, DISTRO = the name of this project's own instance
set "SOURCE_DISTRO=Ubuntu-24.04"
set "DISTRO=CSE429-Ubuntu"
set "WSL_UTF8=1"
set "WITH_TORCH="
if /i "%~1"=="--with-torch" set "WITH_TORCH=--with-torch"

REM ---------------------------------------------------------------------------
REM  Administrator rights
REM ---------------------------------------------------------------------------
net session >nul 2>&1
if "%errorlevel%"=="0" goto :is_admin
echo Requesting administrator rights...
if defined WITH_TORCH goto :elevate_torch
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b
:elevate_torch
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '--with-torch' -Verb RunAs"
exit /b

:is_admin
cd /d "%~dp0"
set "HERE=%~dp0"

if exist "%HERE%setup_wsl.sh" goto :have_sh
echo ERROR: setup_wsl.sh must be in the same folder as this file:
echo        %HERE%
pause
exit /b 1
:have_sh

REM ---------------------------------------------------------------------------
echo.
echo [1/6] Checking this computer...
REM ---------------------------------------------------------------------------
set "BUILD=0"
for /f "usebackq delims=" %%B in (`powershell -NoProfile -Command "[Environment]::OSVersion.Version.Build"`) do set "BUILD=%%B"
echo       Windows build: %BUILD%
if %BUILD% GEQ 19041 goto :build_ok
echo ERROR: this Windows version is too old for WSL2. Update Windows first.
pause
exit /b 1
:build_ok
if %BUILD% LSS 22000 echo       NOTE: this is not Windows 11. The Gazebo window needs WSLg, which needs an up to date WSL.

set "FREEGB=0"
for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "[math]::Floor((Get-PSDrive C).Free/1GB)"`) do set "FREEGB=%%F"
echo       Free space on C: %FREEGB% GB
if %FREEGB% GEQ 30 goto :disk_ok
echo       WARNING: less than 30 GB free on C:. The install needs about 20 GB, and recorded
echo                trials and camera frames need more. Free some space if you can.
:disk_ok

set "VIRT=unknown"
for /f "usebackq delims=" %%V in (`powershell -NoProfile -Command "$h=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent; $v=@(Get-CimInstance Win32_Processor)[0].VirtualizationFirmwareEnabled; if ($h -or $v) {'yes'} else {'no'}"`) do set "VIRT=%%V"
echo       Virtualization enabled: %VIRT%
if /i not "%VIRT%"=="no" goto :virt_ok
echo.
echo  WARNING: hardware virtualization seems to be OFF. WSL2 will not start without it.
echo  Restart the PC, open the BIOS/UEFI setup and enable "Intel VT-x" or "AMD SVM",
echo  then run this file again.
choice /C YN /M "Continue anyway"
if errorlevel 2 exit /b 1
:virt_ok

where winget >nul 2>&1
if "%errorlevel%"=="0" goto :winget_ok
echo ERROR: winget was not found. Open the Microsoft Store, update "App Installer",
echo        then run this file again.
pause
exit /b 1
:winget_ok

REM ---------------------------------------------------------------------------
echo.
echo [2/6] Windows tools: Git, Windows Terminal, VS Code...
REM ---------------------------------------------------------------------------
call :winget_pkg Git.Git
call :winget_pkg Microsoft.WindowsTerminal
call :winget_pkg Microsoft.VisualStudioCode "--scope machine"

set "CODECMD="
if exist "%ProgramFiles%\Microsoft VS Code\bin\code.cmd" set "CODECMD=%ProgramFiles%\Microsoft VS Code\bin\code.cmd"
if exist "%LocalAppData%\Programs\Microsoft VS Code\bin\code.cmd" set "CODECMD=%LocalAppData%\Programs\Microsoft VS Code\bin\code.cmd"
if not defined CODECMD goto :no_code
echo       Installing VS Code extensions: WSL, Python, Jupyter, XML for URDF/SDF, YAML...
for %%E in (ms-vscode-remote.remote-wsl ms-python.python ms-toolsai.jupyter redhat.vscode-xml redhat.vscode-yaml) do call "%CODECMD%" --install-extension %%E --force >nul 2>&1
goto :after_code
:no_code
echo       NOTE: VS Code command not found yet. Install the "WSL" extension from inside VS Code later.
:after_code

REM ---------------------------------------------------------------------------
echo.
echo [3/6] WSL2 and %DISTRO%...
REM ---------------------------------------------------------------------------
wsl -d %DISTRO% --exec true >nul 2>&1
if "%errorlevel%"=="0" goto :distro_ready

:install_distro
echo       %DISTRO% is not installed yet. Installing it as a new %SOURCE_DISTRO% instance...
REM  --name needs a recent WSL, so update WSL first
wsl --update
wsl --install %SOURCE_DISTRO% --name %DISTRO%
if "%errorlevel%"=="0" goto :install_done
echo       First attempt failed, trying the direct download instead of the Store...
wsl --install %SOURCE_DISTRO% --name %DISTRO% --web-download
:install_done
REM  Check that the instance really exists before saying part 1 worked.
wsl -d %DISTRO% --exec true >nul 2>&1
if "%errorlevel%"=="0" goto :install_ok
echo.
echo ============================================================
echo  ERROR: %DISTRO% was NOT created. Read the messages above.
echo   - If Windows asked you to restart, restart and run this file again.
echo   - If the error mentions "--name", your WSL is too old. In an
echo     administrator terminal run:  wsl --update
echo     then check  wsl --version  and run this file again.
echo   - Otherwise send the error message above to your team.
echo  Your other WSL instances were not changed.
echo ============================================================
pause
exit /b 1
:install_ok
echo.
echo ============================================================
echo  PART 1 FINISHED. Do these steps in this order:
echo   1. If Windows asks you to restart, restart now.
echo   2. If Ubuntu did not already ask for a username above, open a
echo      terminal and run:  wsl -d CSE429-Ubuntu
echo   3. Create a Linux username and password when asked.
echo      Use lowercase letters only, and remember the password.
echo   4. Type  exit  to leave Ubuntu.
echo   5. Run this file - setup_windows.bat - again.
echo ============================================================
pause
exit /b 0

:distro_ready
echo       Updating WSL itself...
wsl --update
wsl --set-default-version 2 >nul 2>&1
REM make sure the distro runs as WSL 2, not WSL 1. No effect if it already does.
wsl --set-version %DISTRO% 2 >nul 2>&1
echo       %DISTRO% is installed and runs as WSL 2.

REM ---------------------------------------------------------------------------
echo.
echo [4/6] Checking that Ubuntu has a user account...
REM ---------------------------------------------------------------------------
wsl -d %DISTRO% -u root --exec getent passwd 1000 >nul 2>&1
if "%errorlevel%"=="0" goto :user_ok
echo.
echo  Ubuntu has no user yet. Open a terminal and run:  wsl -d CSE429-Ubuntu
echo  then create a username and password, type  exit  and run this file again.
pause
exit /b 1
:user_ok

REM ---------------------------------------------------------------------------
echo.
echo [5/6] Optional PyTorch...
REM ---------------------------------------------------------------------------
if defined WITH_TORCH goto :torch_decided
echo       PyTorch is only needed for the OPTIONAL Stage 9 - learned detector - and is about 1 GB.
choice /C YN /N /T 30 /D N /M "      Install PyTorch now? Y/N - default N after 30 s: "
if errorlevel 2 goto :torch_decided
set "WITH_TORCH=--with-torch"
:torch_decided
if defined WITH_TORCH echo       PyTorch: yes
if not defined WITH_TORCH echo       PyTorch: no - run "setup_windows.bat --with-torch" later if you need it.

REM ---------------------------------------------------------------------------
echo.
echo [6/6] Installing ROS 2 Jazzy, Gazebo Harmonic and the CV tools inside Ubuntu.
echo       This downloads several GB and takes about 20-60 minutes.
echo       Do not close this window. Do not let the PC sleep.
REM ---------------------------------------------------------------------------
REM Copy the script into Ubuntu through stdin (works for any folder name) and strip
REM Windows line endings in case Git or an editor converted the file to CRLF.
wsl -d %DISTRO% -u root --exec bash -c "tr -d '\r' > /tmp/setup_wsl.sh" < "%HERE%setup_wsl.sh"
if "%errorlevel%"=="0" goto :copied
echo ERROR: could not copy setup_wsl.sh into Ubuntu.
pause
exit /b 1
:copied
wsl -d %DISTRO% -u root --exec bash /tmp/setup_wsl.sh %WITH_TORCH%
if "%errorlevel%"=="0" goto :all_done
echo.
echo ============================================================
echo  The Ubuntu setup reported a problem. Read the messages above.
echo  The full log is inside Ubuntu at /var/log/cv_project_setup.log
echo  Common causes: no internet, VPN or proxy, not enough disk space.
echo  Fix it and run this file again - finished steps are skipped.
echo ============================================================
pause
exit /b 1

:all_done
echo.
echo ============================================================
echo  DONE. Stage 0 checks:
echo   1. Open a terminal and run:  wsl -d CSE429-Ubuntu
echo   2. Run:  cv_env_check
echo   3. Run:  gz sim shapes.sdf
echo      A Gazebo window with shapes must open.
echo   4. Run:  ros2 run demo_nodes_cpp talker
echo      and in a second Ubuntu window:  ros2 run demo_nodes_py listener
echo   5. In VS Code: F1, "WSL: Connect to WSL using Distro...", pick CSE429-Ubuntu, open ~/cse429-coop-vision
echo ============================================================
pause
exit /b 0

REM ---------------------------------------------------------------------------
REM  :winget_pkg  <id>  [extra winget options]
REM ---------------------------------------------------------------------------
:winget_pkg
winget list --id %1 -e --accept-source-agreements >nul 2>&1
if not "%errorlevel%"=="0" goto :winget_pkg_install
echo       %1 is already installed.
exit /b 0
:winget_pkg_install
echo       Installing %1 ...
winget install --id %1 -e --source winget --silent --accept-package-agreements --accept-source-agreements %~2
if "%errorlevel%"=="0" exit /b 0
if "%~2"=="" goto :winget_pkg_fail
winget install --id %1 -e --source winget --silent --accept-package-agreements --accept-source-agreements
if "%errorlevel%"=="0" exit /b 0
:winget_pkg_fail
echo       WARNING: %1 could not be installed. Install it by hand later, it is not critical.
exit /b 0
