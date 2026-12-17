from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    args = [
        DeclareLaunchArgument('detector', default_value='yolov10',
                              description='yolov10 or placeholder'),
        DeclareLaunchArgument('model', default_value='yolov10n.pt',
                              description='YOLO weights; a bare name resolves to the workspace root'),
        DeclareLaunchArgument('conf', default_value='0.25',
                              description='confidence threshold'),
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='true when running against Gazebo'),
        DeclareLaunchArgument('image_topic', default_value='/camera/image_raw'),
        DeclareLaunchArgument('output_topic', default_value='/detections/image'),
    ]

    node = Node(
        package='paper_a_detector',
        executable='detector_node',
        name='detector_node',
        output='screen',
        parameters=[{
            'detector': ParameterValue(LaunchConfiguration('detector'), value_type=str),
            'model': ParameterValue(LaunchConfiguration('model'), value_type=str),
            'conf': ParameterValue(LaunchConfiguration('conf'), value_type=float),
            'use_sim_time': ParameterValue(LaunchConfiguration('use_sim_time'),
                                           value_type=bool),
            'image_topic': LaunchConfiguration('image_topic'),
            'output_topic': LaunchConfiguration('output_topic'),
        }],
    )

    return LaunchDescription(args + [node])
