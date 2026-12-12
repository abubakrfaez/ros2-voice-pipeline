#!/usr/bin/env bash
# Starts the intent, vision and task nodes, the place server and the stand-in
# navigation server, runs tools/smoke_test.py against them, then stops them.
# Build the workspace first (colcon build in the workspace root).
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/../../.." && pwd)"   # tools -> repository -> src -> workspace

source "/opt/ros/${ROS_DISTRO:-humble}/setup.bash"
source "$WS/install/setup.bash"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-87}"
export ROS_LOCALHOST_ONLY=1

LOGS="$(mktemp -d)"
setsid ros2 launch h1_mvp h1_mvp.launch.py > "$LOGS/launch.log" 2>&1 &
P1=$!
setsid ros2 run h3_place_server place_server_node --ros-args \
    --params-file "$HERE/../h3_place_server/config/places.yaml" > "$LOGS/place_server.log" 2>&1 &
P2=$!
setsid python3 "$HERE/fake_nav_server.py" > "$LOGS/fake_nav_server.log" 2>&1 &
P3=$!
# Each command runs in its own process group (setsid), so stopping the group
# also stops the nodes that ros2 launch and ros2 run started.
trap 'kill -TERM -- -$P1 -$P2 -$P3 2>/dev/null; wait 2>/dev/null; echo "node logs: $LOGS"' EXIT

python3 "$HERE/smoke_test.py" --with-nav
