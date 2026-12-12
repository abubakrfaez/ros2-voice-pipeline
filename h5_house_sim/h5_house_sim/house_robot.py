"""A round robot that turns on the spot and drives straight lines. Nothing here needs ROS."""
import math
from collections import deque

from h5_house_sim.house_map import path_length


def wrap(angle):
    """An angle brought into the range from -pi to pi."""
    return math.atan2(math.sin(angle), math.cos(angle))


class Robot:
    def __init__(self, x, y, yaw, max_speed=0.5, turn_rate=1.8):
        self.x, self.y, self.yaw = x, y, yaw
        self.max_speed = max_speed                  # m/s
        self.turn_rate = turn_rate                  # rad/s
        self.path = []                              # points still to be reached
        self.trail = deque([(x, y)], maxlen=4000)   # where it has been on this trip

    def follow(self, path):
        """Starts a trip along a path. The first point of the path is where the robot stands."""
        self.path = list(path[1:])
        self.trail.clear()
        self.trail.append((self.x, self.y))

    def stop(self):
        self.path = []

    def distance_left(self):
        return path_length([(self.x, self.y)] + self.path)

    def step(self, dt, goal_yaw):
        """Moves the robot for dt seconds. True once it stands at the end of the path, turned to goal_yaw.

        The robot turns on the spot until it faces the next point of the path,
        then drives straight at it.
        """
        turn = self.turn_rate * dt
        if self.path:
            tx, ty = self.path[0]
            distance = math.hypot(tx - self.x, ty - self.y)
            if distance < 0.02:
                self.path.pop(0)
                return False
            error = wrap(math.atan2(ty - self.y, tx - self.x) - self.yaw)
            self.yaw = wrap(self.yaw + max(-turn, min(turn, error)))
            if abs(error) <= 0.15:
                move = min(self.max_speed * dt, distance)
                self.x += move * math.cos(self.yaw)
                self.y += move * math.sin(self.yaw)
                self.trail.append((self.x, self.y))
            return False
        error = wrap(goal_yaw - self.yaw)
        if abs(error) > 0.02:
            self.yaw = wrap(self.yaw + max(-turn, min(turn, error)))
            return False
        return True

    def status(self, name, arrived):
        """One line on how the trip to the place called name stands."""
        if arrived:
            return 'Arrived at %s' % name
        if self.path:
            return 'Going to %s, %.1f m left' % (name, self.distance_left())
        return 'At %s, turning to face the right way' % name

    def drawing(self):
        """What the window needs to draw the robot."""
        return {
            'pose': (self.x, self.y, self.yaw),
            'path': [(self.x, self.y)] + list(self.path) if self.path else [],
            'trail': list(self.trail),
        }
