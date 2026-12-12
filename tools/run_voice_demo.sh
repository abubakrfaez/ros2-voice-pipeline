#!/usr/bin/env bash
# Voice demo: microphone -> asr_node -> intent_node -> task_node.
#
# Also starts the scripted vision node, the place server and the stand-in
# navigation server (no robot moves), and prints what was heard, the intent
# and the task events. Say "find cup" or "go to kitchen". Stop with Ctrl+C.
#
# The speech node is told to listen only for the commands listed below
# (its vocabulary parameter). Without that limit the small model often
# mishears short words.
#
#   run_voice_demo.sh                    free use, until Ctrl+C
#   run_voice_demo.sh --sim              the same, with the house simulator in place of the
#                                        stand-in server: a robot moves in a window
#   run_voice_demo.sh --trial            counted trial: shows the commands one at a
#                                        time and reports how many were carried out
#   run_voice_demo.sh --trial --record   the same, and records the microphone
#
# A trial saves its result and the node logs in voice_trials/ in the workspace,
# outside this repository. With --record that folder also gets trial.wav.
#
# Needs the workspace built (colcon build), the Python packages vosk and
# pyaudio, and the model in ~/models/vosk-model-small-en-us-0.15.
set -eo pipefail

MODE=demo
RECORD=no
SIM=no
for arg in "$@"; do
    case "$arg" in
        --trial) MODE=trial ;;
        --record) RECORD=yes ;;
        --sim) SIM=yes ;;
        *) echo "Usage: run_voice_demo.sh [--sim | --trial [--record]]"; exit 2 ;;
    esac
done
if [ "$RECORD" = yes ] && [ "$MODE" != trial ]; then
    echo "--record only works together with --trial."
    exit 2
fi
if [ "$SIM" = yes ] && [ "$MODE" = trial ]; then
    echo "--sim does not work together with --trial."
    exit 2
fi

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

# Two demos at once would answer every command twice.
NODES="$(ros2 node list --no-daemon --spin-time 2 2> /dev/null || true)"
if grep -q -x -E "/(asr_node|intent_node|task_node|house_sim)" <<< "$NODES"; then
    echo "Another demo of this pipeline is already running. Stop it first:"
    echo "Ctrl+C in its terminal, or close the window of the house simulator."
    exit 1
fi

# The commands to listen for: the objects of the scripted vision node and the places of places.yaml.
VOCABULARY="find cup, find bottle, find person, find chair, find book, find tv, find remote"
VOCABULARY="$VOCABULARY, go to kitchen, go to living room, go to bathroom, go to charging station"

if [ "$MODE" = trial ]; then
    LOGS="$WS/voice_trials/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$LOGS"
else
    LOGS="$(mktemp -d)"
fi
setsid ros2 run h4_voice asr_node --ros-args -p vocabulary:="$VOCABULARY" > "$LOGS/asr_node.log" 2>&1 &
P1=$!
setsid ros2 launch h1_mvp h1_mvp.launch.py > "$LOGS/launch.log" 2>&1 &
P2=$!
setsid ros2 run h3_place_server place_server_node --ros-args \
    --params-file "$HERE/../h3_place_server/config/places.yaml" > "$LOGS/place_server.log" 2>&1 &
P3=$!
if [ "$SIM" = yes ]; then
    setsid ros2 run h5_house_sim house_sim --ros-args \
        -p places_file:="$HERE/../h3_place_server/config/places.yaml" > "$LOGS/house_sim.log" 2>&1 &
else
    setsid python3 "$HERE/fake_nav_server.py" > "$LOGS/fake_nav_server.log" 2>&1 &
fi
P4=$!
P5=""
P6=""
if [ "$RECORD" = yes ]; then
    if command -v parecord > /dev/null; then
        date +%s.%N > "$LOGS/recording_started_at.txt"
        setsid parecord --rate=16000 --channels=1 --format=s16le --file-format=wav "$LOGS/trial.wav" &
        P5=$!
    else
        echo "parecord is not installed, so the trial runs without a recording."
    fi
fi
# Each command runs in its own process group (setsid), so stopping the group
# also stops the nodes that ros2 launch and ros2 run started.
trap 'kill -TERM -- -$P1 -$P2 -$P3 -$P4 ${P5:+-$P5} ${P6:+-$P6} 2>/dev/null; wait 2>/dev/null; echo; echo "stopped. node logs: $LOGS"' EXIT

echo "Loading the speech model..."
for _ in $(seq 1 60); do
    grep -q -E 'Microphone stream started|Failed to open microphone|Model not found|Error' "$LOGS/asr_node.log" 2> /dev/null && break
    sleep 0.5
done
grep -E 'Microphone stream started|Failed to open microphone|Model not found|Error' "$LOGS/asr_node.log" | sed 's/^.*\]: //' || true
if [ "$MODE" = trial ]; then
    if [ -n "$P5" ]; then
        echo "The microphone is recorded to $LOGS/trial.wav. The file stays on this computer."
    fi
    python3 "$HERE/voice_trial.py" --commands "$VOCABULARY" --out "$LOGS"
    exit 0
fi
echo 'Listening. Say "find cup" or "go to kitchen". Ctrl+C stops.'
echo "Objects: cup, bottle, person, chair, book, tv, remote."
echo "Places: kitchen, living room, bathroom, charging station."
echo "Only these commands are listened for, so other speech may be heard as one of them."
if [ "$SIM" = yes ]; then
    echo "Navigation is the house simulator: the robot moves in its window. Closing the window ends the demo."
    setsid python3 "$HERE/watch_events.py" &
    P6=$!
    wait "$P4" || { echo "The simulator ended with an error:"; tail -n 5 "$LOGS/house_sim.log"; }
    exit 0
fi
echo "Navigation is a stand-in server: goals succeed after 3 s and no robot moves."
python3 "$HERE/watch_events.py"
