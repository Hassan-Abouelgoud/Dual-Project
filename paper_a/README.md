# Paper A: YOLOv10

**YOLOv10: Real-Time End-to-End Object Detection** (NeurIPS 2024)

- **Paper:** [arXiv 2405.14458](https://arxiv.org/abs/2405.14458)
- **Official code:** [THU-MIG/yolov10](https://github.com/THU-MIG/yolov10)
- **Team:** Hassan Abouelgoud, Ahmed Rashed, Mairoun Meachel
- **Our proposal:** [proposal_paper_a.md](proposal_paper_a.md) ([PDF](Proposal_Paper_A_YOLOv10.pdf))

We trained YOLOv10-N from scratch on part of COCO, exported it to ONNX, and ran it as the vision module of a simulated TurtleBot3 in ROS 2 and Gazebo.

| | |
|---|---|
| Accuracy on our COCO test split | 24.7% mAP@50:95, 36.7% mAP@50 |
| Speed on a Tesla T4 GPU | 10.1 ms per image, end to end |
| Speed in ROS 2 on a laptop CPU, with Gazebo running | about 4 FPS |

## Contents

- [Method](#method)
- [Folder structure](#folder-structure)
- [Training](#training)
- [Results](#results)
- [ROS 2 demo](#ros-2-demo)
- [How to Run](#how-to-run)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Status](#status)
- [Credits](#credits)

## Method

YOLOv10 removes the NMS post-processing step by training with two heads (one-to-many and one-to-one) and using only the one-to-one head at inference. It also uses a lighter classification head, spatial-channel decoupled downsampling, large-kernel depthwise convolutions and partial self-attention.

This matters for a robot because the network's output is already the final list of objects. Our ONNX model returns up to 300 rows of `x1, y1, x2, y2, score, class`, and the ROS 2 node only has to apply a confidence threshold.

## Folder structure

```
paper_a/
├── README.md
├── proposal_paper_a.md, Proposal_Paper_A_YOLOv10.pdf    # current proposal
├── proposal.md, proposal.pdf                            # earlier version
├── model/
│   └── testing-1/              # UA-DETRAC and TiROD tests: notebook, Kaggle outputs, PDF report, training results
├── results/
│   └── Video/                  # recordings of the ROS 2 tests
├── ros2/
│   ├── yolov10n_onnx/          # our trained model and its ROS 2 node (used in the videos)
│   ├── paper_a_detector/       # ROS 2 package for .pt weights, with a launch file
│   ├── sim_assets/             # bus billboard for the Gazebo world
│   └── run_all.sh              # builds and measures paper_a_detector
└── model.py, train.py          # placeholders; training was done on Kaggle
```

## Training

| Setting | Value |
|---|---|
| Model | YOLOv10-N, 80 COCO classes, trained from scratch (no pretrained weights) |
| Data | 30,000 images from COCO 2017, split 90% / 5% / 5% (validation and test: 1,500 images each) |
| Epochs | 100 (the best epoch was the last one) |
| Input size, batch size | 640 x 640, 64 |
| Optimizer | SGD, learning rate 0.01 falling to 0.0001, momentum 0.937, weight decay 0.0005 |
| Augmentation | Mosaic (off for the last 10 epochs), scaling, translation, horizontal flip, HSV colour changes |
| Hardware | Kaggle, Tesla T4 GPUs |
| Training time | 25.6 hours over 8 sessions |

![Training curves](model/testing-1/training_results/training_curves.png)

The accuracy was still rising slowly at epoch 100, so longer training would probably help. All training result files are in [training_results](model/testing-1/training_results/):

- [training_report.pdf](model/testing-1/training_results/training_report.pdf): the full training report
- [training_config.json](model/testing-1/training_results/training_config.json): every training setting
- [coco_split.json](model/testing-1/training_results/coco_split.json): the exact training, validation and test images
- [test_predictions.png](model/testing-1/training_results/test_predictions.png): example detections

## Results

### Accuracy

| Metric | Validation | Test |
|---|---|---|
| mAP@50:95 | 25.5% | **24.7%** |
| mAP@50 | 37.3% | **36.7%** |
| mAP@75 | 27.0% | 26.5% |
| AP, small objects | 12.6% | 11.5% |
| AP, medium objects | 28.3% | 27.2% |
| AP, large objects | 35.0% | 36.2% |
| Precision (confidence 0.25, IoU 0.5) | 73.6% | 72.6% |
| Recall (confidence 0.25, IoU 0.5) | 31.6% | 32.0% |

Validation and test results are close, so the validation score was a fair estimate for new COCO images. When the model reports an object it is usually right, but at this threshold it misses about two thirds of the labelled objects. Small objects are the hardest.

**Best and weakest classes** (AP@50:95 on the test split):

| Best | AP | Weakest | AP |
|---|---|---|---|
| giraffe | 64.2% | hair drier | 0.0% |
| elephant | 61.5% | toothbrush | 1.1% |
| zebra | 60.1% | handbag | 2.3% |
| stop sign | 54.3% | spoon | 3.9% |
| toilet | 53.1% | knife | 4.0% |

Large objects with a distinctive look do best. Small household items do worst.

### Compared with the paper

| | Paper (YOLOv10-N) | Ours |
|---|---|---|
| mAP@50:95 | 38.5% | 24.7% |
| Training images | about 118,000 | 27,000 |
| Epochs | 500 | 100 |
| Tested on | COCO val2017 (5,000 images) | our own split (1,500 images) |

The lower accuracy is expected with about a quarter of the images and a fifth of the epochs. Because the test images differ, this is not an exact comparison.

### Speed

| Where | Inference only | End to end |
|---|---|---|
| Tesla T4, PyTorch FP16 | 8.3 ms | 10.1 ms |
| Laptop CPU (Core i5-1135G7), ROS 2 node, Gazebo running | not measured | about 170 to 190 ms median delay, about 4 FPS |

The laptop delay is measured from receiving the camera image to receiving its detections. The paper reports 1.84 ms on a T4 using TensorRT, which we did not use.

### Tests on other datasets (quick test)

We also tested the model, without any further training, on two datasets it was not trained on: TiROD (recorded by a small mobile robot) and UA-DETRAC (traffic cameras).

**These are not final results.** They use only 100 images per dataset. The full test is still to be run.

| Dataset | Images | Objects | mAP@50 | mAP@50:95 | Precision | Recall |
|---|---|---|---|---|---|---|
| TiROD | 100 | 221 | 26.6% | 18.2% | 100.0% | 1.8% |
| UA-DETRAC | 100 | 531 | 77.7% | 60.1% | 76.0% | 60.8% |

Precision and recall use confidence 0.25 and IoU 0.5. Only classes shared with COCO are scored: bottle, chair, potted plant, bicycle and ball in TiROD, and car and bus in UA-DETRAC.

Each image was also tested with five kinds of simulated damage (mAP@50):

| Condition | TiROD | UA-DETRAC |
|---|---|---|
| Original | 26.6% | 77.7% |
| Low light | 19.7% | 63.3% |
| Motion blur | 4.8% | 63.7% |
| Gaussian noise | 13.9% | 52.1% |
| JPEG compression | 19.0% | 68.5% |
| Gaussian blur | 21.5% | 74.7% |

- **TiROD:** at confidence 0.25 the model finds only 4 of the 221 objects. Those few detections are correct, but the other objects are missed or scored below 0.25. Motion blur, which is common on a moving robot, does the most damage.
- **UA-DETRAC:** the model works much better on vehicles. Gaussian noise does the most damage.
- **Labels:** we used a YOLO-format copy of UA-DETRAC. It has no ignored regions, so detections of unlabelled vehicles may count as wrong. It stores class numbers only, so the car and bus classes were identified from how common and how large they are.

Full details and photos: [output_report.pdf](model/testing-1/output_report.pdf). Executed notebook: [cv-project-model-test-Outputs.ipynb](model/testing-1/cv-project-model-test-Outputs.ipynb).

## ROS 2 demo

```
Gazebo (TurtleBot3 camera)
        |
        v
/camera/image_raw --> yolov10_ros2_node.py --> /detections        (vision_msgs/Detection2DArray)
                                           --> /detections_image  (image with boxes)
```

The default TurtleBot3 world contains only pillars and walls, which are not COCO objects. We therefore place a picture of a bus and people in front of the robot.

| Test | Result | Video |
|---|---|---|
| Default world | Nothing detected in 50 frames (no false detections) | [test video](results/Video/yolov10n_ros2_turtlebot3_test.mp4) |
| Bus picture added, robot standing still | Person (mean score 0.69) and bus (0.64) in all 100 frames | same video |
| Robot drives about 1 m to the bus and back | Person in all 159 frames, bus in 57, a wrong "train" in 6 | [driving video](results/Video/yolov10n_ros2_turtlebot3_driving_boxes.mp4) |

While driving, the bus is lost when the robot gets close, because the camera then sees only part of it. It is found again on the way back.

## How to Run

Tested on ROS 2 Lyrical with Python 3.14. You also need `turtlebot3_gazebo`, `cv_bridge`, `vision_msgs`, `ros_gz_sim` and `rqt_image_view`. Run all commands from the root of this repository.

### 1. Set up Python (once)

```bash
python3 -m venv --system-site-packages ~/yolo_onnx_env
~/yolo_onnx_env/bin/pip install -r requirements.txt
```

`--system-site-packages` lets the environment use the ROS 2 Python packages.

### 2. Start the simulation

```bash
source /opt/ros/lyrical/setup.bash
export TURTLEBOT3_MODEL=waffle_pi
ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
```

### 3. Start the detector (second terminal)

```bash
source /opt/ros/lyrical/setup.bash
~/yolo_onnx_env/bin/python paper_a/ros2/yolov10n_onnx/yolov10_ros2_node.py --ros-args \
  -p publish_image:=true -p use_sim_time:=true
```

| Parameter | Default | Meaning |
|---|---|---|
| `image_topic` | `/camera/image_raw` | Camera topic to read |
| `conf_threshold` | `0.25` | Lowest score to report. A higher value gives fewer wrong detections but misses more objects |
| `publish_image` | `false` | Also publish the image with boxes on `/detections_image` |
| `use_gpu` | `false` | Use CUDA (needs `onnxruntime-gpu`) |
| `model_path`, `labels_path` | files next to the node | Use another model |

### 4. Add the bus picture and view the result (third terminal)

The picture is copied from the `ultralytics` package, so set up `~/yolo_env` first as described in the [paper_a_detector README](ros2/paper_a_detector/README.md).

```bash
source /opt/ros/lyrical/setup.bash
bash paper_a/ros2/sim_assets/spawn_billboard.sh
ros2 run rqt_image_view rqt_image_view /detections_image
```

To read the detections as text:

```bash
ros2 topic echo /detections --once
```

### Using `.pt` weights instead

The [paper_a_detector](ros2/paper_a_detector/README.md) package runs `.pt` weights through `ultralytics`, with a launch file and built-in speed measurements. Its README has the build and run steps. Do not run it together with the ONNX node, because both publish to `/detections`.

### UA-DETRAC and TiROD tests

Open [the notebook](model/testing-1/yolov10n-detrac-tirod-evaluation.ipynb) on Kaggle and follow the steps in its first cell. It tests the model under six image conditions and creates `output_report.pdf`. Set `QUICK_TEST = False` in the settings cell for the full test.

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| `No module named 'onnxruntime'` | Start the node with `~/yolo_onnx_env/bin/python`, not `python3` |
| `KeyError: 16` from `cv_bridge` | We saw this when pip's `opencv-python` 5 was used instead of the system OpenCV. Run `pip uninstall opencv-python` in that environment |
| No detections in the default world | Expected: it contains no COCO objects. Add the bus picture |
| Camera topic exists but sends no images | Press play in Gazebo |
| Jumping clock or mixed images | Two simulations are running. Close one |

## Limitations

- Accuracy is well below the paper's, because of the smaller training set and fewer epochs.
- In the quick test, the model missed almost all objects in TiROD, the dataset closest to our robot's view.
- About 4 FPS on a CPU is too slow for fast robot reactions.
- The ROS 2 demo uses one flat picture in one world. It shows that the pipeline works, not how accurate the model is in general.

## Status

Completed:

- [x] YOLOv10-N trained and tested on our COCO split
- [x] Training curves and result files added to the repository
- [x] ONNX export and ROS 2 node working with the TurtleBot3 camera
- [x] Demo videos
- [x] UA-DETRAC and TiROD quick test (100 images per dataset)

Remaining experiments and future work:

- UA-DETRAC and TiROD full test
- YOLOv10-N on the official COCO val2017 images
- YOLOv10-S training, and comparison with N
- Speed on a real Jetson Nano (only memory use was checked, on Kaggle)
- 640 against 320 input size (optional)
- HSV colour baseline on Gazebo frames

## Credits

- YOLOv10 by Wang et al., Tsinghua University: [paper](https://arxiv.org/abs/2405.14458), [code](https://github.com/THU-MIG/yolov10)
- [COCO dataset](https://cocodataset.org)
- The bus picture is the `bus.jpg` sample from [Ultralytics](https://github.com/ultralytics/ultralytics) (AGPL-3.0)
