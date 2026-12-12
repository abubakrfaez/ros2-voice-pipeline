#!/usr/bin/env python3
"""A small robot simulator for the house. It stands in for Nav2 and a robot.

The node offers the navigate_to_pose action, as Nav2 does. For each goal it
plans a path through the house and moves a round robot along it, and a window
shows the house from above with the robot on its way. A goal that cannot be
reached is refused. A newer goal replaces the one that is under way.

The floor plan is read from the Gazebo world file of h0_house_world, and the
named places from the parameter file of the place server.
"""
import math
import os
import threading
import time
from collections import deque

import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String

from h5_house_sim.house_map import HouseMap, load_places, path_length, place_name
from h5_house_sim.house_robot import Robot

LABELS = {'/commands': 'typed', '/asr/text': 'heard', '/intent_slot': 'intent', '/task_event': 'task'}
TICK = 0.05  # seconds of robot time per step


class HouseSim(Node):
    def __init__(self):
        super().__init__('house_sim')
        self.declare_parameter('world_file', '')        # default: the world of h0_house_world
        self.declare_parameter('places_file', '')       # default: the places of h3_place_server
        self.declare_parameter('start_place', 'charging_station')
        self.declare_parameter('robot_radius', 0.18)    # m
        self.declare_parameter('max_speed', 0.5)        # m/s
        self.declare_parameter('turn_rate', 1.8)        # rad/s
        self.declare_parameter('time_scale', 1.0)       # 2.0 lets the robot move twice as fast
        self.declare_parameter('gui', True)             # False: no window
        self.declare_parameter('snapshot_file', '')     # if set, the window is saved there as a picture once a second

        world_file = str(self.get_parameter('world_file').value) or os.path.join(
            get_package_share_directory('h0_house_world'), 'worlds', 'house_world.sdf')
        places_file = str(self.get_parameter('places_file').value) or os.path.join(
            get_package_share_directory('h3_place_server'), 'config', 'places.yaml')
        self.time_scale = max(0.1, float(self.get_parameter('time_scale').value))
        self.gui = bool(self.get_parameter('gui').value)
        self.snapshot_file = str(self.get_parameter('snapshot_file').value)

        self.house = HouseMap.from_world_file(world_file,
                                              robot_radius=float(self.get_parameter('robot_radius').value))
        self.places = load_places(places_file)

        # Everything below the lock is shared by the ROS callbacks and the window.
        self.lock = threading.Lock()
        self.robot = Robot(*self.house.start_pose(self.places, str(self.get_parameter('start_place').value)),
                           max_speed=float(self.get_parameter('max_speed').value),
                           turn_rate=float(self.get_parameter('turn_rate').value))
        self.messages = deque(maxlen=12)    # the last messages of the pipeline
        self.goal_number = 0                # goals are numbered in the order in which they are accepted
        self.numbers = {}                   # goal id -> number, until the goal starts
        self.notice = ('', 0.0)             # a remark for the window, and the time until which it is shown
        here = place_name(self.places, self.robot.x, self.robot.y)
        self.status = 'Waiting at %s' % here if not here.startswith('(') else 'Waiting'

        group = ReentrantCallbackGroup()
        self.pub_pose = self.create_publisher(PoseStamped, '/robot_pose', 10)
        self.pub_command = self.create_publisher(String, '/commands', 10)
        for topic in LABELS:
            self.create_subscription(String, topic, lambda msg, t=topic: self.on_message(t, msg.data), 10,
                                     callback_group=group)
        self.create_timer(0.05, self.publish_pose, callback_group=group)
        self.server = ActionServer(
            self, NavigateToPose, 'navigate_to_pose',
            execute_callback=self.execute,
            goal_callback=self.on_goal,
            handle_accepted_callback=self.on_accepted,
            cancel_callback=lambda goal_handle: CancelResponse.ACCEPT,
            callback_group=group)
        self.get_logger().info('house_sim ready: %d floors, %d obstacles, %d places, robot at (%.2f, %.2f)' % (
            len(self.house.floors), len(self.house.obstacles), len(self.places), self.robot.x, self.robot.y))

    # ------------------------------------------------------------------ helpers

    def pose_message(self):
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'map'
        msg.pose.position.x = self.robot.x
        msg.pose.position.y = self.robot.y
        msg.pose.orientation.z = math.sin(self.robot.yaw / 2.0)
        msg.pose.orientation.w = math.cos(self.robot.yaw / 2.0)
        return msg

    def publish_pose(self):
        with self.lock:
            msg = self.pose_message()
        self.pub_pose.publish(msg)

    def on_message(self, topic, text):
        with self.lock:
            self.messages.append((LABELS[topic], text))

    def send_command(self, text):
        """A command typed into the window goes out on /commands, where the intent node listens."""
        self.pub_command.publish(String(data=text))

    def snapshot(self):
        """What the window needs to draw the present state."""
        with self.lock:
            remark, until = self.notice
            return dict(self.robot.drawing(),
                        status='%s. %s' % (remark, self.status) if time.time() < until else self.status,
                        messages=list(self.messages))

    # ------------------------------------------------------------------ the action

    def on_goal(self, request):
        frame = request.pose.header.frame_id
        x, y = request.pose.pose.position.x, request.pose.pose.position.y
        if frame not in ('', 'map'):
            self.get_logger().warn('goal refused: frame "%s" is not the map frame' % frame)
            return GoalResponse.REJECT
        with self.lock:
            start = (self.robot.x, self.robot.y)
        if self.house.plan(start, (x, y)) is None:
            with self.lock:
                self.notice = ('No way to %s' % place_name(self.places, x, y), time.time() + 5.0)
            self.get_logger().warn('goal refused: no way to (%.2f, %.2f)' % (x, y))
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def on_accepted(self, goal_handle):
        """The goal accepted last is the one the robot follows."""
        with self.lock:
            self.goal_number += 1
            self.numbers[bytes(goal_handle.goal_id.uuid)] = self.goal_number
        goal_handle.execute()

    def execute(self, goal_handle):
        target = goal_handle.request.pose.pose
        gx, gy = target.position.x, target.position.y
        q = target.orientation
        goal_yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        name = place_name(self.places, gx, gy)
        with self.lock:
            number = self.numbers.pop(bytes(goal_handle.goal_id.uuid))
            path = None
            if number == self.goal_number:
                path = self.house.plan((self.robot.x, self.robot.y), (gx, gy))
                if path is not None:
                    self.robot.follow(path)
        if path is None:  # a newer goal was accepted meanwhile, or the robot moved to where no way starts
            goal_handle.abort()
            self.get_logger().info('goal to %s given up before it started' % name)
            return NavigateToPose.Result()
        self.get_logger().info('goal: %s, %.2f m' % (name, path_length(path)))

        feedback = NavigateToPose.Feedback()
        started = time.time()
        last_feedback = 0.0
        while rclpy.ok():
            if goal_handle.is_cancel_requested:
                with self.lock:
                    if number == self.goal_number:
                        self.robot.stop()
                        self.status = 'Stopped on the way to %s' % name
                goal_handle.canceled()
                self.get_logger().info('goal canceled')
                return NavigateToPose.Result()
            with self.lock:
                replaced = number != self.goal_number
                if not replaced:
                    arrived = self.robot.step(TICK, goal_yaw)
                    left = self.robot.distance_left()
                    self.status = self.robot.status(name, arrived)
                    pose = self.pose_message()
            if replaced:
                goal_handle.abort()
                self.get_logger().info('goal to %s replaced by a newer one' % name)
                return NavigateToPose.Result()
            if arrived:
                goal_handle.succeed()
                self.get_logger().info('arrived at %s' % name)
                return NavigateToPose.Result()
            now = time.time()
            if now - last_feedback >= 0.2:
                last_feedback = now
                feedback.current_pose = pose
                feedback.distance_remaining = float(left)
                feedback.navigation_time.sec = int(now - started)
                goal_handle.publish_feedback(feedback)
            time.sleep(TICK / self.time_scale)
        return NavigateToPose.Result()


