#!/usr/bin/env bash
# =============================================================================
# CSE 429 CV project - Ubuntu 24.04 (WSL2) setup
# Runs inside Ubuntu as root. Normally called by setup_windows.bat, but it can
# also be run by hand:   sudo bash setup_wsl.sh [--with-torch]
#
# Installs:
#   - ROS 2 Jazzy (desktop) + developer tools (colcon, rosdep, vcstool)
#   - Gazebo Harmonic through the official ROS vendor packages (ros-jazzy-ros-gz)
#   - ROS <-> Gazebo glue: bridge, ros2_control, gz_ros2_control, xacro, ...
#   - Computer vision + analysis stack: OpenCV, cv_bridge, image_geometry,
#     NumPy, SciPy, pandas, matplotlib, scikit-learn, scikit-image, ...
#   - Optional (--with-torch): PyTorch CPU in a venv, for the optional Stage 9
#   - A check command:  cv_env_check
#
# Safe to run more than once. Full log: /var/log/cv_project_setup.log
# =============================================================================
set -Eeo pipefail
export DEBIAN_FRONTEND=noninteractive

WITH_TORCH=0
for arg in "$@"; do
    case "$arg" in
        --with-torch) WITH_TORCH=1 ;;
        *) echo "Unknown option: $arg (only --with-torch is supported)"; exit 2 ;;
    esac
done

LOG=/var/log/cv_project_setup.log
touch "$LOG"
exec > >(tee -a "$LOG") 2>&1
trap 'echo; echo "ERROR at line $LINENO while running: $BASH_COMMAND"; echo "Full log: $LOG"; echo "Fix the problem (usually internet or disk space) and run the setup again."' ERR

step() { echo; echo "=================================================================="; echo "== $*"; echo "=================================================================="; }

APT_OPTS=(-y -o DPkg::Lock::Timeout=600)
apt_retry() {
    # apt_retry install pkg1 pkg2 ...   (retries 3 times, network hiccups are common)
    local i
    for i in 1 2 3; do
        if apt-get "${APT_OPTS[@]}" "$@"; then return 0; fi
        echo "apt-get $1 failed (attempt $i/3). Retrying in 15 s..."
        sleep 15
        apt-get "${APT_OPTS[@]}" update || true
    done
    return 1
}
# Install optional packages one by one; a missing one only prints a warning.
apt_optional() {
    local p
    for p in "$@"; do
        if apt-cache show "$p" >/dev/null 2>&1; then
            apt-get "${APT_OPTS[@]}" install "$p" || echo "WARNING: could not install optional package $p"
        else
            echo "WARNING: optional package $p is not available, skipped"
        fi
    done
}

# ----------------------------------------------------------------------------
step "0/9 Checks"
# ----------------------------------------------------------------------------
if [ "$(id -u)" -ne 0 ]; then echo "ERROR: run as root (sudo bash setup_wsl.sh)"; exit 1; fi
. /etc/os-release
if [ "${VERSION_ID:-}" != "24.04" ]; then
    echo "ERROR: this script is for Ubuntu 24.04 (found: ${PRETTY_NAME:-unknown})."
    exit 1
fi
ARCH=$(dpkg --print-architecture)
case "$ARCH" in amd64|arm64) ;; *) echo "ERROR: unsupported CPU architecture $ARCH"; exit 1 ;; esac
FREE_GB=$(df --output=avail -BG / | tail -1 | tr -dc '0-9')
echo "Ubuntu ${VERSION_ID} (${ARCH}), free disk space: ${FREE_GB} GB"
if [ "${FREE_GB:-0}" -lt 15 ]; then
    echo "ERROR: at least 15 GB of free space is needed inside WSL (about 20 GB recommended)."
    exit 1
fi
USER_NAME=$(getent passwd 1000 | cut -d: -f1 || true)
if [ -z "$USER_NAME" ]; then
    echo "ERROR: no normal Linux user found. Run 'wsl -d CSE429-Ubuntu' once, create a user, then run again."
    exit 1
fi
USER_HOME=$(getent passwd "$USER_NAME" | cut -d: -f6)
echo "Linux user: $USER_NAME ($USER_HOME)"

# ----------------------------------------------------------------------------
step "1/9 Base system, locale and tools"
# ----------------------------------------------------------------------------
apt_retry update
apt_retry install software-properties-common curl wget gnupg lsb-release ca-certificates \
    locales git git-lfs build-essential cmake pkg-config unzip htop nano
locale-gen en_US en_US.UTF-8 >/dev/null
update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
add-apt-repository -y universe

# ----------------------------------------------------------------------------
step "2/9 ROS 2 package source"
# ----------------------------------------------------------------------------
# An old manual ros2.list (other install guides) conflicts with ros2-apt-source.
if [ -f /etc/apt/sources.list.d/ros2.list ]; then
    echo "Removing old /etc/apt/sources.list.d/ros2.list (replaced by ros2-apt-source)"
    rm -f /etc/apt/sources.list.d/ros2.list
