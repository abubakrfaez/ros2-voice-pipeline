#!/usr/bin/env python3
"""Publishes one picture file the way a camera driver would, for tests without a camera.

    python3 tools/publish_image.py picture.jpg [topic] [rate_hz]

The picture goes out as sensor_msgs/Image (bgr8) on /camera/color/image_raw at 2 Hz
unless a topic and a rate are given.
"""
import sys

import cv2
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image


class ImageFilePublisher(Node):
    def __init__(self, path, topic, rate_hz):
        super().__init__('image_file_publisher')
        frame = cv2.imread(path)
        if frame is None:
            raise SystemExit('cannot read the picture: ' + path)
        self.msg = Image()
        self.msg.header.frame_id = 'camera'
        self.msg.height, self.msg.width = frame.shape[:2]
        self.msg.encoding = 'bgr8'
        self.msg.is_bigendian = 0
        self.msg.step = frame.shape[1] * 3
        self.msg.data = frame.tobytes()
        # Best effort, as camera drivers publish, and as yolo_adapter_node subscribes.
        qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST, depth=5)
        self.pub = self.create_publisher(Image, topic, qos)
        self.create_timer(1.0 / rate_hz, self.tick)
        self.get_logger().info('publishing %s (%dx%d) on %s at %.1f Hz'
                               % (path, self.msg.width, self.msg.height, topic, rate_hz))

    def tick(self):
        self.msg.header.stamp = self.get_clock().now().to_msg()
        self.pub.publish(self.msg)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    topic = sys.argv[2] if len(sys.argv) > 2 else '/camera/color/image_raw'
    rate_hz = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
    rclpy.init()
    node = ImageFilePublisher(path, topic, rate_hz)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
