from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='h1_mvp',
            executable='intent_node',
            name='intent_node',
            parameters=[{'initial_intent': ''}],
            output='screen'
        ),
        Node(
            package='h1_mvp',
            executable='task_node',
            name='task_node',
            output='screen'
        ),
        Node(
            package='h1_mvp',
            executable='vision_node',
            name='vision_node',
            parameters=[{
                'period_sec': 1.0,
                'frames': ['person,chair', 'cup,person', 'chair', '', 'bottle,book', 'tv,remote', 'cup']
            }],
            output='screen'
        ),
    ])
