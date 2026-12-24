"""Stage 1 simulation: world, cylinder, two robots, bridge, state publishers.

    ros2 launch coop_sim sim.launch.py              # with the Gazebo window
    ros2 launch coop_sim sim.launch.py gui:=false   # server only (official trials)
    ros2 launch coop_sim sim.launch.py seed:=3      # seed of the camera noise (the runner sets it per trial)

The robots start parked at the nominal start pose. Call reset_trial()
(ros2 run coop_task reset_trial) before every trial: it also detaches the cylinder.
"""
from pathlib import Path

import xacro
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

SHARE = Path(get_package_share_directory("coop_sim"))
PARAMS = SHARE / "config" / "env_params.yaml"
P = yaml.safe_load(PARAMS.read_text())
WORLD = P["world"]["name"]


def create(name, x, y, z, yaw, *source):
    return Node(package="ros_gz_sim", executable="create", name=f"spawn_{name}", output="screen",
                arguments=["-world", WORLD, "-name", name, "-x", str(x), "-y", str(y),
                           "-z", str(z), "-Y", str(yaw), *source])


def generate_launch_description():
    # Server and window are separate processes (D6).
    server = ExecuteProcess(cmd=["gz", "sim", "-r", "-s", "--headless-rendering",
                                 str(SHARE / "worlds" / "coop.sdf")], output="screen")
    window = ExecuteProcess(cmd=["gz", "sim", "-g"], output="screen",
                            condition=IfCondition(LaunchConfiguration("gui")))
    bridge = Node(package="ros_gz_bridge", executable="parameter_bridge", name="coop_bridge",
                  output="screen",
                  arguments=[f"/world/{WORLD}/set_pose@ros_gz_interfaces/srv/SetEntityPose",
                             f"/world/{WORLD}/control@ros_gz_interfaces/srv/ControlWorld"],
                  parameters=[{"config_file": str(SHARE / "config" / "bridge.yaml"),
                               "use_sim_time": True}])

    spawn_cylinder = create("cylinder", 0, 0, P["cylinder"]["z"], 0,
                            "-file", str(SHARE / "models" / "cylinder" / "model.sdf"))
    robots, publishers = [], []
    seed = ParameterValue(LaunchConfiguration("seed"), value_type=int)
    for ns in ("r1", "r2"):
        urdf = xacro.process_file(str(SHARE / "urdf" / "robot.urdf.xacro"), mappings={
            "ns": ns, "attach": str(ns == "r1").lower(), "params": str(PARAMS)}).toxml()
        publishers.append(Node(
            package="robot_state_publisher", executable="robot_state_publisher", namespace=ns,
            output="screen", parameters=[{"robot_description": urdf, "use_sim_time": True}]))
        publishers.append(Node(package="coop_task", executable="image_degrader", namespace=ns, output="screen",
                               parameters=[{"seed": seed, "use_sim_time": True}]))
        s = P["start_pose"][ns]
        robots.append(create(ns, s["x"], s["y"], 0.001, s["yaw"],
                             "-topic", f"/{ns}/robot_description"))

    return LaunchDescription([
        DeclareLaunchArgument("gui", default_value="true"),
        DeclareLaunchArgument("seed", default_value="0"),
        server, window, bridge, *publishers, spawn_cylinder,
        # r1's DetachableJoint looks for the cylinder, so spawn the robots after it
        RegisterEventHandler(OnProcessExit(target_action=spawn_cylinder, on_exit=robots)),
    ])
