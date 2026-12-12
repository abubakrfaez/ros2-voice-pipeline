import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from vosk import Model, KaldiRecognizer
import pyaudio, json, os

class ASRNode(Node):
    def __init__(self):
        super().__init__('asr_node')
        self.pub = self.create_publisher(String, '/asr/text', 10)

        model_path = os.path.expanduser('~/models/vosk-model-small-en-us-0.15')
        if not os.path.exists(model_path):
            self.get_logger().error(f"Model not found at {model_path}")
            return

        self.get_logger().info('Loading Vosk model...')
        self.model = Model(model_path)
        self.rec = KaldiRecognizer(self.model, 16000)
        self.rec.SetWords(True)
        self.get_logger().info('Model loaded successfully! 🎧')

        # استخدم الجهاز الافتراضي (PulseAudio) بوضع None
        self.pa = pyaudio.PyAudio()
        try:
            self.stream = self.pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                input_device_index=None,  # ← الافتراضي (pulse/default)
                frames_per_buffer=4000
            )
        except Exception as e:
            self.get_logger().error(f"Failed to open microphone: {e}")
            return

        self.stream.start_stream()
        info = self.pa.get_default_input_device_info()
        self.get_logger().info(f"Microphone stream started via default device: {info.get('name')}")
        self.timer = self.create_timer(0.08, self.process_audio)

    def process_audio(self):
        data = self.stream.read(4000, exception_on_overflow=False)
        if not data:
            return
        if self.rec.AcceptWaveform(data):
            result = json.loads(self.rec.Result())
            text = (result.get('text') or '').strip()
            if text:
                msg = String(); msg.data = text
                self.pub.publish(msg)
                self.get_logger().info(f'/asr/text: "{text}"')
        # يمكن إضافة partial لاحقًا

def main():
    rclpy.init()
    node = ASRNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()

