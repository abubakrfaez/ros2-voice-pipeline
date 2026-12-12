# ROS 2 Voice Command Pipeline

<p align="center">
  <img src="https://img.shields.io/badge/ROS_2-Humble-22314E?logo=ros&logoColor=white" alt="ROS 2 Humble"> <img src="https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white" alt="Python 3.10"> <img src="https://img.shields.io/badge/Ubuntu-22.04-E95420?logo=ubuntu&logoColor=white" alt="Ubuntu 22.04"> <img src="https://img.shields.io/badge/Licence-MIT-green" alt="MIT licence">
</p>

A ROS 2 Humble workspace that turns a spoken command into a robot task. A speech node (Vosk, offline) publishes what it heard. An intent node turns the sentence into a command such as `FIND_OBJECT:cup` or `GO_TO:kitchen`. A task node carries the command out: it watches the object detections for the requested object, or looks up the named place and sends a navigation goal to Nav2. Detections come from a YOLOv8 adapter on a camera topic, or from a scripted stand-in when there is no camera.

The repository also holds a small house simulator: a kitchen, a living room and a bathroom seen from above, with a robot that drives to the place a `go to` command names.

<p align="center">
  <img src="docs/house_sim.gif" alt="The house simulator: the robot drives from the charging station to the bathroom and then to the kitchen" width="820">
</p>

