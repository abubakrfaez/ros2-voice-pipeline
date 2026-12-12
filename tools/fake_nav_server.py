#!/usr/bin/env python3
"""Stand-in for Nav2 in tests: a navigate_to_pose action server with no robot.

It accepts every goal, waits `travel_time` seconds, and reports success.
A cancel request ends the goal as canceled. Use it to test the task node's
navigation path on a machine where Nav2 and a simulated robot are not running.
"""
import time

import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node

from nav2_msgs.action import NavigateToPose


class FakeNavServer(Node):
    def __init__(self):
        super().__init__('fake_nav_server')
        self.declare_parameter('travel_time', 3.0)
        self.server = ActionServer(
            self, NavigateToPose, 'navigate_to_pose',
            execute_callback=self.execute,
            goal_callback=lambda goal: GoalResponse.ACCEPT,
            cancel_callback=lambda goal_handle: CancelResponse.ACCEPT,
            callback_group=ReentrantCallbackGroup())
        self.get_logger().info('fake navigate_to_pose server ready')

    def execute(self, goal_handle):
        p = goal_handle.request.pose.pose.position
        frame = goal_handle.request.pose.header.frame_id
        self.get_logger().info(f'goal: x={p.x:.2f} y={p.y:.2f} frame={frame}')
        end = time.time() + float(self.get_parameter('travel_time').value)
        while time.time() < end:
            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
                self.get_logger().info('goal canceled')
                return NavigateToPose.Result()
            time.sleep(0.1)
        goal_handle.succeed()
        self.get_logger().info('goal reached')
        return NavigateToPose.Result()


def main():
    rclpy.init()
    node = FakeNavServer()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
