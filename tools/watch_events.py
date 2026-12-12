#!/usr/bin/env python3
"""Prints what the pipeline says, one line per message:

    /asr/text      what the speech node heard
    /intent_slot   the command the intent node made of it
    /task_event    what the task node did

Stop with Ctrl+C.
"""
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

LABELS = {'/asr/text': 'heard', '/intent_slot': 'intent', '/task_event': 'task'}


class Watcher(Node):
    def __init__(self):
        super().__init__('watch_events')
        self.t0 = time.time()
        for topic in LABELS:
            self.create_subscription(String, topic, lambda msg, t=topic: self.show(t, msg.data), 10)

    def show(self, topic, text):
        print('%7.1f s  %-7s %s' % (time.time() - self.t0, LABELS[topic], text), flush=True)


def main():
    rclpy.init()
    node = Watcher()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
