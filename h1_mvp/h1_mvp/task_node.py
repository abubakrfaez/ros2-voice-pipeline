import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from action_msgs.msg import GoalStatus
from rclpy.action import ActionClient
from nav2_msgs.action import NavigateToPose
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

        if up == 'CANCEL_NAV':
            self.cancel_nav()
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

                # The reply is handled in a callback. Waiting for it here,
                # inside a callback, would block the executor, and the reply
                # could then never be processed.
                req = GetPlacePose.Request()
                req.name = payload
                future = self.cli_place.call_async(req)
                future.add_done_callback(lambda f, place=payload: self.on_place_pose(f, place))
                return

        self.emit(f'IGNORED intent="{data}"')

    # ------------------------------------------------------

    def on_place_pose(self, future, place: str):
        res = future.result()
        if not res or not res.ok:
            self.emit(f'ERROR: place not found {place}')
            return

        goal = NavigateToPose.Goal()
        goal.pose = res.pose

        # إرسال الهدف إلى Nav2 إن وجد
        if not self.nav_client.wait_for_server(timeout_sec=1.0):
            self.emit('NAV_SERVER_UNAVAILABLE')
            return

        send_future = self.nav_client.send_goal_async(goal)
        send_future.add_done_callback(lambda f, place=place: self.on_goal_response(f, place))

    def on_goal_response(self, future, place: str):
        goal_handle = future.result()
        if goal_handle is None or not goal_handle.accepted:
            self.emit(f'NAV_REJECTED place={place}')
            return
        self.current_nav_goal = goal_handle
        self.emit(f'NAV_STARTED place={place}')
        result_future = goal_handle.get_result_async()
        result_future.add_done_callback(lambda f, place=place: self.on_nav_result(f, place))

    def on_nav_result(self, future, place: str):
        status = future.result().status
        self.current_nav_goal = None
        if status == GoalStatus.STATUS_SUCCEEDED:
            self.emit(f'NAV_SUCCEEDED place={place}')
        elif status == GoalStatus.STATUS_CANCELED:
            self.emit(f'NAV_CANCELED place={place}')
        else:
            self.emit(f'NAV_FAILED place={place} status={status}')

    def cancel_nav(self):
        if self.current_nav_goal is None:
            self.emit('NAV_CANCEL_IGNORED no active goal')
            return
        self.current_nav_goal.cancel_goal_async()
        self.emit('NAV_CANCEL_REQUESTED by user')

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
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
