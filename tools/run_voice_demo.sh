#!/usr/bin/env bash
# Voice demo: microphone -> asr_node -> intent_node -> task_node.
#
# Also starts the scripted vision node, the place server and the stand-in
# navigation server (no robot moves), and prints what was heard, the intent
# and the task events. Say "find cup" or "go to kitchen". Stop with Ctrl+C.
#
# Needs the workspace built (colcon build), the Python packages vosk and
# pyaudio, and the model in ~/models/vosk-model-small-en-us-0.15.
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/../../.." && pwd)"   # tools -> repository -> src -> workspace

source "/opt/ros/${ROS_DISTRO:-humble}/setup.bash"
source "$WS/install/setup.bash"
export ROS_LOCALHOST_ONLY=1

# Python packages installed into a "venv" folder of the workspace are used if present.
PYVER="$(python3 -c 'import sys; print("python%d.%d" % sys.version_info[:2])')"
if [ -d "$WS/venv/lib/$PYVER/site-packages" ]; then
    export PYTHONPATH="$WS/venv/lib/$PYVER/site-packages:$PYTHONPATH"
fi

if [ ! -d "$HOME/models/vosk-model-small-en-us-0.15" ]; then
    echo "The speech model is missing: ~/models/vosk-model-small-en-us-0.15"
    exit 1
fi
if command -v pactl > /dev/null && pactl get-source-mute @DEFAULT_SOURCE@ 2> /dev/null | grep -q yes; then
    echo "NOTE: the microphone is muted in the sound settings. Unmute it, or nothing will be heard."
fi

LOGS="$(mktemp -d)"
setsid ros2 run h4_voice asr_node > "$LOGS/asr_node.log" 2>&1 &
P1=$!
setsid ros2 launch h1_mvp h1_mvp.launch.py > "$LOGS/launch.log" 2>&1 &
P2=$!
setsid ros2 run h3_place_server place_server_node --ros-args \
    --params-file "$HERE/../h3_place_server/config/places.yaml" > "$LOGS/place_server.log" 2>&1 &
P3=$!
setsid python3 "$HERE/fake_nav_server.py" > "$LOGS/fake_nav_server.log" 2>&1 &
P4=$!
# Each command runs in its own process group (setsid), so stopping the group
# also stops the nodes that ros2 launch and ros2 run started.
trap 'kill -TERM -- -$P1 -$P2 -$P3 -$P4 2>/dev/null; wait 2>/dev/null; echo; echo "stopped. node logs: $LOGS"' EXIT

echo "Loading the speech model..."
for _ in $(seq 1 60); do
    grep -q -E 'Microphone stream started|Failed to open microphone|Model not found|Error' "$LOGS/asr_node.log" 2> /dev/null && break
    sleep 0.5
done
grep -E 'Microphone stream started|Failed to open microphone|Model not found|Error' "$LOGS/asr_node.log" | sed 's/^.*\]: //' || true
echo 'Listening. Say "find cup" or "go to kitchen". Ctrl+C stops.'
echo "Navigation is a stand-in server: goals succeed after 3 s and no robot moves."
python3 "$HERE/watch_events.py"
