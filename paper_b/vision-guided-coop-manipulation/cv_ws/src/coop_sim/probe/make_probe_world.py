#!/usr/bin/env python3
"""Generate the Stage 0 probe world (task 0.4) and the shared parameter file.

This is a throwaway test world, not the final one. It exists only to prove the
capabilities C1-C10 of the suitability report. Run it again after changing a
number below; it rewrites probe.sdf and probe_params.yaml next to this file.

    python3 make_probe_world.py

Layout (top view, world frame, metres):

    robot2 at (0, +1.4) facing -y
         |
    [pipe end, red rim]  y = +0.6
    [blue stripe]        y = +0.45
       ...pipe on support box, axis along y...
    [blue stripe]        y = -0.45
    [pipe end, red rim]  y = -0.6
         |
    robot1 at (0, -1.4) facing +y
"""
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORLD = "probe"

# --- camera (decision D2) -------------------------------------------------
IMG_W, IMG_H, RATE_HZ = 1280, 720, 15
HFOV = 1.047  # rad, placeholder until Stage 1

# --- labels (decision D3) -------------------------------------------------
LBL_BODY, LBL_STRIPE, LBL_RIM, LBL_SUPPORT = 1, 10, 20, 30

# --- object ---------------------------------------------------------------
PIPE_R, PIPE_L, PIPE_MASS = 0.04, 1.2, 0.5
STRIPE_R, STRIPE_W, STRIPE_Y = 0.0415, 0.06, 0.45   # band centre at |y| = 0.45
RIM_R, RIM_T = 0.042, 0.006                          # red end disk
SUPPORT = (0.30, 1.00, 0.20)                         # box under the pipe
PIPE_Z = round(SUPPORT[2] + PIPE_R, 4)                # pipe axis height

# --- robot ----------------------------------------------------------------
BOT = (0.32, 0.24, 0.15)          # body box (RoboMaster EP footprint)
BOT_MASS = 3.0
CAM_XYZ = (0.17, 0.0, 0.40)       # camera in robot frame (z from ground)
CAM_PITCH = 0.12                  # rad, looking slightly down
ROBOTS = {"robot1": (0.0, -1.4, math.pi / 2), "robot2": (0.0, 1.4, -math.pi / 2)}

WHITE = "1 1 1 1"
BLUE = "0 0 1 1"
RED = "1 0 0 1"
GREY = "0.5 0.5 0.5 1"


def label(n):
    return (f'<plugin filename="gz-sim-label-system" name="gz::sim::systems::Label">'
            f'<label>{n}</label></plugin>')


def material(rgba):
    return (f"<material><ambient>{rgba}</ambient><diffuse>{rgba}</diffuse>"
            f"<specular>0.1 0.1 0.1 1</specular></material>")


def cyl_visual(name, pose, r, l, rgba, lbl):
    return f"""
        <visual name="{name}">
          <pose>{pose}</pose>
          <geometry><cylinder><radius>{r}</radius><length>{l}</length></cylinder></geometry>
          {material(rgba)}
          {label(lbl)}
        </visual>"""


def pipe_model():
    roll = "1.5707963"
    visuals = cyl_visual("body", f"0 0 0 {roll} 0 0", PIPE_R, PIPE_L, WHITE, LBL_BODY)
    for s, tag in ((-1, "a"), (1, "b")):
        visuals += cyl_visual(f"stripe_{tag}", f"0 {s*STRIPE_Y} 0 {roll} 0 0",
                              STRIPE_R, STRIPE_W, BLUE, LBL_STRIPE)
        visuals += cyl_visual(f"rim_{tag}", f"0 {s*PIPE_L/2} 0 {roll} 0 0",
                              RIM_R, RIM_T, RED, LBL_RIM)
    m, r, l = PIPE_MASS, PIPE_R, PIPE_L
    i_axis = m * r * r                      # thin-walled tube about its axis
    i_trans = m * (6 * r * r + l * l) / 12  # about a transverse axis
    return f"""
    <model name="pipe">
      <pose>0 0 {PIPE_Z} 0 0 0</pose>
      <link name="link">
        <inertial>
          <mass>{m}</mass>
          <inertia><ixx>{i_trans:.5f}</ixx><iyy>{i_axis:.5f}</iyy><izz>{i_trans:.5f}</izz>
                   <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="collision">
          <pose>0 0 0 {roll} 0 0</pose>
          <geometry><cylinder><radius>{r}</radius><length>{l}</length></cylinder></geometry>
        </collision>{visuals}
      </link>{pose_publisher()}
    </model>"""


def support_model():
    sx, sy, sz = SUPPORT
    return f"""
    <model name="support">
      <static>true</static>
      <pose>0 0 {sz/2} 0 0 0</pose>
      <link name="link">
        <collision name="collision"><geometry><box><size>{sx} {sy} {sz}</size></box></geometry></collision>
        <visual name="visual">
          <geometry><box><size>{sx} {sy} {sz}</size></box></geometry>
          {material("0.55 0.4 0.25 1")}
          {label(LBL_SUPPORT)}
        </visual>
      </link>
    </model>"""


def pose_publisher():
    """True model pose with name and sim-time stamp (C4). The bridged
    dynamic_pose topic loses both, so each moving model publishes its own."""
    return """
      <plugin filename="gz-sim-pose-publisher-system" name="gz::sim::systems::PosePublisher">
        <publish_model_pose>true</publish_model_pose>
        <publish_link_pose>false</publish_link_pose>
        <publish_nested_model_pose>false</publish_nested_model_pose>
        <use_pose_vector_msg>true</use_pose_vector_msg>
        <update_frequency>50</update_frequency>
      </plugin>"""


