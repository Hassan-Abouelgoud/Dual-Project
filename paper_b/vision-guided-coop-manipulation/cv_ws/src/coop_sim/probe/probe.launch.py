"""Stage 0 probe world: Gazebo + ROS bridge.

Run from anywhere (no colcon build needed):

    ros2 launch <repo>/cv_ws/src/coop_sim/probe/probe.launch.py
    ros2 launch .../probe.launch.py gui:=false            # server only (faster)
    ros2 launch .../probe.launch.py render_engine:=ogre   # if ogre2 shows a black window
"""
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, LogInfo
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HERE = Path(__file__).resolve().parent
WORLD = str(HERE / "probe.sdf")
BRIDGE = str(HERE / "probe_bridge.yaml")


def generate_launch_description():
    gui = LaunchConfiguration("gui")
    engine = LaunchConfiguration("render_engine")

    # Server and window are separate processes: under WSLg the window sometimes fails
    # to get an OpenGL context and aborts, and this way the simulation keeps running.
    # --headless-rendering lets the cameras render (on the GPU) without a display.
    gz_server = ExecuteProcess(
        cmd=["gz", "sim", "-r", "-s", "--headless-rendering", "--render-engine", engine, WORLD],
        output="screen")
    gz_gui = ExecuteProcess(
        cmd=["gz", "sim", "-g", "--render-engine", engine],
        output="screen", condition=IfCondition(gui))

    bridge = Node(
        package="ros_gz_bridge", executable="parameter_bridge", name="probe_bridge",
        parameters=[{"config_file": BRIDGE, "use_sim_time": True}],
        output="screen")

    return LaunchDescription([
        DeclareLaunchArgument("gui", default_value="true"),
        DeclareLaunchArgument("render_engine", default_value="ogre2"),
        LogInfo(msg=f"Probe world: {WORLD}"),
        gz_server, gz_gui, bridge,
    ])
