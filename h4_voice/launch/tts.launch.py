from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='h4_voice',
            executable='tts_node',
            name='tts_node',
            output='screen',
            parameters=[{
                'enabled': True,
                'auto_bind': True,
                'rate': 180,
                'volume': 1.0,
                'voice': ''
            }]
        ),
    ])

