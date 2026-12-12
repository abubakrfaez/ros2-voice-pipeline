#!/usr/bin/env bash
# The pipeline with the house simulator: the intent node, the task node, the
# scripted vision node, the place server and a window with the house seen from
# above and a robot. Type "go to kitchen" in the window and press Enter.
# Closing the window stops everything.
#
# Arguments go to the launch file, for example:  run_house_demo.sh time_scale:=2.0
# Build the workspace first (colcon build in the workspace root).
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/../../.." && pwd)"   # tools -> repository -> src -> workspace

source "/opt/ros/${ROS_DISTRO:-humble}/setup.bash"
source "$WS/install/setup.bash"
export ROS_LOCALHOST_ONLY=1

# Two demos at once would answer every command twice.
NODES="$(ros2 node list --no-daemon --spin-time 2 2> /dev/null || true)"
if grep -q -x -E "/(asr_node|intent_node|task_node|house_sim)" <<< "$NODES"; then
    echo "Another demo of this pipeline is already running. Stop it first:"
    echo "Ctrl+C in its terminal, or close the window of the house simulator."
    exit 1
fi

exec ros2 launch h5_house_sim house_demo.launch.py "$@"
