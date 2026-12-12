"""Checks of the robot and of the simulator without ROS: python3 -m pytest h5_house_sim/test"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from h5_house_sim.house_map import load_places  # noqa: E402
from h5_house_sim.no_ros import PLACES, Simulation  # noqa: E402


def run(sim, seconds):
    """Lets the simulation run and returns the smallest distance from the robot to a wall or the table."""
    nearest = float('inf')
    for _ in range(int(seconds / 0.05)):
        sim.advance(0.05)
        nearest = min(nearest, min(o.distance(sim.robot.x, sim.robot.y) for o in sim.house.obstacles))
    return nearest


def at(sim, name, tolerance=0.03):
    x, y, _ = sim.places[name]
    return math.hypot(sim.robot.x - x, sim.robot.y - y) <= tolerance


def test_places_file_is_read():
    places = load_places(PLACES)
    assert sorted(places) == ['bathroom', 'charging_station', 'kitchen', 'living_room']
    assert places['kitchen'] == (1.2, -0.75, math.radians(90.0))


def test_robot_drives_to_every_place():
    sim = Simulation()
    assert at(sim, 'charging_station') and sim.status == 'Waiting at charging station'
    for command, name, yaw_deg in (('go to kitchen', 'kitchen', 90.0), ('go to the bathroom', 'bathroom', 90.0),
                                   ('goto living room', 'living_room', 0.0),
                                   ('Go To Charging Station', 'charging_station', 180.0)):
        sim.command(command)
        assert sim.goal is not None, command
        nearest = run(sim, 40.0)
        assert sim.goal is None and at(sim, name), command
        assert sim.status == 'Arrived at ' + name.replace('_', ' ')
        turned = math.remainder(sim.robot.yaw - math.radians(yaw_deg), 2 * math.pi)
        assert abs(turned) < 0.03                           # it faces the way the place asks for
        assert nearest > sim.house.robot_radius, command    # it never touched a wall or the table


def test_trip_takes_the_time_the_speed_allows():
    sim = Simulation()
    sim.command('go to bathroom')
    length = sim.robot.distance_left()
    seconds = 0.0
    while sim.goal is not None and seconds < 60.0:
        sim.advance(0.05)
        seconds += 0.05
    assert length / sim.robot.max_speed < seconds < length / sim.robot.max_speed + 6.0   # driving, plus the turns


def test_other_commands_change_nothing():
    sim = Simulation()
    for command in ('go to garage', 'find cup', 'go to', 'hello'):
        sim.command(command)
        assert sim.goal is None and at(sim, 'charging_station'), command
    assert [text for label, text in sim.messages if label == 'sim'] == [
        'place not found: garage', 'only "go to <place>" works here', 'only "go to <place>" works here',
        'only "go to <place>" works here']


def test_new_command_replaces_the_trip():
    sim = Simulation()
    sim.command('go to bathroom')
    run(sim, 4.0)
    assert not at(sim, 'charging_station', 0.5) and not at(sim, 'bathroom', 0.5)
    sim.command('go to kitchen')
    run(sim, 40.0)
    assert at(sim, 'kitchen')
