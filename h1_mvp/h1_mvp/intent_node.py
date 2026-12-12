import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

class IntentNode(Node):
    def __init__(self):
        super().__init__('intent_node')
        self.pub = self.create_publisher(String, '/intent_slot', 10)

        # استقبال أوامر نصية من الطرفية
        self.sub_cmd = self.create_subscription(
            String, '/commands', self._on_text, 10)

        # استقبال أوامر من الصوت (Vosk)
        self.sub_asr = self.create_subscription(
            String, '/asr/text', self._on_text, 10)

        self.get_logger().info('intent_node: listening to /commands and /asr/text')

    def _on_text(self, msg: String):
        """يُستدعى عند وصول رسالة من /commands أو /asr/text"""
        text = (msg.data or '').strip()
        if not text:
            return

        intent = self._parse_intent(text)
        if intent:
            out = String()
            out.data = intent
            self.pub.publish(out)
            self.get_logger().info(f'/intent_slot: "{intent}" (from "{text}")')
        else:
            self.get_logger().warn(f'Unrecognized command: "{text}"')

    @staticmethod
    def _drop_article(name: str) -> str:
        """"the kitchen" -> "kitchen": people say the article, the names do not have it."""
        for article in ('the ', 'a ', 'an '):
            if name.startswith(article):
                return name[len(article):].strip()
        return name

    def _parse_intent(self, text: str) -> str:
        """تحويل النص إلى صيغة نية (Intent) مفهومة من task_node"""
        t = text.lower()

        # مثال: "find the cup" أو "find cup"
        if t.startswith('find '):
            target = self._drop_article(t.replace('find ', '').strip())
            if target:
                return f'FIND_OBJECT:{target}'

        # مثال: "go to kitchen" أو "goto kitchen"
        if t.startswith('go to '):
            place = self._drop_article(t.replace('go to ', '').strip())
            if place:
                return f'GO_TO:{place}'

        if t.startswith('goto '):
            place = self._drop_article(t.replace('goto ', '').strip())
            if place:
                return f'GO_TO:{place}'

        # يمكن إضافة قواعد إضافية لاحقًا
        return ''

def main():
    rclpy.init()
    node = IntentNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()

