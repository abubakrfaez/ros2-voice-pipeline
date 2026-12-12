#!/usr/bin/env python3
"""Test of the house simulator with typed commands.

Start the nodes first, without the window and faster than real time:

    ros2 launch h5_house_sim house_demo.launch.py gui:=false time_scale:=3.0

then run python3 tools/sim_test.py. tools/run_sim_test.sh does both.

It publishes commands on /commands, watches /task_event and /robot_pose, and
checks where the robot ends up and that it keeps clear of walls and furniture.
"""
import math
import os
import sys
import time

import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.node import Node
from std_msgs.msg import String

from h5_house_sim.house_map import load_places, read_world


class Driver(Node):
    def __init__(self):
        super().__init__('sim_test')
        self.t0 = time.time()
        self.log = []    # (topic, text)
        self.poses = []  # (x, y)
        self.pub_cmd = self.create_publisher(String, '/commands', 10)
        self.pub_intent = self.create_publisher(String, '/intent_slot', 10)
        self.create_subscription(String, '/task_event', lambda m: self.add('/task_event', m.data), 10)
        self.create_subscription(PoseStamped, '/robot_pose',
                                 lambda m: self.poses.append((m.pose.position.x, m.pose.position.y)), 10)
        self.nav = ActionClient(self, NavigateToPose, 'navigate_to_pose')

    def add(self, topic, data):
        self.log.append((topic, data))
        print('  %6.2f s  %-12s %s' % (time.time() - self.t0, topic, data), flush=True)

    def say(self, text):
        print('  %6.2f s  %-12s %s' % (time.time() - self.t0, '/commands', text), flush=True)
        self.pub_cmd.publish(String(data=text))

    def wait(self, cond, timeout):
        end = time.time() + timeout
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.05)
            if cond():
                return True
        return False

    def seen(self, prefix, since=0):
        return any(d.startswith(prefix) for _, d in self.log[since:])

    def at(self, place, tolerance=0.05):
        """True if the last reported position of the robot is at this (x, y, yaw) place."""
        return bool(self.poses) and math.hypot(self.poses[-1][0] - place[0], self.poses[-1][1] - place[1]) <= tolerance


def main():
    rclpy.init()
    n = Driver()
    results = []

    def check(name, ok):
        results.append((name, ok))
        print('%s: %s' % ('PASS' if ok else 'FAIL', name), flush=True)

    places = load_places(os.path.join(get_package_share_directory('h3_place_server'), 'config', 'places.yaml'))
    _, obstacles = read_world(os.path.join(get_package_share_directory('h0_house_world'), 'worlds', 'house_world.sdf'))
    radius = 0.18  # the default robot_radius of the simulator

    up = n.wait(lambda: n.count_subscribers('/commands') > 0 and n.count_publishers('/task_event') > 0
                and n.count_publishers('/robot_pose') > 0 and n.nav.server_is_ready(), 30)
    check('the pipeline and the simulator are running', up)
    n.wait(lambda: False, 1.0)
    check('the robot starts at the charging station', n.at(places['charging_station']))

    mark = len(n.log)
    n.say('go to kitchen')
    check('"go to kitchen" ends with NAV_SUCCEEDED', n.wait(lambda: n.seen('NAV_SUCCEEDED place=kitchen', mark), 40))
    n.wait(lambda: False, 0.3)
    check('the robot stands at the kitchen place', n.at(places['kitchen']))

    mark, first = len(n.log), len(n.poses)
    n.say('go to bathroom')
    check('"go to bathroom" ends with NAV_SUCCEEDED', n.wait(lambda: n.seen('NAV_SUCCEEDED place=bathroom', mark), 60))
    n.wait(lambda: False, 0.3)
    check('the robot stands at the bathroom place, two doors away', n.at(places['bathroom']))
    way = n.poses[first:]
    gap = min(min(o.distance(x, y) for o in obstacles) for x, y in way) if way else 0.0
    print('  %d positions on the way, the nearest %.2f m from a wall or the table' % (len(way), gap), flush=True)
    check('on the way the robot kept clear of the walls and the table', len(way) > 20 and gap > radius)

    mark = len(n.log)
    n.say('go to living room')
    started = n.wait(lambda: n.seen('NAV_STARTED place=living room', mark), 10)
    # The robot first turns on the spot. Cancel once it is half a metre on its way.
    n.wait(lambda: not n.at(places['bathroom'], 0.5), 10)
    print('  %6.2f s  %-12s %s' % (time.time() - n.t0, '/intent_slot', 'CANCEL_NAV (sent by the test)'), flush=True)
    n.pub_intent.publish(String(data='CANCEL_NAV'))
    check('CANCEL_NAV stops the trip to the living room',
          started and n.wait(lambda: n.seen('NAV_CANCELED place=living room', mark), 10))
    n.wait(lambda: False, 0.5)
    stopped_at = n.poses[-1]
    n.wait(lambda: False, 1.0)
    check('the robot stands still, between the bathroom and the living room',
          n.poses[-1] == stopped_at and not n.at(places['living_room'], 0.3) and not n.at(places['bathroom'], 0.5))

    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = 'map'
    goal.pose.pose.position.x = 1.5   # inside the east wall of the kitchen
    goal.pose.pose.orientation.w = 1.0
    future = n.nav.send_goal_async(goal)
    n.wait(future.done, 10)
    check('a goal inside a wall is refused', future.done() and not future.result().accepted)

    mark = len(n.log)
    n.say('go to kitchen')
    started = n.wait(lambda: n.seen('NAV_STARTED place=kitchen', mark), 10)
    n.say('go to charging station')
    check('a newer command replaces the trip under way',
          started and n.wait(lambda: n.seen('NAV_FAILED place=kitchen', mark), 20))
    check('"go to charging station" ends with NAV_SUCCEEDED',
          n.wait(lambda: n.seen('NAV_SUCCEEDED place=charging station', mark), 60))
    n.wait(lambda: False, 0.3)
    check('the robot is back at the charging station', n.at(places['charging_station']))

    n.destroy_node()
    rclpy.try_shutdown()
    failed = [name for name, ok in results if not ok]
    print('RESULT: %d of %d checks passed' % (len(results) - len(failed), len(results)))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
