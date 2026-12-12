"""The house seen from above, read from the Gazebo world file, with its named places and a path planner.

Only the boxes of the world file are read. A box that lies flat on the ground
is floor: the robot may stand on it. A model with a box that reaches into the
height of the robot is an obstacle, and its footprint is the outline of all its
boxes, so a table counts as one block and not as four legs. Roll and pitch of
the poses are ignored.

Nothing here needs ROS.
"""
import heapq
import math
import xml.etree.ElementTree as ET

import yaml

FLOOR_TOP = 0.05  # a box whose top is below this height (m) is floor
NEIGHBOURS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


class Rect:
    """A rectangle on the ground: centre, size and rotation about the vertical axis."""

    def __init__(self, name, x, y, sx, sy, yaw=0.0, colour=None):
        self.name = name
        self.x, self.y, self.sx, self.sy, self.yaw = x, y, sx, sy, yaw
        self.colour = colour
        self._cos, self._sin = math.cos(yaw), math.sin(yaw)

    def _local(self, px, py):
        dx, dy = px - self.x, py - self.y
        return self._cos * dx + self._sin * dy, -self._sin * dx + self._cos * dy

    def contains(self, px, py):
        lx, ly = self._local(px, py)
        return abs(lx) <= self.sx / 2 and abs(ly) <= self.sy / 2

    def distance(self, px, py):
        """Distance from a point to the rectangle, 0 inside it."""
        lx, ly = self._local(px, py)
        return math.hypot(max(abs(lx) - self.sx / 2, 0.0), max(abs(ly) - self.sy / 2, 0.0))

    def corners(self):
        out = []
        for ux, uy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            lx, ly = ux * self.sx / 2, uy * self.sy / 2
            out.append((self.x + self._cos * lx - self._sin * ly, self.y + self._sin * lx + self._cos * ly))
        return out


def _pose(element):
    """The <pose> of an element as (x, y, z, yaw), zeros if it has none."""
    node = element.find('pose')
    values = [float(v) for v in node.text.split()] if node is not None and node.text else []
    values += [0.0] * (6 - len(values))
    return values[0], values[1], values[2], values[5]


def _compose(a, b):
    """Pose b, which is given in the frame of pose a, in the frame that a is given in."""
    c, s = math.cos(a[3]), math.sin(a[3])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2], a[3] + b[3]


def _colour(model):
    """The first colour named in the model, as (r, g, b), or None."""
    node = model.find('.//visual/material/ambient')
    if node is None or not node.text:
        return None
    return tuple(float(v) for v in node.text.split()[:3])


def read_world(path, robot_height=0.35):
    """Reads an SDF world file. Returns (floors, obstacles), two lists of Rect."""
    world = ET.parse(path).getroot().find('world')
    floors, obstacles = [], []
    for model in world.findall('model'):
        name = model.get('name', '')
        model_pose = _pose(model)
        colour = _colour(model)
        solid = []  # boxes that are not floor: (pose in the frame of the model, size)
        for link in model.findall('link'):
            link_pose = _pose(link)
            for collision in link.findall('collision'):
                size = collision.find('geometry/box/size')
                if size is None:
                    continue
                sx, sy, sz = (float(v) for v in size.text.split())
                pose = _compose(link_pose, _pose(collision))
                x, y, z, yaw = _compose(model_pose, pose)
                if z + sz / 2 <= FLOOR_TOP:
                    floors.append(Rect(name, x, y, sx, sy, yaw, colour))
                else:
                    solid.append((pose, (sx, sy, sz)))
        if any(model_pose[2] + pose[2] - sz / 2 < robot_height for pose, (_, _, sz) in solid):
            xs, ys = [], []
            for pose, (sx, sy, _) in solid:
                for cx, cy in Rect('', pose[0], pose[1], sx, sy, pose[3]).corners():
                    xs.append(cx)
                    ys.append(cy)
            middle = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0.0, 0.0)
            x, y, _, yaw = _compose(model_pose, middle)
            obstacles.append(Rect(name, x, y, max(xs) - min(xs), max(ys) - min(ys), yaw, colour))
    return floors, obstacles


def load_places(path):
    """Reads the places of a parameter file of the place server: {name: (x, y, yaw)}."""
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    places = {}
    for node in data.values():
        entries = ((node or {}).get('ros__parameters') or {}).get('places') or {}
        for name, entry in entries.items():
            places[name] = (float(entry['x']), float(entry['y']), math.radians(float(entry.get('yaw_deg', 0.0))))
    return places


def place_name(places, x, y):
    """The name of the place at this point, or the point itself as text."""
    for name, (px, py, _) in places.items():
        if math.hypot(px - x, py - y) < 0.05:
            return name.replace('_', ' ')
    return '(%.2f, %.2f)' % (x, y)


def path_length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