The picture shows the commands `go to bathroom` and `go to kitchen` carried out in the simulator, at about twice the real speed. The simulator can be tried on its own, without ROS, with one command: see [Try it](#try-it).

The pipeline dates from November 2025 and is a minimum viable one, not a finished robot application. The simulator was added in December 2026. [What was tested](#what-was-tested) says exactly what has been run, and [Known limitations](#known-limitations) says what is missing.

```text
microphone -> asr_node (Vosk) --/asr/text--+
typed text -------------------/commands----+-> intent_node --/intent_slot--> task_node

camera image -> yolo_adapter_node (YOLOv8) --+
vision_node (scripted stand-in) -------------+--/detections--> task_node

task_node --/task_event-->
task_node --get_place_pose (service)----> place_server
task_node --navigate_to_pose (action)---> Nav2, or house_sim (the simulator)
```

## What a command does

| You say or type | `/intent_slot` | What the task node does | `/task_event` |
|---|---|---|---|
| `find cup` | `FIND_OBJECT:cup` | Waits for a `/detections` message that contains `cup` | `STARTED target=cup`, then `FOUND target=cup source=detections` |
| `go to kitchen` | `GO_TO:kitchen` | Asks the place server for the pose of `kitchen`, then sends it to Nav2 as a `NavigateToPose` goal | `NAV_REQUEST place=kitchen`, `NAV_STARTED place=kitchen`, then `NAV_SUCCEEDED place=kitchen` |
| `go to garage` | `GO_TO:garage` | Asks the place server, which does not know the place | `NAV_REQUEST place=garage`, then `ERROR: place not found garage` |
| anything else | nothing | The intent node logs `Unrecognized command` | nothing |

All topics carry `std_msgs/String`. The task node also accepts `CANCEL`, `RESET` and `CANCEL_NAV` on `/intent_slot`. The intent node does not produce these three yet.

## Packages

| Package | Contents |
|---|---|
| `h0_house_world` | A Gazebo classic world: a kitchen and a living room of 3 m by 3 m and a bathroom of 2 m by 2 m, joined by doorways, with a table and a cup in the kitchen, and a launch file |
| `h1_mvp` | `intent_node`, `task_node` and `vision_node`. The vision node is a stand-in that publishes a scripted list of detections once a second |
| `h2_yolo_adapter` | `yolo_adapter_node`: runs YOLOv8 (Ultralytics) on a camera image topic and publishes the detected class names on `/detections` |
| `h3_msgs` | `GetPlacePose.srv`: a place name in, a `PoseStamped` out |
| `h3_place_server` | `place_server`: answers `get_place_pose` from the places in `config/places.yaml` (kitchen, living_room, bathroom, charging_station) |
| `h3_nav_house` | Placeholder for the Nav2 setup of the house world. No nodes yet |
| `h4_voice` | `asr_node` (microphone to text with Vosk, optionally limited to a list of phrases) and `tts_node` (text to speech with pyttsx3) |
| `h5_house_sim` | `house_sim`: a window with the house seen from above and a simulated robot. It answers the `navigate_to_pose` action in place of Nav2: it plans a path around the walls and through the doorways and drives the robot along it. The floor plan is read from the world file of `h0_house_world` and the places from `places.yaml`. `run_without_ros.py` opens the same window without ROS |
| `h6_voice_cmd` | `voice_listener`: turns the words open, close and home on `/voice_cmd`, in English or Arabic, into a gripper goal and a MoveIt planning request for a TurtleBot3 with an arm. It is separate from the pipeline above |
| `tools/` | Test and demo scripts, described below |

## Requirements

- Ubuntu 22.04 with ROS 2 Humble. The ROS packages used are named in each `package.xml`: `rclpy`, `std_msgs`, `sensor_msgs`, `geometry_msgs`, `nav2_msgs`, `cv_bridge`, `gazebo_ros`, `moveit_msgs` and `control_msgs`.
- Python packages for the interpreter that ROS uses (`/usr/bin/python3`): `vosk`, `pyaudio`, `pyttsx3` and `ultralytics`, which brings PyTorch.
- System packages: `portaudio19-dev` to build PyAudio, and `espeak-ng` and `alsa-utils` for speech output.
- For the house simulator: matplotlib with a window toolkit, PyQt5 or Tk, and PyYAML. On Ubuntu these are the packages `python3-matplotlib`, `python3-tk` and `python3-yaml`. The desktop installation of ROS 2 Humble (`ros-humble-desktop`) brings matplotlib, PyQt5 and PyYAML.
- NumPy below 2 for the YOLO node. The `cv_bridge` of Humble is built against NumPy 1 and fails under NumPy 2 with `_ARRAY_API not found`.
- The Vosk model `vosk-model-small-en-us-0.15` from <https://alphacephei.com/vosk/models>, unpacked in `~/models/`.
- The YOLOv8n weights file `yolov8n.pt`. Ultralytics downloads it on first use if no local path is given.

ROS 2 nodes run with the system interpreter, so a virtual environment is not picked up by itself. On the test machine the extra Python packages are in a virtual environment at `~/ros2_ws/venv`, with an empty file named `COLCON_IGNORE` inside so that colcon skips the folder, and they reach the nodes through `PYTHONPATH`:

```bash
export PYTHONPATH=~/ros2_ws/venv/lib/python3.10/site-packages:$PYTHONPATH
```

`tools/run_voice_demo.sh` does this itself when that folder exists.

## Build

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone https://github.com/abubakrfaez/ros2-voice-pipeline.git
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
```

## Try it

**The simulator alone, without ROS.** This needs only Python 3 with matplotlib and PyYAML (`pip install matplotlib pyyaml`), and no build. In the folder of the repository:

```bash
python3 h5_house_sim/run_without_ros.py
```

A window opens with the house seen from above and the robot at the charging station. Type `go to kitchen` in the window and press Enter, and the robot drives there. The other places are `living room`, `bathroom` and `charging station`. The window, the floor plan, the path planner and the robot are those of the ROS node. The command is read by the simulator itself, in place of the intent node, the task node and the place server, so only `go to <place>` is understood here. `--speed 2` lets the robot move twice as fast.

Everything below needs ROS 2 and the workspace built, and the commands are given from the folder of the workspace. Run one demo at a time. Two at once would answer every command twice, so the demo scripts refuse to start while another one is running.

**Without a microphone or a camera.** This starts the intent, vision and task nodes, the place server and a stand-in navigation server, sends typed commands and checks the answers:

```bash
bash src/ros2-voice-pipeline/tools/run_smoke_test.sh
```

It ends with `RESULT: 10 of 10 checks passed`.

**In the house simulator.** This starts the same nodes with the house simulator in place of the stand-in navigation server, and opens its window:

```bash
bash src/ros2-voice-pipeline/tools/run_house_demo.sh
```

The window shows the house from above with the robot at the charging station. Type `go to kitchen` in the window and press Enter. The task node asks the place server for the pose of the kitchen and sends it as a goal, the simulator plans a path around the walls and through the doorways, and the robot drives there. The other places are `living room`, `bathroom` and `charging station`, and `find cup` works as well. The messages of the pipeline are listed beside the map. A command given while the robot is on its way replaces the trip. Closing the window stops all nodes. The script passes its arguments on to the launch file, which takes `time_scale:=2.0` for a robot twice as fast and `gui:=false` to run without the window.

**By voice.** This starts the same nodes with the microphone node and prints what was heard, the intent and the task events. The script limits the speech node to eleven commands: "find" with one of the objects of the scripted vision node, and "go to" with one of the places of the place server. Say "find cup" or "go to kitchen", and stop it with Ctrl+C:

```bash
bash src/ros2-voice-pipeline/tools/run_voice_demo.sh
```

Output of a run in which the two commands were played as synthetic speech:

```text
Listening. Say "find cup" or "go to kitchen". Ctrl+C stops.
Objects: cup, bottle, person, chair, book, tv, remote.
Places: kitchen, living room, bathroom, charging station.
Only these commands are listened for, so other speech may be heard as one of them.
Navigation is a stand-in server: goals succeed after 3 s and no robot moves.
   12.8 s  heard   go to kitchen
   12.8 s  intent  GO_TO:kitchen
   12.8 s  task    NAV_REQUEST place=kitchen
   12.8 s  task    NAV_STARTED place=kitchen
   15.8 s  task    NAV_SUCCEEDED place=kitchen
   21.6 s  heard   find cup
   21.6 s  intent  FIND_OBJECT:cup
   21.6 s  task    STARTED target=cup
   25.5 s  task    FOUND target=cup source=detections
   25.5 s  task    IDLE
```

**With the simulator.** With `--sim` the voice demo uses the house simulator in place of the stand-in navigation server, so a spoken "go to bathroom" moves the robot in the window:

```bash
bash src/ros2-voice-pipeline/tools/run_voice_demo.sh --sim
```

A navigation goal now takes as long as the trip. The end of the output of a run in which "go to kitchen" and "go to bathroom" were played as synthetic speech:

```text
Navigation is the house simulator: the robot moves in its window. Closing the window ends the demo.
   12.5 s  heard   go to kitchen
   12.5 s  intent  GO_TO:kitchen
   12.5 s  task    NAV_REQUEST place=kitchen
   12.5 s  task    NAV_STARTED place=kitchen
   19.0 s  task    NAV_SUCCEEDED place=kitchen
   24.8 s  heard   go to bathroom
   24.8 s  intent  GO_TO:bathroom
   24.8 s  task    NAV_REQUEST place=bathroom
   24.8 s  task    NAV_STARTED place=bathroom
   41.2 s  task    NAV_SUCCEEDED place=bathroom
```

**Counted trial.** With `--trial` the same script counts down ten seconds, then shows the eleven commands one at a time, gives eight seconds for each, and ends with a line such as `RESULT: 11 of 11 spoken commands were carried out`. A command counts when its task ends in a `FOUND` or `NAV_SUCCEEDED` event. The result and the node logs are saved in `voice_trials/` in the workspace. With `--record` the microphone is recorded there as well, as `trial.wav`:

```bash
bash src/ros2-voice-pipeline/tools/run_voice_demo.sh --trial
```

**By hand.** Each line runs in its own terminal, after `source install/setup.bash`:

| What | Command |
|---|---|
| Intent, task and scripted vision | `ros2 launch h1_mvp h1_mvp.launch.py` |
| The same, with the microphone node | `ros2 launch h1_mvp mvp_pipeline.launch.py` |
| Intent, task, scripted vision, place server and house simulator | `ros2 launch h5_house_sim house_demo.launch.py` |
| The house simulator alone | `ros2 run h5_house_sim house_sim` |
| Speech in, speech out, intent and task | `ros2 launch h4_voice voice_stack.launch.py` |
| Speech output only | `ros2 launch h4_voice tts.launch.py` |
| The microphone node, limited to a list of phrases | `ros2 run h4_voice asr_node --ros-args -p vocabulary:="find cup, go to kitchen"` |
| Place server | `ros2 run h3_place_server place_server_node --ros-args --params-file src/ros2-voice-pipeline/h3_place_server/config/places.yaml` |
| YOLO adapter | `ros2 run h2_yolo_adapter yolo_adapter_node --ros-args -p model_path:=/path/to/yolov8n.pt -p only_publish_on_change:=false` |
| A picture in place of a camera | `python3 src/ros2-voice-pipeline/tools/publish_image.py picture.jpg` |
| The house world in Gazebo | `ros2 launch h0_house_world gazebo_house.launch.py` |
| A typed command | `ros2 topic pub --once /commands std_msgs/msg/String "{data: 'find cup'}"` |
| A sentence to speak | `ros2 topic pub --once /tts/text std_msgs/msg/String "{data: 'hello'}"` |
| Watch the result | `ros2 topic echo /task_event` |

The scripted vision node and the YOLO adapter both publish `/detections`, so run one of them, not both. With `YOLO_OFFLINE=true` in the environment, Ultralytics treats the machine as offline and sends no usage statistics.

## What was tested

Run on 12 December 2026 on Ubuntu 22.04.5, ROS 2 Humble, Python 3.10.12, Gazebo 11.10.2, vosk 0.3.45, PyAudio 0.2.14, pyttsx3 2.99, ultralytics 8.4.235, PyTorch 2.14.1 (CPU), NumPy 1.26.4, and matplotlib 3.10.9 with PyQt5 5.15.6.

| Check | Result |
|---|---|
| Build | `colcon build` finishes for all nine packages |
| Typed commands, `tools/run_smoke_test.sh` | 10 of 10 checks pass: an object is found, a leading "the" is dropped, an unknown command is ignored, an unknown place is refused, a navigation goal is sent, succeeds and is cancelled against the stand-in server, and the task node still answers afterwards |
| House simulator, its parts without ROS | `python3 -m pytest h5_house_sim/test` passes its 12 tests, with no window. The world file is read as three floors, twelve walls and the table. The four places are free and the walls are not. Every path between two places keeps the robot clear of the walls and the table, and the path to the bathroom goes through its doorway. A point inside a wall or outside the house gets no path. The robot arrives at every place facing the way the place asks for, and a new command replaces the trip under way |
| House simulator in the pipeline, `tools/run_sim_test.sh` | 13 of 13 checks pass with typed commands and no window. "go to kitchen" and "go to bathroom" end in `NAV_SUCCEEDED` with the robot at the place. On the way to the bathroom the centre of the robot, which has a radius of 0.18 m, came no nearer than 0.26 m to a wall or the table. `CANCEL_NAV` stops the robot between two places, a goal inside a wall is refused, a newer command replaces the trip under way, and the robot returns to the charging station. The 13 checks pass as well with the window open, drawn off screen |
| House simulator, its window | The window was drawn off screen, with Qt's offscreen platform. Key presses sent to it through Qt wrote "go to bathroom" on its command line, Enter sent the command, and the robot arrived. Closing the window ended the simulator, and the launch file stopped the other nodes when the simulator ended. The same was done with `run_without_ros.py`, where "find cup" and "go to garage" were answered with a message and left the robot where it was |
| Speech model alone, recorded human speech | In free dictation, 7 of 8 short recordings transcribed exactly. The recordings are the speaker test samples that ship with ALSA, such as "front left" |
| Speech model alone, synthetic commands | 78 recordings: the eleven commands of the demo, "find the cup" and "go to the kitchen", each in six eSpeak NG voices. In free dictation 24 or 25 gave the right command, depending on the run: 4 or 5 of 48 for "find ..." and 20 of 30 for "go to ...". Limited to the eleven commands, 73 to 75 did. A list of the single words gave 67 to 70 |
| Speech model alone, other speech | 99 recordings that are not commands: 45 synthetic sentences and single words in two voices, and the nine ALSA samples. Limited to the eleven commands, the model heard 3 of them as a command, for example "front right" as "find remote" |
| Whole chain from sound | The 78 command recordings were played into a virtual sound device that `asr_node` recorded from, with the list of the demo script. In one run all 78 ended in a `FOUND` or `NAV_SUCCEEDED` event, and in a second run 77 did: "find the cup" in one voice was heard as "find book cup". With a list of the single words, 64 did. With no list, 5 of the 13 recordings of one voice did in one run and 3 in a second |
| Counted trial, synthetic speech | `run_voice_demo.sh --trial`, with the eleven commands played in one eSpeak NG voice into the virtual sound device, reported 11 of 11. With one command left out, two replaced by other commands and one played late, it reported 7 of 11 |
| Voice with the simulator | `run_voice_demo.sh --sim`, with the window drawn off screen and "go to kitchen" and "go to bathroom" played as synthetic speech into the virtual sound device. Both ended in `NAV_SUCCEEDED` after the robot of the simulator had driven there, 1.84 m and 6.60 m. The demo ended when the simulator ended, and in a second run on Ctrl+C |
| Two demos at once | With the house demo running, `run_voice_demo.sh`, alone and with `--sim` or `--trial`, and a second `run_house_demo.sh` each refused to start. With the voice demo running, `run_house_demo.sh` and a second voice demo refused as well |
| Speech output | `tts_node` spoke a sentence sent on `/tts/text`, and "Found cup." for `FOUND:cup` on `/task_result`. Both were confirmed by recording the sound output |
| YOLO adapter | The sample picture `bus.jpg` of Ultralytics was published at 2 Hz. The node reported a bus (0.87), four persons (0.86 to 0.33) and a false skateboard (0.25). "find bus" and "find person" ended with `FOUND`, and "find cup" did not |
| House world | Starts in Gazebo without a window (`gui:=false`) with its 18 models and the ground plane |
| `voice_listener` | Starts. With no arm running it reports that the gripper server and the MoveIt service are not available |

Not covered by these checks: a person speaking into the microphone, a real camera, Nav2 driving a robot, and the arm.

## Known limitations

- **Commands.** Only `find <object>` and `go to <place>` are understood, and only at the start of the sentence. A leading "the", "a" or "an" is dropped. Any other extra word becomes part of the name, so "find my cup" looks for an object called "my cup" and never finds it.
- **Speech.** In free dictation the small Vosk model often mishears short words, as the table shows. `asr_node` therefore has a `vocabulary` parameter, a list of the only phrases to listen for, separated by commas, and `tools/run_voice_demo.sh` sets it to its eleven commands. The launch files do not set it. With the list, other speech can be heard as one of the commands: "thank you very much", played as synthetic speech, came out as "find remote". The model path is fixed in the code.
- **Detections.** The task node only looks at detections that arrive after the command. The YOLO adapter publishes only when its list changes unless `only_publish_on_change` is false, so an object already in view can be missed. Its `max_fps` parameter is declared but not applied, and its default confidence threshold of 0.10 lets weak false detections through.
- **Speech output.** `tts_node` waits for results on `/task_result`, while the task node publishes on `/task_event`, so task events are not spoken yet. Text sent on `/tts/text` is spoken.
- **Navigation.** Tested against the stand-in server in `tools/` and against the house simulator, not against Nav2. The simulator is a simple one: a round robot that turns on the spot and drives straight lines at a constant speed, with no sensors, no physics and no error in its position. No Nav2 map of the house world is included, and `h3_nav_house` is still empty.
- **Arm.** `h6_voice_cmd` listens on `/voice_cmd`, which no node here publishes, and it needs a gripper controller and MoveIt.

## History

The first commit is the code as recovered from a backup of November 2025. The commits after it are the changes made in December 2026 to get it running again and to show it at work:

- `task_node` waited for the reply of the place server inside a subscription callback, which blocked it for good after the first `go to` command. The place lookup and the navigation goal now use callbacks. `CANCEL_NAV` could not be reached and is now handled, and the node reports how a goal ended.
- `place_server` accepts spoken names with spaces, such as "living room" for `living_room`.
- `asr_node` can be limited to a list of phrases, and `intent_node` drops a leading article.
- `h0_house_world` and `h6_voice_cmd` were not registered with ROS after a build, and one launch file of `h1_mvp` was not installed.
- The nodes exit quietly on Ctrl+C and when a launch file shuts them down.
- `tools/` and this README were added.
- A bathroom was added to the house world and to the places, and the package `h5_house_sim` with the house simulator was added.

## Licence

MIT, see [LICENSE](LICENSE). Not included, and under their own licences: the Vosk model (Apache 2.0) and Ultralytics YOLOv8 with its weights (AGPL-3.0).
