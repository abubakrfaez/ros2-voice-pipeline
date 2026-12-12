"""The house simulator on its own, without ROS.

    python3 h5_house_sim/run_without_ros.py

It has the floor plan, the path planner, the robot and the window of the ROS
node. The command is read here, in place of the intent node, the task node and
the place server: only "go to <place>" is understood. Needs matplotlib and PyYAML.
"""
import argparse
import os
import time
from collections import deque

from h5_house_sim.house_map import HouseMap, load_places, path_length, place_name
from h5_house_sim.house_robot import Robot

HERE = os.path.dirname(os.path.abspath(__file__))
REPOSITORY = os.path.dirname(os.path.dirname(HERE))
WORLD = os.path.join(REPOSITORY, 'h0_house_world', 'worlds', 'house_world.sdf')
PLACES = os.path.join(REPOSITORY, 'h3_place_server', 'config', 'places.yaml')
TICK = 0.05  # the longest step of the robot, in seconds
NO_WINDOW = ('The simulator needs matplotlib with a window toolkit. "pip install matplotlib" brings matplotlib,\n'
             'and on Ubuntu "sudo apt install python3-tk" brings a toolkit.')


class Simulation:
    """The robot in the house, moved by typed commands."""

    def __init__(self, world=WORLD, places=PLACES, start_place='charging_station'):
        self.house = HouseMap.from_world_file(world)
        self.places = load_places(places)
        self.robot = Robot(*self.house.start_pose(self.places, start_place))
        self.goal = None                    # (name, yaw) of the trip under way
        self.messages = deque(maxlen=12)
        here = place_name(self.places, self.robot.x, self.robot.y)
        self.status = 'Waiting at %s' % here if not here.startswith('(') else 'Waiting'

    def say(self, text):
        self.messages.append(('sim', text))

    def command(self, text):
        """Carries out a typed command. As in the intent node, a leading article of the name is dropped."""
        self.messages.append(('typed', text))
        words = text.lower().split()
        if words[:2] == ['go', 'to']:
            words = words[2:]
        elif words[:1] == ['goto']:
            words = words[1:]
        else:
            words = []
        if words[:1] in (['the'], ['a'], ['an']):
            words = words[1:]
        if not words:
            self.say('only "go to <place>" works here')
            return
        name = ' '.join(words)
        place = self.places.get('_'.join(words))
        if place is None:
            self.say('place not found: %s' % name)
            return
        path = self.house.plan((self.robot.x, self.robot.y), place[:2])
        if path is None:
            self.say('no way to %s' % name)
            return
        self.robot.follow(path)
        self.goal = (name, place[2])
        self.say('going to %s, %.1f m' % (name, path_length(path)))

    def advance(self, seconds):
        """Moves the robot on by this many seconds."""
        while seconds > 1e-9 and self.goal is not None:
            dt = min(seconds, TICK)
            seconds -= dt
            name, yaw = self.goal
            arrived = self.robot.step(dt, yaw)
            self.status = self.robot.status(name, arrived)
            if arrived:
                self.goal = None
                self.say('arrived at %s' % name)

    def snapshot(self):
        """What the window needs to draw the present state."""
        return dict(self.robot.drawing(), status=self.status, messages=list(self.messages))


def main():
    parser = argparse.ArgumentParser(description='The house simulator on its own, without ROS.')
    parser.add_argument('--speed', type=float, default=1.0, help='2.0 lets the robot move twice as fast')
    args = parser.parse_args()

    sim = Simulation()
    try:
        import matplotlib
        from h5_house_sim.house_view import HouseView
        view = HouseView(sim.house, {name: (x, y) for name, (x, y, _) in sim.places.items()},
                         on_command=sim.command, heading='Messages')
    except ImportError as error:
        raise SystemExit('The window could not be opened: %s\n%s' % (error, NO_WINDOW))
    if matplotlib.get_backend().lower() == 'agg':
        raise SystemExit('matplotlib found no way to open a window here.\n' + NO_WINDOW)
    last = time.time()
    try:
        while view.open:
            now = time.time()
            sim.advance(min(now - last, 0.2) * args.speed)
            last = now
            view.update(**sim.snapshot())
            view.spin(0.03)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
