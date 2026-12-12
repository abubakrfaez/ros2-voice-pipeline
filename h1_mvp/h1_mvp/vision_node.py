import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

class VisionNode(Node):
    def __init__(self):
        super().__init__('vision_node')
        self.pub = self.create_publisher(String, '/detections', 10)
        self.declare_parameter('period_sec', 1.0)
        self.declare_parameter('frames', [
            'person,chair',
            'cup,person',
            'chair',
            '',
            'bottle,book',
            'tv,remote',
            'cup'
        ])
        self.period = float(self.get_parameter('period_sec').value)
        self.frames = list(self.get_parameter('frames').value)
        self.idx = 0
        self.timer = self.create_timer(self.period, self.tick)
        self.get_logger().info(f'Publishing detections every {self.period}s with {len(self.frames)} frames')

    def tick(self):
        if not self.frames:
            return
        payload = self.frames[self.idx % len(self.frames)]
        msg = String()
        msg.data = payload
        self.pub.publish(msg)
        self.get_logger().info(f'/detections: "{payload}"')
        self.idx += 1

def main():
    rclpy.init()
    node = VisionNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()
