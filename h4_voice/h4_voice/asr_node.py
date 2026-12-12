import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String
from vosk import Model, KaldiRecognizer
import pyaudio, json, os

class ASRNode(Node):
    def __init__(self):
        super().__init__('asr_node')
        self.pub = self.create_publisher(String, '/asr/text', 10)

        # Optional list of the only phrases to listen for, separated by commas,
        # for example "find cup, find bottle, go to kitchen". Single words work
        # as well. Empty means free dictation.
        self.declare_parameter('vocabulary', '')
        listed = str(self.get_parameter('vocabulary').value).lower().split(',')
        phrases = [' '.join(p.split()) for p in listed if p.strip()]

        model_path = os.path.expanduser('~/models/vosk-model-small-en-us-0.15')
        if not os.path.exists(model_path):
            self.get_logger().error(f"Model not found at {model_path}")
            return

        self.get_logger().info('Loading Vosk model...')
        self.model = Model(model_path)
        if phrases:
            # "[unk]" stands for any sound that is not in the list.
            self.rec = KaldiRecognizer(self.model, 16000, json.dumps(phrases + ['[unk]']))
            self.get_logger().info(f'Listening only for {len(phrases)} phrases: {", ".join(phrases)}')
        else:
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
            text = ' '.join(w for w in (result.get('text') or '').split() if w != '[unk]')
            if text:
                msg = String(); msg.data = text
                self.pub.publish(msg)
                confs = [w.get('conf', 1.0) for w in result.get('result', []) if w.get('word') != '[unk]']
                note = f' (lowest word confidence {min(confs):.2f})' if confs else ''
                self.get_logger().info(f'/asr/text: "{text}"{note}')
        # يمكن إضافة partial لاحقًا

def main():
    rclpy.init()
    node = ASRNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()

if __name__ == '__main__':
    main()

