#!/usr/bin/env python3
"""Smoke test of the pipeline with text commands instead of speech.

Start the nodes first (see the README), then run:

    python3 tools/smoke_test.py             # no navigation server running
    python3 tools/smoke_test.py --with-nav  # tools/fake_nav_server.py or Nav2 running

It publishes commands on /commands, as the speech node would on /asr/text,
and checks what the task node reports on /task_event.
"""
import sys
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class Driver(Node):
    def __init__(self):
        super().__init__('smoke_test')
        self.t0 = time.time()
        self.log = []
        self.pub_cmd = self.create_publisher(String, '/commands', 10)
        self.pub_intent = self.create_publisher(String, '/intent_slot', 10)
        self.create_subscription(String, '/intent_slot', lambda m: self.add('/intent_slot', m.data), 10)
        self.create_subscription(String, '/task_event', lambda m: self.add('/task_event', m.data), 10)

    def add(self, topic, data):
        self.log.append((topic, data))
        print('  %6.2f s  %-13s %s' % (time.time() - self.t0, topic, data), flush=True)

    def say(self, text):
        print('  %6.2f s  %-13s %s' % (time.time() - self.t0, '/commands', text), flush=True)
        self.pub_cmd.publish(String(data=text))

    def wait(self, cond, timeout):
        end = time.time() + timeout
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.1)
            if cond():
                return True
        return False

    def seen(self, prefix, since=0):
        return any(t == '/task_event' and d.startswith(prefix) for t, d in self.log[since:])


def main():
    with_nav = '--with-nav' in sys.argv
    rclpy.init()
    n = Driver()
    results = []

    def check(name, ok):
        results.append((name, ok))
        print('%s: %s' % ('PASS' if ok else 'FAIL', name), flush=True)

    up = n.wait(lambda: n.count_subscribers('/commands') > 0 and n.count_publishers('/task_event') > 0
                and n.count_publishers('/detections') > 0, 20)
    check('intent, task and a detection source are running', up)
    n.wait(lambda: False, 1.0)

    n.say('find cup')
    check('"find cup" ends with FOUND target=cup', n.wait(lambda: n.seen('FOUND target=cup'), 15))

    mark = len(n.log)
    n.say('find the chair')
    check('"find the chair" drops the article and ends with FOUND target=chair',
          n.wait(lambda: n.seen('FOUND target=chair', mark), 15))

    mark = len(n.log)
    n.say('dance')
    n.wait(lambda: False, 2.0)
    check('an unknown command produces no intent', not any(t == '/intent_slot' for t, _ in n.log[mark:]))

    mark = len(n.log)
    n.say('go to garage')
    check('"go to garage" is refused as an unknown place',
          n.wait(lambda: n.seen('ERROR: place not found garage', mark), 10))

    mark = len(n.log)
    n.say('go to kitchen')
    if with_nav:
        check('"go to kitchen" starts navigation', n.wait(lambda: n.seen('NAV_STARTED place=kitchen', mark), 10))
        check('navigation to the kitchen succeeds', n.wait(lambda: n.seen('NAV_SUCCEEDED place=kitchen', mark), 20))

        mark = len(n.log)
        n.say('go to living room')
        check('"go to living room" starts navigation',
              n.wait(lambda: n.seen('NAV_STARTED place=living room', mark), 10))
        print('  %6.2f s  %-13s %s' % (time.time() - n.t0, '/intent_slot', 'CANCEL_NAV (sent by the test)'), flush=True)
        n.pub_intent.publish(String(data='CANCEL_NAV'))
        check('CANCEL_NAV cancels the goal', n.wait(lambda: n.seen('NAV_CANCELED place=living room', mark), 10))
    else:
        check('"go to kitchen" reports that no navigation server is running',
              n.wait(lambda: n.seen('NAV_SERVER_UNAVAILABLE', mark), 10))

    mark = len(n.log)
    n.say('find bottle')
    check('the task node still answers after a navigation request ("find bottle")',
          n.wait(lambda: n.seen('FOUND target=bottle', mark), 15))

    n.destroy_node()
    rclpy.try_shutdown()
    failed = [name for name, ok in results if not ok]
    print('RESULT: %d of %d checks passed' % (len(results) - len(failed), len(results)))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
