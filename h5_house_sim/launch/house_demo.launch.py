"""The pipeline with the house simulator: type "go to kitchen" into the window and watch the robot go.

    ros2 launch h5_house_sim house_demo.launch.py

Starts the intent node, the task node, the scripted vision node, the place
server and the simulator. Closing the window stops them all.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    places = os.path.join(get_package_share_directory('h3_place_server'), 'config', 'places.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='false: run without the window'),
        DeclareLaunchArgument('time_scale', default_value='1.0', description='2.0 lets the robot move twice as fast'),
        DeclareLaunchArgument('snapshot_file', default_value='',
                              description='if set, the window is also saved there as a picture once a second'),
        Node(package='h1_mvp', executable='intent_node', name='intent_node', output='screen'),
        Node(package='h1_mvp', executable='task_node', name='task_node', output='screen'),
        # The vision node logs its detections once a second. Only its warnings are let through.
        Node(package='h1_mvp', executable='vision_node', name='vision_node', output='screen',
             arguments=['--ros-args', '--log-level', 'warn']),
        Node(package='h3_place_server', executable='place_server_node', name='place_server',
             parameters=[places], output='screen'),
        Node(package='h5_house_sim', executable='house_sim', name='house_sim', output='screen',
             parameters=[{
                 'gui': ParameterValue(LaunchConfiguration('gui'), value_type=bool),
                 'time_scale': ParameterValue(LaunchConfiguration('time_scale'), value_type=float),
                 'snapshot_file': ParameterValue(LaunchConfiguration('snapshot_file'), value_type=str),
             }],
             on_exit=Shutdown()),
    ])
