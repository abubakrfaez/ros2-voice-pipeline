#!/usr/bin/env bash
# Starts the pipeline with the house simulator, without its window and three
# times faster than real time, runs tools/sim_test.py against it, then stops it.
# Build the workspace first (colcon build in the workspace root).
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/../../.." && pwd)"   # tools -> repository -> src -> workspace

source "/opt/ros/${ROS_DISTRO:-humble}/setup.bash"
source "$WS/install/setup.bash"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-87}"
export ROS_LOCALHOST_ONLY=1

LOGS="$(mktemp -d)"
setsid ros2 launch h5_house_sim house_demo.launch.py gui:=false time_scale:=3.0 > "$LOGS/launch.log" 2>&1 &
P1=$!
# The launch runs in its own process group (setsid), so stopping the group also stops its nodes.
trap 'kill -TERM -- -$P1 2>/dev/null; wait 2>/dev/null; echo "node logs: $LOGS"' EXIT

python3 "$HERE/sim_test.py"
