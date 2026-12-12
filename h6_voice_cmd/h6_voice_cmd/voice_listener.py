#!/usr/bin/env python3
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String
from rclpy.action import ActionClient
from control_msgs.action import GripperCommand
from moveit_msgs.srv import GetMotionPlan
from moveit_msgs.msg import MotionPlanRequest, Constraints, JointConstraint
from builtin_interfaces.msg import Duration

class VoiceListener(Node):
    def __init__(self):
        super().__init__('voice_listener')
        self.sub = self.create_subscription(String, '/voice_cmd', self.on_cmd, 10)
        self.grip_ac = ActionClient(self, GripperCommand, '/gripper_controller/gripper_cmd')
        self.plan_srv = self.create_client(GetMotionPlan, '/plan_kinematic_path')  # MoveIt planning service
        self.get_logger().info('voice_listener ready. Say: "open", "close", "home" ...')

    def on_cmd(self, msg: String):
        text = msg.data.strip().lower()
        self.get_logger().info(f'voice_cmd: {text}')
        if any(k in text for k in ['open', 'افتح']):
            self.do_grip(0.012)  # افتح
        elif any(k in text for k in ['close', 'اقفل', 'اغلق']):
            self.do_grip(0.0)    # اقفل
        elif any(k in text for k in ['home', 'هوم']):
            self.plan_to_home()
        else:
            self.get_logger().warn('Unknown command')

    def do_grip(self, pos: float):
        if not self.grip_ac.wait_for_server(timeout_sec=2.0):
            self.get_logger().error('gripper action server not available')
            return
        goal = GripperCommand.Goal()
        goal.command.position = pos
        goal.command.max_effort = 10.0
        self.grip_ac.send_goal_async(goal)
        self.get_logger().info(f'Gripper goal sent: {pos:.3f} m')

    def plan_to_home(self):
        # يطلب من MoveIt خطة لوضعية "home" عبر قيود مفصلية بسيطة
        if not self.plan_srv.wait_for_service(timeout_sec=2.0):
            self.get_logger().error('MoveIt planning service not available')
            return
        req = GetMotionPlan.Request()
        mpr = MotionPlanRequest()
        mpr.group_name = 'arm'
        # قيود تقريبية لوضعية home (قد تتغير حسب البروفة لديك)
        # تقدر تعدل الأسماء والقيم من RViz -> RobotModel
        home = {
            'joint1': 0.0,
            'joint2': -1.05,
            'joint3': 0.35,
            'joint4': 0.70
        }
        for name, pos in home.items():
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = pos
            jc.tolerance_above = 0.05
            jc.tolerance_below = 0.05
            jc.weight = 1.0
            mpr.goal_constraints.append(Constraints(joint_constraints=[jc]))
        mpr.allowed_planning_time = 2.0
        req.motion_plan_request = mpr
        future = self.plan_srv.call_async(req)
        future.add_done_callback(self._on_plan_done)

    def _on_plan_done(self, future):
        try:
            res = future.result()
            if res.motion_plan_response.error_code.val == 1:
                self.get_logger().info('Planned to HOME (execute from RViz or add execution later).')
            else:
                self.get_logger().warn(f'Planning failed: code {res.motion_plan_response.error_code.val}')
        except Exception as e:
            self.get_logger().error(f'Planning exception: {e}')

def main():
    rclpy.init()
    node = VoiceListener()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()