fi
if dpkg -s ros2-apt-source >/dev/null 2>&1; then
    echo "ros2-apt-source already installed."
else
    VER=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest 2>/dev/null \
          | grep -F '"tag_name"' | awk -F'"' '{print $4}' || true)
    if [ -z "$VER" ]; then
        # Fallback without the GitHub API (avoids its rate limit): follow the 'latest' redirect.
        VER=$(curl -fsSLI -o /dev/null -w '%{url_effective}' \
              https://github.com/ros-infrastructure/ros-apt-source/releases/latest | sed 's#.*/##' || true)
    fi
    if [ -z "$VER" ] || [ "$VER" = "latest" ]; then
        echo "ERROR: could not find the ros-apt-source version. Check the internet connection and run again."
        exit 1
    fi
    echo "ros-apt-source version: $VER"
    curl -fL --retry 3 -o /tmp/ros2-apt-source.deb \
        "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${VER}/ros2-apt-source_${VER}.${UBUNTU_CODENAME:-noble}_all.deb"
    apt_retry install /tmp/ros2-apt-source.deb
fi
if [ -f /etc/apt/sources.list.d/gazebo-stable.list ]; then
    echo "NOTE: the OSRF Gazebo source from the previous script is present. It is no longer needed"
    echo "      (Gazebo Harmonic now comes from the ROS vendor packages). It is left in place, harmless."
fi
apt_retry update
apt_retry upgrade

# ----------------------------------------------------------------------------
step "3/9 ROS 2 Jazzy desktop + developer tools"
# ----------------------------------------------------------------------------
apt_retry install ros-jazzy-desktop ros-dev-tools

# ----------------------------------------------------------------------------
step "4/9 Gazebo Harmonic (ROS vendor packages) and ROS-Gazebo integration"
# ----------------------------------------------------------------------------
# For ROS 2 Jazzy the recommended Gazebo is Harmonic, shipped by ros-jazzy-ros-gz.
apt_retry install \
    ros-jazzy-ros-gz \
    ros-jazzy-gz-ros2-control \
    ros-jazzy-ros2-control ros-jazzy-ros2-controllers \
    ros-jazzy-xacro ros-jazzy-robot-state-publisher \
    ros-jazzy-joint-state-publisher ros-jazzy-joint-state-publisher-gui \
    ros-jazzy-teleop-twist-keyboard

# ----------------------------------------------------------------------------
step "5/9 ROS computer vision, recording and visualisation packages"
# ----------------------------------------------------------------------------
apt_retry install \
    ros-jazzy-cv-bridge ros-jazzy-vision-opencv ros-jazzy-image-geometry \
    ros-jazzy-image-transport ros-jazzy-image-transport-plugins \
    ros-jazzy-rosbag2 ros-jazzy-rosbag2-storage-mcap \
    ros-jazzy-rqt-image-view ros-jazzy-rqt-graph ros-jazzy-rqt-plot \
    ros-jazzy-tf2-tools ros-jazzy-message-filters
apt_optional ros-jazzy-tf-transformations ros-jazzy-plotjuggler-ros

# ----------------------------------------------------------------------------
step "6/9 Python computer vision and analysis stack"
# ----------------------------------------------------------------------------
# Use the apt OpenCV (python3-opencv) so it matches cv_bridge.
# Do NOT 'pip install opencv-python' system-wide: it conflicts with cv_bridge.
apt_retry install \
    python3-pip python3-venv python3-dev \
    python3-opencv python3-numpy python3-scipy python3-pandas python3-matplotlib \
    python3-sklearn python3-skimage python3-yaml python3-pytest python3-tqdm \
    python3-transforms3d python3-pil \
    ffmpeg mesa-utils x11-apps
apt_optional python3-seaborn python3-statsmodels jupyter-notebook

# ----------------------------------------------------------------------------
step "7/9 Optional: PyTorch (CPU) for Stage 9"
# ----------------------------------------------------------------------------
VENV="$USER_HOME/venvs/cv_torch"
if [ "$WITH_TORCH" -eq 1 ]; then
    if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import torch" 2>/dev/null; then
        echo "PyTorch venv already present: $VENV"
    else
        # --system-site-packages so rclpy, cv2 and cv_bridge stay importable inside the venv.
        su - "$USER_NAME" -c "python3 -m venv --system-site-packages '$VENV'"
        su - "$USER_NAME" -c "'$VENV/bin/pip' install --upgrade pip"
        su - "$USER_NAME" -c "'$VENV/bin/pip' install torch torchvision --index-url https://download.pytorch.org/whl/cpu"
    fi
    echo "Activate it with:  source ~/venvs/cv_torch/bin/activate"
else
    echo "Skipped (run with --with-torch, or answer Y in setup_windows.bat, if you do Stage 9)."
fi

# ----------------------------------------------------------------------------
step "8/9 User environment, rosdep, workspace"
# ----------------------------------------------------------------------------
BASHRC="$USER_HOME/.bashrc"
touch "$BASHRC"
# remove the single line added by the previous version of this script
sed -i '\#^source /opt/ros/jazzy/setup.bash$#d' "$BASHRC"
# remove an older copy of our block, then write the current one
sed -i '/# >>> cse429 cv project >>>/,/# <<< cse429 cv project <<</d' "$BASHRC"
cat >> "$BASHRC" <<'EOF'
# >>> cse429 cv project >>>
source /opt/ros/jazzy/setup.bash
# the project's repository (git clone it here); its workspace is cv_ws/ inside it
export CSE429_REPO="$HOME/cse429-coop-vision"
[ -f "$CSE429_REPO/cv_ws/install/setup.bash" ] && source "$CSE429_REPO/cv_ws/install/setup.bash"
[ -f /usr/share/colcon_argcomplete/hook/colcon-argcomplete.bash ] && source /usr/share/colcon_argcomplete/hook/colcon-argcomplete.bash
# keep ROS 2 traffic on this machine only (no cross-talk between team laptops)
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
# Gazebo transport inside WSL2 is most reliable on the loopback interface
export GZ_IP=127.0.0.1
# models and worlds of the project
export GZ_SIM_RESOURCE_PATH="$CSE429_REPO/cv_ws/src/coop_sim/models${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"
# <<< cse429 cv project <<<
EOF
chown "$USER_NAME":"$USER_NAME" "$BASHRC"

if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
    rosdep init || echo "WARNING: rosdep init failed (run 'sudo rosdep init' later)"
fi
su - "$USER_NAME" -c "rosdep update --rosdistro jazzy" || echo "WARNING: rosdep update failed (run 'rosdep update' later)"

su - "$USER_NAME" -c "mkdir -p ~/cv_data"

# ----------------------------------------------------------------------------
step "9/9 Install the check command and verify"
# ----------------------------------------------------------------------------
cat > /usr/local/bin/cv_env_check <<'EOF'
#!/usr/bin/env bash
# Stage 0 environment check for the CSE 429 CV project.
set +u
source /opt/ros/jazzy/setup.bash
PASS=0; FAIL=0
ok()   { echo "  [ OK ] $1"; PASS=$((PASS+1)); }
bad()  { echo "  [FAIL] $1"; FAIL=$((FAIL+1)); }
chk()  { local name="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi; }
echo "== CSE 429 CV project: environment check =="
chk "ROS_DISTRO is jazzy"            test "$ROS_DISTRO" = "jazzy"
chk "ros2 command"                   command -v ros2
chk "Gazebo (gz sim --version)"      gz sim --version
for p in ros_gz_bridge ros_gz_sim ros_gz_image gz_ros2_control cv_bridge image_geometry xacro rosbag2_storage_mcap; do
    chk "ROS package $p"             ros2 pkg prefix "$p"
done
chk "Python: rclpy cv_bridge cv2 numpy scipy pandas matplotlib sklearn skimage yaml" \
    python3 -c "import rclpy, cv_bridge, cv2, numpy, scipy, pandas, matplotlib, sklearn, skimage, yaml, image_geometry"
echo "  OpenCV version: $(python3 -c 'import cv2; print(cv2.__version__)' 2>/dev/null)"
echo "  Gazebo version: $(gz sim --version 2>/dev/null | head -n 1)"
if [ -x "$HOME/venvs/cv_torch/bin/python" ]; then
    chk "Optional PyTorch venv"      "$HOME/venvs/cv_torch/bin/python" -c "import torch, torchvision"
fi
if [ -n "$DISPLAY$WAYLAND_DISPLAY" ]; then
    ok "GUI display available (WSLg)"
    R=$(glxinfo -B 2>/dev/null | grep -i "OpenGL renderer" | cut -d: -f2- | sed 's/^ *//')
    echo "  OpenGL renderer: ${R:-unknown}"
    case "$R" in
        *llvmpipe*|*softpipe*|"") echo "  WARNING: software rendering. Gazebo cameras will be slow. Update the GPU driver on Windows, then run 'wsl --shutdown' and try again." ;;
    esac
else
    echo "  [WARN] no GUI display found. Run 'wsl -d CSE429-Ubuntu' in a terminal and run cv_env_check there."
    echo "         If it is still missing, run 'wsl --update' and 'wsl --shutdown' in Windows."
fi
echo "== $PASS passed, $FAIL failed =="
[ "$FAIL" -eq 0 ]
EOF
chmod +x /usr/local/bin/cv_env_check

echo
# 'su' without '-' keeps DISPLAY/WAYLAND_DISPLAY from WSLg
su "$USER_NAME" -c 'cd "$HOME" && cv_env_check' || { echo "Some checks failed - see above."; exit 1; }

trap - ERR
echo
echo "Setup finished. Log: $LOG"
