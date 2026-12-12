#!/usr/bin/env python3
"""The house simulator without ROS: a window with the house and the robot.

    python3 h5_house_sim/run_without_ros.py

Type "go to kitchen" in the window and press Enter. Needs matplotlib and PyYAML.
"""
try:
    from h5_house_sim.no_ros import main
except ModuleNotFoundError as error:
    if error.name != 'yaml':
        raise
    raise SystemExit('%s\nThe simulator needs matplotlib and PyYAML: pip install matplotlib pyyaml' % error)

main()
