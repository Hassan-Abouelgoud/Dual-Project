#!/usr/bin/env bash
# Prints "Key: value" lines describing this laptop, for the suitability report.
# Runs inside CSE429-Ubuntu; Windows-side info is read through WSL interop when available.

cpu=$(lscpu 2>/dev/null | sed -n 's/^Model name:[[:space:]]*//p' | head -1)
cores=$(nproc 2>/dev/null)
ram_wsl=$(free -g 2>/dev/null | awk '/^Mem:/{print $2" GB"}')
ram_win=$(powershell.exe -NoProfile -Command "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB)" 2>/dev/null | tr -d '\r')
gpu_win=$(powershell.exe -NoProfile -Command "(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ', '" 2>/dev/null | tr -d '\r')
if command -v glxinfo >/dev/null 2>&1; then
  renderer=$(glxinfo -B 2>/dev/null | sed -n 's/^OpenGL renderer string:[[:space:]]*//p')
else
  renderer="glxinfo missing (sudo apt install mesa-utils), or copy it from cv_env_check"
fi
case "$renderer" in
  *llvmpipe*) renderer="$renderer  <-- SOFTWARE RENDERING: update the GPU driver, then wsl --shutdown";;
esac

echo "CPU: ${cpu:-unknown} (${cores} threads visible to WSL)"
echo "RAM: ${ram_win:+${ram_win} GB in Windows, }${ram_wsl:-unknown} visible to WSL"
echo "GPU (Windows): ${gpu_win:-unknown}"
echo "OpenGL renderer (WSL): ${renderer:-unknown}"
echo "WSL distro: ${WSL_DISTRO_NAME:-unknown}, kernel $(uname -r)"
echo "ROS: ${ROS_DISTRO:-not sourced}; Gazebo: $(gz sim --versions 2>/dev/null | head -1 || echo unknown)"