def camera_sensors(name):
    cx, cy, cz = CAM_XYZ
    z_local = cz - BOT[2] / 2  # link origin sits at half body height
    pose = f"{cx} {cy} {z_local} 0 {CAM_PITCH} 0"
    cam = f"""<horizontal_fov>{HFOV}</horizontal_fov>
            <image><width>{IMG_W}</width><height>{IMG_H}</height><format>R8G8B8</format></image>
            <clip><near>0.05</near><far>20</far></clip>"""
    return f"""
        <sensor name="rgb" type="camera">
          <pose>{pose}</pose>
          <always_on>true</always_on>
          <update_rate>{RATE_HZ}</update_rate>
          <visualize>false</visualize>
          <topic>/{name}/camera/image</topic>
          <camera>
            <camera_info_topic>/{name}/camera/camera_info</camera_info_topic>
            {cam}
          </camera>
        </sensor>
        <sensor name="seg" type="segmentation">
          <pose>{pose}</pose>
          <always_on>true</always_on>
          <update_rate>{RATE_HZ}</update_rate>
          <visualize>false</visualize>
          <topic>/{name}/seg</topic>
          <camera>
            <segmentation_type>semantic</segmentation_type>
            {cam}
          </camera>
        </sensor>"""


def robot_model(name, x, y, yaw, detachable):
    bx, by, bz = BOT
    m = BOT_MASS
    ixx, iyy, izz = m*(by*by+bz*bz)/12, m*(bx*bx+bz*bz)/12, m*(bx*bx+by*by)/12
    cz = CAM_XYZ[2] - bz / 2
    joint = ""
    if detachable:
        joint = f"""
      <plugin filename="gz-sim-detachable-joint-system" name="gz::sim::systems::DetachableJoint">
        <parent_link>base</parent_link>
        <child_model>pipe</child_model>
        <child_link>link</child_link>
        <attach_topic>/{name}/attach</attach_topic>
        <detach_topic>/{name}/detach</detach_topic>
        <output_topic>/{name}/attach_state</output_topic>
      </plugin>"""
    return f"""
    <model name="{name}">
      <pose>{x} {y} {bz/2 + 0.001} 0 0 {yaw}</pose>
      <link name="base">
        <inertial>
          <mass>{m}</mass>
          <inertia><ixx>{ixx:.4f}</ixx><iyy>{iyy:.4f}</iyy><izz>{izz:.4f}</izz>
                   <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
        </inertial>
        <collision name="collision">
          <geometry><box><size>{bx} {by} {bz}</size></box></geometry>
          <surface><friction><ode><mu>0.05</mu><mu2>0.05</mu2></ode></friction></surface>
        </collision>
        <visual name="body">
          <geometry><box><size>{bx} {by} {bz}</size></box></geometry>
          {material(GREY)}
        </visual>
        <visual name="mast">
          <pose>{CAM_XYZ[0] - 0.02} 0 {cz/2 + bz/4} 0 0 0</pose>
          <geometry><box><size>0.03 0.03 {cz - bz/2}</size></box></geometry>
          {material("0.2 0.2 0.2 1")}
        </visual>{camera_sensors(name)}
      </link>
      <plugin filename="gz-sim-velocity-control-system" name="gz::sim::systems::VelocityControl"/>{pose_publisher()}{joint}
    </model>"""


def world():
    robots = "".join(robot_model(n, x, y, yaw, detachable=(n == "robot1"))
                     for n, (x, y, yaw) in ROBOTS.items())
    return f"""<?xml version="1.0"?>
<!-- GENERATED by make_probe_world.py. Edit the script, not this file. -->
<sdf version="1.9">
  <world name="{WORLD}">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>

    <scene>
      <ambient>0.4 0.4 0.4 1</ambient>
      <background>0.7 0.7 0.7 1</background>
      <grid>false</grid>
    </scene>

    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.8 0.8 0.8 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <intensity>1.0</intensity>
      <direction>-0.5 0.1 -0.9</direction>
    </light>

    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="collision"><geometry><plane><normal>0 0 1</normal><size>20 20</size></plane></geometry></collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>20 20</size></plane></geometry>
          {material("0.8 0.8 0.8 1")}
        </visual>
      </link>
    </model>
{support_model()}
{pipe_model()}
{robots}
  </world>
</sdf>
"""


def params_yaml():
    lines = [
        "# GENERATED by make_probe_world.py. Read by the C1-C10 checks.",
        f"world: {WORLD}",
        f"image: {{width: {IMG_W}, height: {IMG_H}, rate_hz: {RATE_HZ}, hfov: {HFOV}}}",
        f"labels: {{body: {LBL_BODY}, stripe: {LBL_STRIPE}, rim: {LBL_RIM}, support: {LBL_SUPPORT}}}",
        f"pipe: {{radius: {PIPE_R}, length: {PIPE_L}, z: {PIPE_Z}, rim_thickness: {RIM_T}}}",
        f"camera_in_robot: {{x: {CAM_XYZ[0]}, y: {CAM_XYZ[1]}, z: {CAM_XYZ[2]}, pitch: {CAM_PITCH}}}",
        f"robot_base_z: {BOT[2]/2 + 0.001}",
        "robots:",
    ]
    for n, (x, y, yaw) in ROBOTS.items():
        lines.append(f"  {n}: {{x: {x}, y: {y}, yaw: {yaw}}}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (HERE / "probe.sdf").write_text(world())
    (HERE / "probe_params.yaml").write_text(params_yaml())
    print("wrote", HERE / "probe.sdf", "and", HERE / "probe_params.yaml")
