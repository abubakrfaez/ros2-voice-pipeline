#!/usr/bin/env python3
import math
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped, Quaternion
from h3_msgs.srv import GetPlacePose
from rclpy.parameter import Parameter

def yaw_to_quaternion(yaw_rad: float) -> Quaternion:
    q = Quaternion()
    q.x = 0.0
    q.y = 0.0
    q.z = math.sin(yaw_rad / 2.0)
    q.w = math.cos(yaw_rad / 2.0)
    return q


def load_places_from_params(node: Node):
    # يجلب جميع البراميترات التي تبدأ بـ 'places.'
    params = node.get_parameters_by_prefix('places')
    places = {}
    for key, param in params.items():
        # key مثل: 'kitchen.x' أو 'living_room.yaw_deg'
        if '.' not in key:
            # مفتاح غير متوقع؛ نتجاهله
            continue
        place_name, subkey = key.split('.', 1)
        places.setdefault(place_name, {})
        places[place_name][subkey] = param.value
    return places

class PlaceServer(Node):
    def __init__(self):
        super().__init__('place_server', automatically_declare_parameters_from_overrides=True)
        # قراءة الباراميترات

        self._places = load_places_from_params(self)
        self._frame_id = self.get_parameter('frame_id').value if self.has_parameter('frame_id') else 'map'

        if not isinstance(self._places, dict) or len(self._places) == 0:
            self.get_logger().warn('Parameter "places" is empty or not a dict.')

        # إنشاء خدمة get_place_pose
        self._srv = self.create_service(GetPlacePose, 'get_place_pose', self.handle_get_place_pose)
        names = list(self._places.keys()) if isinstance(self._places, dict) else []
        self.get_logger().info(f'Loaded {len(names)} places: {names}')
        self.get_logger().info(f'frame_id={self._frame_id}')

    def handle_get_place_pose(self, request, response):
        # A spoken name arrives with spaces ("living room"); the keys in
        # places.yaml use underscores (living_room).
        name = request.name.strip().lower().replace(' ', '_')
        if name not in self._places:
            response.ok = False
            response.message = f'place "{name}" not found'
            return response

        entry = self._places[name]
        try:
            x = float(entry.get('x'))
            y = float(entry.get('y'))
            yaw_deg = float(entry.get('yaw_deg', 0.0))
        except Exception as e:
            response.ok = False
            response.message = f'invalid entry for "{name}": {e}'
            return response

        yaw_rad = math.radians(yaw_deg)
        q = yaw_to_quaternion(yaw_rad)

        pose = PoseStamped()
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.header.frame_id = self._frame_id
        pose.pose.position.x = x
        pose.pose.position.y = y
        pose.pose.position.z = 0.0
        pose.pose.orientation = q

        response.pose = pose
        response.ok = True
        response.message = 'ok'
        return response

def main():
    rclpy.init()
    node = PlaceServer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()
