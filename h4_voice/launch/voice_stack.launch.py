from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        # TTS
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
        # ASR
        Node(
            package='h4_voice',
            executable='asr_node',
            name='asr_node',
            output='screen',
        ),
        # Intent
        Node(
            package='h1_mvp',
            executable='intent_node',
            name='intent_node',
            output='screen',
        ),
        # Task
        Node(
            package='h1_mvp',
            executable='task_node',
            name='task_node',
            output='screen',
        ),
    ])

