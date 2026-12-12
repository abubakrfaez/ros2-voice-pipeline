import time
import cv2
import numpy as np

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from std_msgs.msg import String
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

from ultralytics import YOLO


class YoloAdapterNode(Node):
    def __init__(self):
        super().__init__('yolo_adapter_node')

        self.declare_parameter('image_topic', '/camera/color/image_raw')
        self.declare_parameter('only_publish_on_change', True)
        self.declare_parameter('max_fps', 10.0)
        self.declare_parameter('model_path', 'yolov8n.pt')
        self.declare_parameter('conf_threshold', 0.10)
        self.declare_parameter('iou_threshold', 0.45)
        self.declare_parameter('device', 'cpu')

        self.model_path = self.get_parameter('model_path').value
        self.device = self.get_parameter('device').value
        self.conf_threshold = float(self.get_parameter('conf_threshold').value)
        self.iou_threshold = float(self.get_parameter('iou_threshold').value)
        self.max_fps = float(self.get_parameter('max_fps').value)

        try:
            self.model = YOLO(self.model_path)
            self.get_logger().info(f'Loaded YOLO model: {self.model_path} (device={self.device})')
        except Exception as e:
            self.get_logger().error(f'Failed to load YOLO model: {e}')
            raise

        image_topic = self.get_parameter('image_topic').value
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=5
        )

        self.bridge = CvBridge()
        self.pub = self.create_publisher(String, '/detections', 10)
        self.sub = self.create_subscription(Image, image_topic, self._on_image, qos)

        self.last_csv = None
        self.last_pub_time = 0.0
        self.get_logger().info(f'Subscribing to: {image_topic}, publishing: /detections')

    def _on_image(self, msg: Image):
        try:
            frame_bgr = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            h, w = frame_bgr.shape[:2]
            self.get_logger().info(f"Received image: {w}x{h}")
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

            results = self.model.predict(
                source=frame_rgb,
                conf=self.conf_threshold,
                iou=self.iou_threshold,
                device=self.device,
                verbose=False
            )

            detected = []
            if results and len(results) > 0:
                r = results[0]
                names = r.names
                boxes = r.boxes
                if boxes is not None:
                    for cls_id, conf in zip(boxes.cls.cpu().numpy(), boxes.conf.cpu().numpy()):
                        name = names.get(int(cls_id), str(int(cls_id)))
                        detected.append((name, float(conf)))
                # طباعة النتائج التفصيلية في الطرفية
                if detected:
                    self.get_logger().info(f"Detected objects: {detected}")
                else:
                    self.get_logger().info("No objects detected.")

            # CSV للنشر
            labels = [name for name, _ in detected]
            csv = ",".join(labels)

            if self.get_parameter('only_publish_on_change').value and csv == self.last_csv:
                return

            out = String()
            out.data = csv
            self.get_logger().info(f'/detections CSV: "{csv}"')
            self.pub.publish(out)
            self.last_csv = csv

        except Exception as e:
            self.get_logger().warn(f"Error during inference: {e}")


def main():
    rclpy.init()
    node = YoloAdapterNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

