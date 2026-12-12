# ROS 2 Voice Command Pipeline

<p align="center">
  <img src="https://img.shields.io/badge/ROS_2-Humble-22314E?logo=ros&logoColor=white" alt="ROS 2 Humble"> <img src="https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white" alt="Python 3.10"> <img src="https://img.shields.io/badge/Ubuntu-22.04-E95420?logo=ubuntu&logoColor=white" alt="Ubuntu 22.04"> <img src="https://img.shields.io/badge/Licence-MIT-green" alt="MIT licence">
</p>

A ROS 2 Humble workspace that turns a spoken command into a robot task. A speech node (Vosk, offline) publishes what it heard. An intent node turns the sentence into a command such as `FIND_OBJECT:cup` or `GO_TO:kitchen`. A task node carries the command out: it watches the object detections for the requested object, or looks up the named place and sends a navigation goal to Nav2. Detections come from a YOLOv8 adapter on a camera topic, or from a scripted stand-in when there is no camera.

The code dates from November 2025. It is a minimum viable pipeline, not a finished robot application. [What was tested](#what-was-tested) says exactly what has been run, and [Known limitations](#known-limitations) says what is missing.

```text
microphone -> asr_node (Vosk) --/asr/text--+
typed text -------------------/commands----+-> intent_node --/intent_slot--> task_node

camera image -> yolo_adapter_node (YOLOv8) --+
vision_node (scripted stand-in) -------------+--/detections--> task_node

task_node --/task_event-->
task_node --get_place_pose (service)----> place_server
task_node --navigate_to_pose (action)---> Nav2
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
| `h0_house_world` | A Gazebo classic world: two rooms of 3 m by 3 m joined by a doorway, with a table and a cup in the kitchen, and a launch file |
| `h1_mvp` | `intent_node`, `task_node` and `vision_node`. The vision node is a stand-in that publishes a scripted list of detections once a second |
| `h2_yolo_adapter` | `yolo_adapter_node`: runs YOLOv8 (Ultralytics) on a camera image topic and publishes the detected class names on `/detections` |
| `h3_msgs` | `GetPlacePose.srv`: a place name in, a `PoseStamped` out |
| `h3_place_server` | `place_server`: answers `get_place_pose` from the places in `config/places.yaml` (kitchen, living_room, charging_station) |
| `h3_nav_house` | Placeholder for the Nav2 setup of the house world. No nodes yet |
| `h4_voice` | `asr_node` (microphone to text with Vosk, optionally limited to a list of phrases) and `tts_node` (text to speech with pyttsx3) |
| `h6_voice_cmd` | `voice_listener`: turns the words open, close and home on `/voice_cmd`, in English or Arabic, into a gripper goal and a MoveIt planning request for a TurtleBot3 with an arm. It is separate from the pipeline above |
| `tools/` | Test and demo scripts, described below |

## Requirements

- Ubuntu 22.04 with ROS 2 Humble. The ROS packages used are named in each `package.xml`: `rclpy`, `std_msgs`, `sensor_msgs`, `geometry_msgs`, `nav2_msgs`, `cv_bridge`, `gazebo_ros`, `moveit_msgs` and `control_msgs`.
- Python packages for the interpreter that ROS uses (`/usr/bin/python3`): `vosk`, `pyaudio`, `pyttsx3` and `ultralytics`, which brings PyTorch.
- System packages: `portaudio19-dev` to build PyAudio, and `espeak-ng` and `alsa-utils` for speech output.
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

**Without a microphone or a camera.** This starts the intent, vision and task nodes, the place server and a stand-in navigation server, sends typed commands and checks the answers:

```bash
bash src/ros2-voice-pipeline/tools/run_smoke_test.sh
```

It ends with `RESULT: 10 of 10 checks passed`.

**By voice.** This starts the same nodes with the microphone node and prints what was heard, the intent and the task events. The script limits the speech node to ten commands: "find" with one of the objects of the scripted vision node, and "go to" with one of the places of the place server. Say "find cup" or "go to kitchen", and stop it with Ctrl+C:

```bash
bash src/ros2-voice-pipeline/tools/run_voice_demo.sh
```

Output of a run in which the two commands were played as synthetic speech:

```text
Listening. Say "find cup" or "go to kitchen". Ctrl+C stops.
Objects: cup, bottle, person, chair, book, tv, remote.
Places: kitchen, living room, charging station.
Only these commands are listened for, so other speech may be heard as one of them.
Navigation is a stand-in server: goals succeed after 3 s and no robot moves.
   12.5 s  heard   go to kitchen
   12.5 s  intent  GO_TO:kitchen
   12.5 s  task    NAV_REQUEST place=kitchen
   12.5 s  task    NAV_STARTED place=kitchen
   15.5 s  task    NAV_SUCCEEDED place=kitchen
   21.5 s  heard   find cup
   21.5 s  intent  FIND_OBJECT:cup
   21.5 s  task    STARTED target=cup
   25.5 s  task    FOUND target=cup source=detections
   25.5 s  task    IDLE
```

**Counted trial.** With `--trial` the same script shows the ten commands one at a time, gives eight seconds for each, and ends with a line such as `RESULT: 10 of 10 spoken commands were carried out`. A command counts when its task ends in a `FOUND` or `NAV_SUCCEEDED` event. The result and the node logs are saved in `voice_trials/` in the workspace. With `--record` the microphone is recorded there as well, as `trial.wav`:

```bash
bash src/ros2-voice-pipeline/tools/run_voice_demo.sh --trial
```

**By hand.** Each line runs in its own terminal, after `source install/setup.bash`:

| What | Command |
|---|---|
| Intent, task and scripted vision | `ros2 launch h1_mvp h1_mvp.launch.py` |
| The same, with the microphone node | `ros2 launch h1_mvp mvp_pipeline.launch.py` |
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

Run on 12 December 2026 on Ubuntu 22.04.5, ROS 2 Humble, Python 3.10.12, Gazebo 11.10.2, vosk 0.3.45, PyAudio 0.2.14, pyttsx3 2.99, ultralytics 8.4.235, PyTorch 2.14.1 (CPU) and NumPy 1.26.4.

| Check | Result |
|---|---|
| Build | `colcon build` finishes for all eight packages |
| Typed commands, `tools/run_smoke_test.sh` | 10 of 10 checks pass: an object is found, a leading "the" is dropped, an unknown command is ignored, an unknown place is refused, a navigation goal is sent, succeeds and is cancelled against the stand-in server, and the task node still answers afterwards |
| Speech model alone, recorded human speech | In free dictation, 7 of 8 short recordings transcribed exactly. The recordings are the speaker test samples that ship with ALSA, such as "front left" |
| Speech model alone, synthetic commands | 72 recordings: the ten commands of the demo, "find the cup" and "go to the kitchen", each in six eSpeak NG voices. In free dictation 24 gave the right command: 5 of 48 for "find ..." and 19 of 24 for "go to ...". Limited to the ten commands, 68 or 69 did, depending on the run. A list of the single words gave 63 to 66 |
| Speech model alone, other speech | 99 recordings that are not commands: 45 synthetic sentences and single words in two voices, and the nine ALSA samples. Limited to the ten commands, the model heard 3 of them as a command, for example "front right" as "find remote" |
| Whole chain from sound | The 72 command recordings were played into a virtual sound device that `asr_node` recorded from, with the list of the demo script. 71 ended in a `FOUND` or `NAV_SUCCEEDED` event. The miss was "find tv" in one voice, heard as "find". With a list of the single words, 64 did. With no list, 2 of the 12 recordings of one voice did |
| Counted trial, synthetic speech | `run_voice_demo.sh --trial`, with the ten commands played in one eSpeak NG voice into the virtual sound device, reported 10 of 10. With one command left out, two replaced by other commands and one played late, it reported 6 of 10 |
| Speech output | `tts_node` spoke a sentence sent on `/tts/text`, and "Found cup." for `FOUND:cup` on `/task_result`. Both were confirmed by recording the sound output |
| YOLO adapter | The sample picture `bus.jpg` of Ultralytics was published at 2 Hz. The node reported a bus (0.87), four persons (0.86 to 0.33) and a false skateboard (0.25). "find bus" and "find person" ended with `FOUND`, and "find cup" did not |
| House world | Starts in Gazebo without a window (`gui:=false`) with its 13 models and the ground plane |
| `voice_listener` | Starts. With no arm running it reports that the gripper server and the MoveIt service are not available |

Not covered by these checks: a person speaking into the microphone, a real camera, Nav2 driving a robot, and the arm.

## Known limitations

- **Commands.** Only `find <object>` and `go to <place>` are understood, and only at the start of the sentence. A leading "the", "a" or "an" is dropped. Any other extra word becomes part of the name, so "find my cup" looks for an object called "my cup" and never finds it.
- **Speech.** In free dictation the small Vosk model often mishears short words, as the table shows. `asr_node` therefore has a `vocabulary` parameter, a list of the only phrases to listen for, separated by commas, and `tools/run_voice_demo.sh` sets it to its ten commands. The launch files do not set it. With the list, other speech can be heard as one of the commands: "thank you very much", played as synthetic speech, came out as "find remote". The model path is fixed in the code.
- **Detections.** The task node only looks at detections that arrive after the command. The YOLO adapter publishes only when its list changes unless `only_publish_on_change` is false, so an object already in view can be missed. Its `max_fps` parameter is declared but not applied, and its default confidence threshold of 0.10 lets weak false detections through.
- **Speech output.** `tts_node` waits for results on `/task_result`, while the task node publishes on `/task_event`, so task events are not spoken yet. Text sent on `/tts/text` is spoken.
- **Navigation.** Tested only against the stand-in server in `tools/`. No map of the house world is included, and `h3_nav_house` is still empty.
- **Arm.** `h6_voice_cmd` listens on `/voice_cmd`, which no node here publishes, and it needs a gripper controller and MoveIt.

## History

The first commit is the code as recovered from a backup of November 2025. The commits after it are the changes made in December 2026 to get it running again:

- `task_node` waited for the reply of the place server inside a subscription callback, which blocked it for good after the first `go to` command. The place lookup and the navigation goal now use callbacks. `CANCEL_NAV` could not be reached and is now handled, and the node reports how a goal ended.
- `place_server` accepts spoken names with spaces, such as "living room" for `living_room`.
- `asr_node` can be limited to a list of phrases, and `intent_node` drops a leading article.
- `h0_house_world` and `h6_voice_cmd` were not registered with ROS after a build, and one launch file of `h1_mvp` was not installed.
- The nodes exit quietly on Ctrl+C.
- `tools/` and this README were added.

## Licence

MIT, see [LICENSE](LICENSE). Not included, and under their own licences: the Vosk model (Apache 2.0) and Ultralytics YOLOv8 with its weights (AGPL-3.0).
