import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from rclpy.action import ActionClient
from nav2_msgs.action import NavigateToPose
from geometry_msgs.msg import PoseStamped
from h3_msgs.srv import GetPlacePose

IDLE = 'IDLE'
SEARCHING = 'SEARCHING'


def parse_csv(s: str):
    return [x for x in s.split(',') if x] if s else []


class TaskNode(Node):
    def __init__(self):
        super().__init__('task_node')

        # الحالة العامة
        self.state = IDLE
        self.target = None

        # الناشر والمشتركين
        self.pub_event = self.create_publisher(String, '/task_event', 10)
        self.sub_intent = self.create_subscription(String, '/intent_slot', self.on_intent, 10)
        self.sub_detect = self.create_subscription(String, '/detections', self.on_detections, 10)

        # عميل الخدمة والملاحة
        self.cli_place = self.create_client(GetPlacePose, 'get_place_pose')
        self.nav_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.current_nav_goal = None

        self.emit('IDLE')

    # ------------------------------------------------------

    def emit(self, text: str):
        msg = String()
        msg.data = text
        self.pub_event.publish(msg)
        self.get_logger().info(text)

    # ------------------------------------------------------

    def on_intent(self, msg: String):
        data = msg.data.strip()
        if not data:
            return
        up = data.upper()

        # أوامر عامة
        if up == 'CANCEL':
            if self.state == SEARCHING:
                self.emit('CANCELLED reason=user')
            self.state = IDLE
            self.target = None
            self.emit('IDLE')
            return

        if up == 'RESET':
            self.state = IDLE
            self.target = None
            self.emit('RESET requested=explicit')
            self.emit('IDLE')
            return

        # تحليل الأوامر المركّبة
        if ':' in data:
            action, payload = data.split(':', 1)
            action = action.strip().upper()
            payload = payload.strip().lower()

            # ----------------------------------------------
            # أوامر البحث القديمة
            if action == 'FIND_OBJECT' and payload:
                if self.state == SEARCHING and self.target != payload:
                    self.emit(f'SWITCHED from={self.target} to={payload}')
                self.target = payload
                self.state = SEARCHING
                self.emit(f'STARTED target={self.target}')
                return

            # ----------------------------------------------
            # أوامر الملاحة الجديدة
            if action == 'GO_TO' and payload:
                self.emit(f'NAV_REQUEST place={payload}')
                if not self.cli_place.wait_for_service(timeout_sec=3.0):
                    self.emit('ERROR: place_server unavailable')
                    return

                # استعلام المكان
                req = GetPlacePose.Request()
                req.name = payload
                future = self.cli_place.call_async(req)
                rclpy.spin_until_future_complete(self, future)
                res = future.result()
                if not res or not res.ok:
                    self.emit(f'ERROR: place not found {payload}')
                    return

                pose = res.pose
                goal = NavigateToPose.Goal()
                goal.pose = pose

                # إرسال الهدف إلى Nav2 إن وجد
                if not self.nav_client.wait_for_server(timeout_sec=1.0):
                    self.emit('NAV_SERVER_UNAVAILABLE')
                    return

                send_future = self.nav_client.send_goal_async(goal)
                rclpy.spin_until_future_complete(self, send_future)
                self.current_nav_goal = send_future.result()
                self.emit(f'NAV_STARTED place={payload}')
                return

            if action == 'CANCEL_NAV':
                if self.current_nav_goal:
                    self.nav_client._client.cancel_all_goals()
                    self.emit('NAV_CANCELED by user')
                    self.current_nav_goal = None
                else:
                    self.emit('NAV_CANCEL_IGNORED no active goal')
                return

        self.emit(f'IGNORED intent="{data}"')

    # ------------------------------------------------------

    def on_detections(self, msg: String):
        if self.state != SEARCHING or not self.target:
            return
        names = [x.strip().lower() for x in parse_csv(msg.data)]
        if self.target in names:
            self.emit(f'FOUND target={self.target} source=detections')
            self.state = IDLE
            self.target = None
            self.emit('IDLE')

# ----------------------------------------------------------

def main():
    rclpy.init()
    node = TaskNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()

