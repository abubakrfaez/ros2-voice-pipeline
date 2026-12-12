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

exec ros2 launch h5_house_sim house_demo.launch.py "$@"
