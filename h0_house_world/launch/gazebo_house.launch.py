from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    world = PathJoinSubstitution([
        FindPackageShare('h0_house_world'), 'worlds', 'house_world.sdf'
    ])

    gazebo_launch = PathJoinSubstitution([
        FindPackageShare('gazebo_ros'), 'launch', 'gazebo.launch.py'
    ])

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gazebo_launch),
        launch_arguments={'world': world}.items()
    )

    return LaunchDescription([gazebo])

