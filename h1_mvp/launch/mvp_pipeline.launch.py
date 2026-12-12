from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='h4_voice',
            executable='asr_node',
            name='asr_node',
            output='screen',
        ),
        Node(
            package='h1_mvp',
            executable='intent_node',
            name='intent_node',
            output='screen',
        ),
        Node(
            package='h1_mvp',
            executable='vision_node',
            name='vision_node',
            output='screen',
        ),
        Node(
            package='h1_mvp',
            executable='task_node',
            name='task_node',
            output='screen',
        ),
    ])


