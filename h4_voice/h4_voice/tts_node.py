#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import threading
import queue
import re
import pyttsx3
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String
from rcl_interfaces.msg import SetParametersResult


def build_sentence_from_task_result(s: str) -> str:
    """
    أمثلة:
      "FOUND:cup"   -> "Found cup."
      "NAV_REQUEST place=kitchen" -> "Navigation request: kitchen."
      أي نص آخر -> يُعاد مع تحسين بسيط في التنسيق.
    """
    s = (s or "").strip()
    if not s:
        return ""

    m = re.match(r'\s*FOUND\s*:\s*(.+)\s*', s, flags=re.IGNORECASE)
    if m:
        obj = m.group(1).strip().replace('_', ' ')
        return f"Found {obj}."

    m = re.match(r'\s*NAV_REQUEST\s+place\s*=\s*(.+)\s*', s, flags=re.IGNORECASE)
    if m:
        place = m.group(1).strip().replace('_', ' ')
        return f"Navigation request: {place}."

    # تحضير عام: حرف أول كبير ونقطة في النهاية إذا لزم
    sent = s[0].upper() + s[1:] if s else s
    if sent and not re.search(r'[.!?]$', sent):
        sent += '.'
    return sent


class TTSNode(Node):
    def __init__(self):
        super().__init__('tts_node')

        # ====== Parameters ======
        self.declare_parameter('enabled', True)
        self.declare_parameter('auto_bind', True)   # الاشتراك التلقائي في /task_result
        self.declare_parameter('rate', 180)         # كلمات/دقيقة تقريبي
        self.declare_parameter('volume', 1.0)       # 0.0 .. 1.0
        self.declare_parameter('voice', '')         # اسم/جزء اسم الصوت أو فهرس

        self.enabled = self.get_parameter('enabled').get_parameter_value().bool_value
        self.auto_bind = self.get_parameter('auto_bind').get_parameter_value().bool_value
        self.rate = int(self.get_parameter('rate').get_parameter_value().integer_value)
        self.volume = float(self.get_parameter('volume').get_parameter_value().double_value)
        self.voice_pref = self.get_parameter('voice').get_parameter_value().string_value

        # ====== TTS Engine ======
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', int(self.rate))
        self.engine.setProperty('volume', max(0.0, min(1.0, float(self.volume))))
        self._select_voice(self.voice_pref)

        # ====== Queue & Worker Thread ======
        self.queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker.start()

        # ====== Subscriptions ======
        self.sub_tts = self.create_subscription(String, '/tts/text', self.cb_tts_text, 10)
        self.sub_task = None
        if self.auto_bind:
            self.sub_task = self.create_subscription(String, '/task_result', self.cb_task_result, 10)

        # ====== Dynamic params ======
        self.add_on_set_parameters_callback(self._on_params_changed)

        self.get_logger().info('[TTS] tts_node started (enabled=%s, auto_bind=%s, rate=%d, volume=%.2f)' %
                               (self.enabled, self.auto_bind, self.rate, self.volume))

    # ====== Callbacks ======
    def cb_tts_text(self, msg: String):
        if not msg or not msg.data:
            return
        if not self.enabled:
            self.get_logger().info('[TTS] (disabled) %s' % msg.data)
            return
        # أولوية أعلى: نفرّغ الطابور ونتكلم فوراً
        self._speak(msg.data, priority=True)

    def cb_task_result(self, msg: String):
        if not msg or not msg.data:
            return
        if not self.enabled:
            self.get_logger().info('[TTS] (disabled auto) %s' % msg.data)
            return
        sentence = build_sentence_from_task_result(msg.data)
        if sentence:
            self._speak(sentence, priority=False)

    # ====== Engine & Queue ======
    def _worker_loop(self):
        while not self.stop_event.is_set():
            try:
                text = self.queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                self.get_logger().info(f'[TTS] {text}')
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception as e:
                self.get_logger().error(f'[TTS] Engine error: {e}')

    def _flush_queue(self):
        while not self.queue.empty():
            try:
                self.queue.get_nowait()
            except queue.Empty:
                break

    def _speak(self, text: str, priority: bool = False):
        text = (text or '').strip()
        if not text:
            return
        if priority:
            self._flush_queue()
        self.queue.put(text)

    # ====== Voice Selection ======
    def _select_voice(self, pref: str):
        try:
            voices = self.engine.getProperty('voices')
            if isinstance(pref, str) and pref.strip():
                pref = pref.strip()
                # إذا أعطي رقمًا
                if pref.isdigit():
                    idx = int(pref)
                    if 0 <= idx < len(voices):
                        self.engine.setProperty('voice', voices[idx].id)
                        self.get_logger().info(f'[TTS] Voice set by index: {idx}')
                        return
                # بحث بالاسم/اللغة
                pref_low = pref.lower()
                for v in voices:
                    name = (getattr(v, 'name', '') or '').lower()
                    lang = ','.join(getattr(v, 'languages', []) or [])  # قد تكون قائمة بايتات في بعض الأنظمة
                    if pref_low in name or (isinstance(lang, str) and pref_low in lang.lower()):
                        self.engine.setProperty('voice', v.id)
                        self.get_logger().info(f'[TTS] Voice set by match: {v.name}')
                        return
                self.get_logger().warning(f'[TTS] Voice "{pref}" not found; keeping default.')
            # إبقاء الافتراضي إن لم تُحدد تفضيل
        except Exception as e:
            self.get_logger().warning(f'[TTS] Voice selection failed: {e}')

    # ====== Dynamic params ======
    def _on_params_changed(self, params):
        try:
            for p in params:
                if p.name == 'enabled':
                    self.enabled = bool(p.value)
                elif p.name == 'auto_bind':
                    new_val = bool(p.value)
                    # ملاحظة: لا توجد API لإلغاء الاشتراك ديناميكيًا؛ نعتمد على الفلاغ
                    self.auto_bind = new_val
                elif p.name == 'rate':
                    self.rate = int(p.value)
                    try:
                        self.engine.setProperty('rate', self.rate)
                    except Exception:
                        pass
                elif p.name == 'volume':
                    self.volume = max(0.0, min(1.0, float(p.value)))
                    try:
                        self.engine.setProperty('volume', self.volume)
                    except Exception:
                        pass
                elif p.name == 'voice':
                    self.voice_pref = str(p.value)
                    self._select_voice(self.voice_pref)
            return SetParametersResult(successful=True)
        except Exception as e:
            self.get_logger().error(f'[TTS] Param callback error: {e}')
            return SetParametersResult(successful=False)

    # ====== Shutdown ======
    def destroy_node(self):
        try:
            self.stop_event.set()
            self.worker.join(timeout=1.5)
            try:
                self.engine.stop()
            except Exception:
                pass
        finally:
            super().destroy_node()


def main():
    rclpy.init()
    node = TTSNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