class HouseMap:
    """Where the centre of a round robot may be, on a grid, and paths between two points."""

    def __init__(self, floors, obstacles, robot_radius=0.18, resolution=0.05, margin=0.03, comfort=0.15):
        if not floors:
            raise ValueError('the world has no floor to stand on')
        self.floors, self.obstacles = floors, obstacles
        self.robot_radius = robot_radius
        self.resolution = resolution
        self.clearance = robot_radius + margin    # nearer to an obstacle than this is not allowed
        self.comfort = self.clearance + comfort   # nearer than this is allowed, at a cost
        xs = [x for floor in floors for x, _ in floor.corners()]
        ys = [y for floor in floors for _, y in floor.corners()]
        self.x0, self.x1, self.y0, self.y1 = min(xs), max(xs), min(ys), max(ys)
        self.nx = int(math.ceil((self.x1 - self.x0) / resolution))
        self.ny = int(math.ceil((self.y1 - self.y0) / resolution))

        # For each cell: the distance from its centre to the nearest obstacle,
        # or None where the robot would not stand on a floor with its whole body.
        c = self.clearance
        self.gap = [[None] * self.nx for _ in range(self.ny)]
        for j in range(self.ny):
            for i in range(self.nx):
                x, y = self.point(i, j)
                if all(self.on_floor(px, py) for px, py in ((x, y), (x + c, y), (x - c, y), (x, y + c), (x, y - c))):
                    self.gap[j][i] = min((o.distance(x, y) for o in obstacles), default=float('inf'))

    @classmethod
    def from_world_file(cls, path, robot_radius=0.18, **options):
        floors, obstacles = read_world(path)
        return cls(floors, obstacles, robot_radius=robot_radius, **options)

    def on_floor(self, x, y):
        return any(floor.contains(x, y) for floor in self.floors)

    def cell(self, x, y):
        return int(math.floor((x - self.x0) / self.resolution)), int(math.floor((y - self.y0) / self.resolution))

    def point(self, i, j):
        return self.x0 + (i + 0.5) * self.resolution, self.y0 + (j + 0.5) * self.resolution

    def free_cell(self, i, j):
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            return False
        gap = self.gap[j][i]
        return gap is not None and gap >= self.clearance

    def is_free(self, x, y):
        """True if the centre of the robot may be at this point."""
        return self.free_cell(*self.cell(x, y))

    def start_pose(self, places, name):
        """Where the robot starts, as (x, y, yaw).

        That is the named place if the robot can stand there, else any place, else any free spot.
        """
        candidates = [places[name]] if name in places else []
        candidates += list(places.values())
        for x, y, yaw in candidates:
            if self.is_free(x, y):
                return x, y, yaw
        for j in range(self.ny):
            for i in range(self.nx):
                if self.free_cell(i, j):
                    return self.point(i, j) + (0.0,)
        raise RuntimeError('the house has no room for the robot')

    def _extra(self, i, j):
        """Extra cost of a free cell: 0 in the open, up to 3 next to an obstacle."""
        gap = self.gap[j][i]
        if gap >= self.comfort:
            return 0.0
        return 3.0 * ((self.comfort - gap) / (self.comfort - self.clearance)) ** 2

    def _nearest_free(self, i, j, reach=6):
        """The free cell nearest to a cell, within a few cells, or None."""
        best, best_d = None, None
        for dj in range(-reach, reach + 1):
            for di in range(-reach, reach + 1):
                if self.free_cell(i + di, j + dj):
                    d = di * di + dj * dj
                    if best is None or d < best_d:
                        best, best_d = (i + di, j + dj), d
        return best

    def _line_cost(self, p, q):
        """Cost of the straight line from p to q, or None if it leaves the free space."""
        length = math.hypot(q[0] - p[0], q[1] - p[1])
        steps = max(1, int(math.ceil(length / (self.resolution / 2))))
        extra = 0.0
        for k in range(steps + 1):
            t = k / steps
            i, j = self.cell(p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if not self.free_cell(i, j):
                return None
            extra += self._extra(i, j)
        return length * (1.0 + extra / (steps + 1))

    def _straighten(self, points):
        """Replaces runs of grid steps by straight lines where that costs no more."""
        costs = [self._line_cost(a, b) for a, b in zip(points, points[1:])]
        if any(cost is None for cost in costs):
            return points
        out = [points[0]]
        i = 0
        while i < len(points) - 1:
            j = i + 1
            along = costs[i]
            k = j + 1
            while k < len(points):
                along_k = along + costs[k - 1]
                direct = self._line_cost(points[i], points[k])
                if direct is None or direct > along_k + 1e-9:
                    break
                j, along = k, direct
                k += 1
            out.append(points[j])
            i = j
        return out

    def plan(self, start, goal):
        """A path from start to goal as a list of (x, y) points, or None if there is none.

        The search is A* on the grid, with eight neighbours and a higher cost
        near obstacles, so that the path keeps to the middle of a doorway.
        """
        a = self.cell(*start)
        if not self.free_cell(*a):
            a = self._nearest_free(*a)  # the robot may have stopped a little inside the margin
        b = self.cell(*goal)
        if a is None or not self.free_cell(*b):
            return None

        def remaining(c):
            dx, dy = abs(c[0] - b[0]), abs(c[1] - b[1])
            return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)

        best = {a: 0.0}
        came = {a: None}
        queue = [(remaining(a), 0.0, a)]
        while queue:
            _, g, c = heapq.heappop(queue)
            if c == b:
                break
            if g > best[c]:
                continue
            for di, dj in NEIGHBOURS:
                n = (c[0] + di, c[1] + dj)
                if not self.free_cell(*n):
                    continue
                if di and dj and not (self.free_cell(c[0] + di, c[1]) and self.free_cell(c[0], c[1] + dj)):
                    continue  # no cutting of corners
                ng = g + math.hypot(di, dj) * (1.0 + self._extra(*n))
                if ng < best.get(n, float('inf')):
                    best[n] = ng
                    came[n] = c
                    heapq.heappush(queue, (ng + remaining(n), ng, n))
        if b not in came:
            return None

        cells = []
        c = b
        while c is not None:
            cells.append(c)
            c = came[c]
        cells.reverse()
        if len(cells) == 1:
            return [tuple(start), tuple(goal)]
        points = [self.point(*c) for c in cells]
        points[-1] = tuple(goal)
        if self.free_cell(*self.cell(*start)):
            points[0] = tuple(start)
            return self._straighten(points)
        return [tuple(start)] + self._straighten(points)  # first back to the nearest free cell
