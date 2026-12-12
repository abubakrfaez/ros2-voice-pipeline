#!/usr/bin/env python3
"""Counted voice trial: shows the commands one at a time and reports which
of them the pipeline carried out.

Started by tools/run_voice_demo.sh --trial, which also starts the nodes.
The first command appears after a countdown of ten seconds. No key is needed.

For each command it prints the words to say and then waits up to eight
seconds for the speech node to hear them. If the intent node makes the right
intent of what was heard, it waits for the task node to finish the task:
a FOUND event for "find ...", a NAV_SUCCEEDED event for "go to ...".
Say each command once, right after it appears.

The result is printed, and saved as trial.txt and trial.json in the folder
given with --out.
"""
import argparse
import json
import os
import sys
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

START_DELAY = 10      # seconds between the instructions and the first command
HEAR_WINDOW = 8.0     # seconds to be heard after the prompt
FINISH_WINDOW = 12.0  # seconds for the task to finish once the command was understood
QUIET = 1.5           # seconds without a speech result before the next prompt


def expected(command):
    """"find cup" -> ("FIND_OBJECT:cup", "FOUND target=cup")"""
    if command.startswith('find '):
        name = command[len('find '):]
        return 'FIND_OBJECT:' + name, 'FOUND target=' + name
    if command.startswith('go to '):
        name = command[len('go to '):]
        return 'GO_TO:' + name, 'NAV_SUCCEEDED place=' + name
    raise ValueError('not a "find ..." or "go to ..." command: "%s"' % command)


class Trial(Node):
    def __init__(self):
        super().__init__('voice_trial')
        self.log = []  # (time, topic, text)
        self.pub_intent = self.create_publisher(String, '/intent_slot', 10)
        for topic in ('/asr/text', '/intent_slot', '/task_event'):
            self.create_subscription(String, topic, lambda msg, t=topic: self.log.append((time.time(), t, msg.data)), 10)

    def wait(self, cond, timeout):
        end = time.time() + timeout
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.1)
            if cond():
                return True
        return False

    def since(self, mark, topic):
        return [(t, text) for t, tp, text in self.log[mark:] if tp == topic]

    def searching(self):
        """True while the task node looks for an object."""
        state = False
        for _, text in self.since(0, '/task_event'):
            if text.startswith('STARTED '):
                state = True
            elif text.startswith('IDLE'):
                state = False
        return state

    def navigating(self):
        """True while a navigation goal is on its way."""
        state = False
        for _, text in self.since(0, '/task_event'):
            if text.startswith('NAV_STARTED '):
                state = True
            elif text.startswith(('NAV_SUCCEEDED ', 'NAV_CANCELED ', 'NAV_FAILED ')):
                state = False
        return state

    def settle(self):
        """Before a prompt: no task left over from a misheard command, and a moment of silence."""
        self.wait(lambda: False, 1.0)  # a command spoken late is heard here, not in the next turn
        self.wait(lambda: not self.navigating(), 8.0)
        if self.searching():
            self.pub_intent.publish(String(data='RESET'))
            self.wait(lambda: not self.searching(), 2.0)

        def quiet():
            heard = self.since(0, '/asr/text')
            return not heard or time.time() - heard[-1][0] >= QUIET
        self.wait(quiet, 6.0)


def main():
    parser = argparse.ArgumentParser(description='Counted voice trial of the pipeline.')
    parser.add_argument('--commands', required=True, help='the commands to ask for, separated by commas')
    parser.add_argument('--out', required=True, help='folder for trial.txt and trial.json')
    args = parser.parse_args()
    commands = [' '.join(c.split()) for c in args.commands.lower().split(',') if c.strip()]
    for command in commands:
        expected(command)

    rclpy.init()
    n = Trial()
    lines = []

    def say(text=''):
        print(text, flush=True)
        lines.append(text)

    # The speech node, the intent node, the task node and a detection source.
    up = n.wait(lambda: n.count_publishers('/asr/text') > 0 and n.count_subscribers('/asr/text') > 1
                and n.count_publishers('/task_event') > 0 and n.count_publishers('/detections') > 0, 30)
    if not up:
        print('The nodes did not start. Their logs are in %s' % args.out)
        sys.exit(1)
    n.wait(lambda: False, 2.0)

    say('Voice trial: %d commands, one at a time.' % len(commands))
    say('Say each command once, right after it appears. There are %d seconds for each.' % HEAR_WINDOW)
    say('The first command appears in %d seconds.' % START_DELAY)
    for left in range(START_DELAY, 0, -1):
        if left <= 3:
            print('  %d' % left, flush=True)
        n.wait(lambda: False, 1.0)
    say()
    rows = []
    for i, command in enumerate(commands, 1):
        intent, done = expected(command)
        n.settle()
        mark = len(n.log)
        t0 = time.time()
        say('[%2d/%d]  SAY:  %s' % (i, len(commands), command))

        understood = n.wait(lambda: any(text == intent for _, text in n.since(mark, '/intent_slot')), HEAR_WINDOW)
        carried_out = understood and n.wait(
            lambda: any(text.startswith(done) for _, text in n.since(mark, '/task_event')), FINISH_WINDOW)

        heard = n.since(mark, '/asr/text')
        row = {
            'number': i,
            'say': command,
            'prompt_time': round(t0, 2),
            'heard': [{'seconds': round(t - t0, 1), 'text': text} for t, text in heard],
            'understood': understood,
            'carried_out': carried_out,
        }
        what = ', '.join('"%s"' % text for _, text in heard) if heard else 'nothing'
        if carried_out:
            end = [t for t, text in n.since(mark, '/task_event') if text.startswith(done)][0]
            row['seconds_to_finish'] = round(end - t0, 1)
            verdict = 'OK, %s after %.1f s' % (done.split()[0], end - t0)
        elif understood:
            verdict = 'understood, but no %s within %d s' % (done.split()[0], FINISH_WINDOW)
        else:
            verdict = 'not carried out'
        say('         heard %s: %s' % (what, verdict))
        rows.append(row)

    passed = sum(1 for row in rows if row['carried_out'])
    result = 'RESULT: %d of %d spoken commands were carried out' % (passed, len(rows))
    say()
    say(result)

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, 'trial.txt'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    with open(os.path.join(args.out, 'trial.json'), 'w') as f:
        json.dump({'hear_window_s': HEAR_WINDOW, 'finish_window_s': FINISH_WINDOW,
                   'carried_out': passed, 'commands': len(rows), 'rows': rows}, f, indent=2)
        f.write('\n')
    print('Saved: %s' % os.path.join(args.out, 'trial.txt'), flush=True)

    n.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