def main():
    rclpy.init()
    node = HouseSim()
    executor = MultiThreadedExecutor(num_threads=4)
    executor.add_node(node)

    def spin():
        try:
            executor.spin()
        except ExternalShutdownException:
            pass

    thread = threading.Thread(target=spin, daemon=True)
    thread.start()
    view = None
    if node.gui and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        try:
            import matplotlib
            from h5_house_sim.house_view import HouseView
            view = HouseView(node.house, {name: (x, y) for name, (x, y, _) in node.places.items()},
                             on_command=node.send_command)
            if matplotlib.get_backend().lower() == 'agg':
                node.get_logger().warn('matplotlib found no window toolkit, so there is no window. '
                                       'Installing python3-tk gives it one.')
            else:
                node.get_logger().info('window open, drawn with matplotlib %s (%s)' % (
                    matplotlib.__version__, matplotlib.get_backend()))
        except ImportError as error:
            node.get_logger().warn('running without a window, because matplotlib could not open one: %s' % error)
    elif node.gui:
        node.get_logger().warn('no display found, running without a window')
    try:
        if view is not None:
            saved = 0.0
            while rclpy.ok() and view.open:
                view.update(**node.snapshot())
                view.spin(0.05)
                if node.snapshot_file and time.time() - saved >= 1.0:
                    saved = time.time()
                    view.save(node.snapshot_file)
        else:
            while rclpy.ok():
                time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    rclpy.try_shutdown()
    thread.join(timeout=2.0)


if __name__ == '__main__':
    main()
