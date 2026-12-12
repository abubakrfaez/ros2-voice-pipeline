"""A window that shows the house from above: floors, walls, places, the robot and its path.

Beside the map it lists the last messages of the pipeline, and it has a line
for typing a command such as "go to kitchen".

Nothing here needs ROS. The window is drawn with matplotlib.
"""
import math
import os
import warnings

WALL = '#444444'
FURNITURE = '#b0956e'
FLOOR = '#e6e6e6'
ROBOT = '#1f77b4'
PATH = '#d62728'
LONGEST_COMMAND = 40  # characters


class HouseView:
    def __init__(self, house, places, on_command=None, window=True, heading='Messages of the pipeline'):
        """house: a HouseMap. places: {name: (x, y)}. on_command: called with each typed command.

        With window=False nothing is shown on the screen. The picture can still be saved.
        heading is the line above the list of messages.
        """
        # A second copy of matplotlib on the same computer makes it print this.
        warnings.filterwarnings('ignore', message='Unable to import Axes3D')
        import matplotlib
        if not window:
            matplotlib.use('Agg')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            matplotlib.rcParams['toolbar'] = 'None'
            # No keyboard shortcuts: every key goes to the command line. Otherwise
            # the "k" of "kitchen" would switch the map to a logarithmic scale.
            for name in list(matplotlib.rcParams):
                if name.startswith('keymap.'):
                    matplotlib.rcParams[name] = []
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, Polygon

        self.on_command = on_command
        self.open = True
        self.typed = ''
        self.last_command = ''
        self.fig = plt.figure(figsize=(10.8, 6.0))
        if window and self.fig.canvas.manager is not None:
            self.fig.canvas.manager.set_window_title('House simulator')
        self.fig.canvas.mpl_connect('close_event', self._closed)
        self.fig.canvas.mpl_connect('key_press_event', lambda event: self.key(event.key))

        # The map, on the left.
        self.ax = self.fig.add_axes([0.05, 0.09, 0.56, 0.81])
        for floor in house.floors:
            self.ax.add_patch(Polygon(floor.corners(), closed=True, facecolor=floor.colour or FLOOR,
                                      edgecolor='none', zorder=1))
        for obstacle in house.obstacles:
            wall = 'wall' in obstacle.name
            self.ax.add_patch(Polygon(obstacle.corners(), closed=True,
                                      facecolor=WALL if wall else (obstacle.colour or FURNITURE),
                                      edgecolor=WALL, linewidth=0.8, zorder=2))
        for name, (x, y) in places.items():
            self.ax.plot([x], [y], marker='o', markersize=5, color='black', zorder=3)
            # Above the robot, on a light patch, so that the robot does not hide the name.
            self.ax.annotate(name.replace('_', ' '), (x, y), textcoords='offset points', xytext=(7, 7),
                             fontsize=10, zorder=8,
                             bbox={'facecolor': 'white', 'alpha': 0.6, 'edgecolor': 'none', 'pad': 1.5})
        self.trail, = self.ax.plot([], [], '-', color=ROBOT, linewidth=1.0, alpha=0.35, zorder=4)
        self.path, = self.ax.plot([], [], '--', color=PATH, linewidth=1.6, zorder=5)
        self.goal, = self.ax.plot([], [], marker='x', markersize=9, markeredgewidth=2, color=PATH, zorder=5)
        self.radius = house.robot_radius
        self.body = Circle((0.0, 0.0), self.radius, facecolor=ROBOT, edgecolor='black', linewidth=1.0, zorder=6)
        self.ax.add_patch(self.body)
        self.nose, = self.ax.plot([], [], '-', color='white', linewidth=2.2, solid_capstyle='round', zorder=7)
        self.ax.set_aspect('equal')
        self.ax.set_xlim(house.x0 - 0.3, house.x1 + 0.3)
        self.ax.set_ylim(house.y0 - 0.3, house.y1 + 0.3)
        self.ax.set_xlabel('x (m)', fontsize=9)
        self.ax.set_ylabel('y (m)', fontsize=9)
        self.ax.tick_params(labelsize=8)
        self.status = self.ax.set_title('', fontsize=12)

        # The last messages of the pipeline and the command line, on the right.
        left = 0.655
        self.fig.text(left, 0.90, heading, fontsize=10, color='0.3', va='bottom')
        self.messages = self.fig.text(left, 0.875, '', family='monospace', fontsize=9, va='top', linespacing=1.5)
        self.fig.text(left, 0.215, 'Type a command and press Enter, for example:', fontsize=9, color='0.3')
        self.fig.text(left, 0.175, 'go to kitchen', family='monospace', fontsize=9, color='0.3')
        entry = self.fig.add_axes([left, 0.09, 0.33, 0.065])
        entry.set_xticks([])
        entry.set_yticks([])
        entry.set_facecolor('white')
        self.entry = entry.text(0.03, 0.5, '', family='monospace', fontsize=11, va='center',
                                transform=entry.transAxes)
        self._show_typed()
        if window:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')     # without a window toolkit matplotlib warns here; the caller says it
                self.fig.show()

    def _closed(self, event):
        self.open = False

    def _show_typed(self):
        self.entry.set_text('> ' + self.typed + '_')

    def key(self, key):
        """One key press. Letters go to the command line, and Enter sends the command."""
        if not key:
            return
        if key in ('enter', 'return'):
            command = self.typed.strip()
            self.typed = ''
            if command:
                self.last_command = command
                if self.on_command is not None:
                    self.on_command(command)
        elif key == 'backspace':
            self.typed = self.typed[:-1]
        elif key == 'escape':
            self.typed = ''
        elif key == 'up':
            self.typed = self.last_command
        elif len(key) == 1 and key.isprintable() and len(self.typed) < LONGEST_COMMAND:
            self.typed += key
        self._show_typed()

    def update(self, pose, path=(), trail=(), status='', messages=()):
        """pose: (x, y, yaw). path, trail: lists of (x, y). messages: list of (label, text)."""
        x, y, yaw = pose
        self.body.center = (x, y)
        self.nose.set_data([x, x + self.radius * math.cos(yaw)], [y, y + self.radius * math.sin(yaw)])
        self.trail.set_data([p[0] for p in trail], [p[1] for p in trail])
        self.path.set_data([p[0] for p in path], [p[1] for p in path])
        if path:
            self.goal.set_data([path[-1][0]], [path[-1][1]])
        else:
            self.goal.set_data([], [])
        self.status.set_text(status)
        self.messages.set_text('\n'.join('%-6s %s' % (label, text) for label, text in messages))

    def spin(self, seconds):
        """Redraws the window and lets it react to the mouse and the keyboard for a moment."""
        self.fig.canvas.draw_idle()
        self.fig.canvas.start_event_loop(seconds)

    def save(self, path, dpi=100):
        """Saves the picture. The file appears in one step, so a reader never sees half of it."""
        root, extension = os.path.splitext(path)
        part = root + '.part' + extension
        self.fig.savefig(part, dpi=dpi)
        os.replace(part, path)

    def close(self):
        import matplotlib.pyplot as plt
        self.open = False
        plt.close(self.fig)
