"""Checks of the floor plan and the path planner. They need no ROS: python3 -m pytest h5_house_sim/test"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from h5_house_sim.house_map import HouseMap, path_length, read_world  # noqa: E402

WORLD = os.path.join(HERE, '..', '..', 'h0_house_world', 'worlds', 'house_world.sdf')
PLACES = {'kitchen': (1.20, -0.75), 'living_room': (-2.10, 0.30), 'charging_station': (0.0, 0.0),
          'bathroom': (-3.50, 2.60)}


def test_world_is_read():
    floors, obstacles = read_world(WORLD)
    assert sorted(f.name for f in floors) == ['bathroom_floor', 'kitchen_floor', 'room2_floor']
    names = [o.name for o in obstacles]
    assert 'kitchen_table' in names and 'wall_sign' not in names and 'cup_white' not in names
    assert sum('wall' in name for name in names) == 12
    table = obstacles[names.index('kitchen_table')]
    assert (round(table.sx, 2), round(table.sy, 2)) == (0.8, 0.6)   # the top, not the four legs
    east = obstacles[names.index('kitchen_wall_east')]
    assert abs(east.distance(1.5, 1.4)) < 1e-6 and east.distance(1.0, 0.0) > 0.4   # turned by 90 degrees


def test_places_are_free_and_walls_are_not():
    house = HouseMap.from_world_file(WORLD)
    for name, (x, y) in PLACES.items():
        assert house.is_free(x, y), name
    assert not house.is_free(1.5, 0.0)      # in a wall
    assert not house.is_free(0.9, -0.2)     # on the table
    assert not house.is_free(3.0, 3.0)      # outside the house
    assert not house.is_free(-1.5, 1.0)     # in the wall between the rooms
    assert house.is_free(-1.5, 0.0)         # in the doorway between them


def test_paths_keep_clear_of_walls():
    house = HouseMap.from_world_file(WORLD)
    for a in PLACES:
        for b in PLACES:
            if a == b:
                continue
            path = house.plan(PLACES[a], PLACES[b])
            assert path is not None, (a, b)
            assert path[0] == PLACES[a] and path[-1] == PLACES[b]
            straight = math.hypot(PLACES[b][0] - PLACES[a][0], PLACES[b][1] - PLACES[a][1])
            assert straight - 1e-9 <= path_length(path) <= 2.0 * straight + 1.0, (a, b)
            for p, q in zip(path, path[1:]):
                steps = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.01))
                for k in range(steps + 1):
                    x = p[0] + (q[0] - p[0]) * k / steps
                    y = p[1] + (q[1] - p[1]) * k / steps
                    gap = min(o.distance(x, y) for o in house.obstacles)
                    assert gap >= house.robot_radius + 0.02, (a, b, x, y, gap)


def test_bathroom_is_reached_through_its_door():
    house = HouseMap.from_world_file(WORLD)
    path = house.plan(PLACES['kitchen'], PLACES['bathroom'])
    # the path crosses the line of the wall (y = 1.5) inside the door, which spans x from -3.95 to -3.05
    for p, q in zip(path, path[1:]):
        if (p[1] - 1.5) * (q[1] - 1.5) < 0:
            t = (1.5 - p[1]) / (q[1] - p[1])
            x = p[0] + t * (q[0] - p[0])
            assert -3.95 + house.robot_radius < x < -3.05 - house.robot_radius


def test_no_path_to_a_point_out_of_reach():
    house = HouseMap.from_world_file(WORLD)
    assert house.plan(PLACES['kitchen'], (1.5, 0.0)) is None
    assert house.plan(PLACES['kitchen'], (3.0, 3.0)) is None
    assert house.plan(PLACES['kitchen'], (0.9, -0.2)) is None
