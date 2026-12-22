# Paper Review: Mairoun

**Paper:** A. Wang et al. *YOLOv10: Real-Time End-to-End Object Detection.* NeurIPS 2024. [arXiv 2405.14458](https://arxiv.org/abs/2405.14458)

## Summary

The main goal of this paper is to make real-time object detection faster without sacrificing too much accuracy. Previous YOLO versions depend on non-maximum suppression (NMS) to remove repeated bounding boxes after prediction. Although this works well, it adds extra processing time, which can be a problem in real-time applications such as robotics.

YOLOv10 introduces a dual label assignment strategy. During training, the one-to-many head allows multiple predictions to learn from the same object, while the one-to-one head learns to produce a single prediction for each object. Both heads use a consistent matching metric. During inference, only the one-to-one head is used, removing the need for NMS.

The authors also improve the architecture by using a lightweight classification head, more efficient downsampling and simpler blocks where computation is redundant. Large convolution kernels and partial self-attention are introduced to improve feature extraction and accuracy.

The paper introduces six model sizes, making it possible to choose between speed and accuracy depending on the available hardware. On COCO, YOLOv10-N achieves 38.5 AP with a latency of 1.84 ms, while YOLOv10-X achieves 54.4 AP with a latency of 10.70 ms using a T4 GPU and TensorRT FP16.

## Relation to Our Project

What I found interesting about this paper is how its ideas relate to our robotics project. Our team trained YOLOv10-N from scratch using 27,000 COCO images for 100 epochs and achieved 24.7 mAP@50:95 on a test split of 1,500 images. This is lower than the reported result, but our training resources and evaluation setup were different.

We also tested the model on UA-DETRAC and TiROD using 100 images from each dataset. The model achieved 77.7 mAP@50 on UA-DETRAC compared to 26.6 on TiROD. This difference highlights the importance of testing a detector in the environment where it will actually be used.

Finally, we exported the model to ONNX and integrated it into a ROS 2 node with a simulated TurtleBot3. The model detected the person in all 159 frames of our driving test. However, the processing speed was around 4 images per second on a laptop CPU while running the simulator, showing that deployment performance depends heavily on the hardware and runtime environment.

## Strengths

1. **Suitable for real-time applications.** Removing NMS makes the inference pipeline simpler. This is especially useful in robotics, where detection results need to be processed continuously.
2. **Good balance between speed and accuracy.** The different model sizes allow users to select a model based on their application instead of always using the largest and most accurate version.
3. **The improvements are supported by experiments.** The ablation study helps explain the contribution of each design choice. For example, partial self-attention improves YOLOv10-S by 1.4 AP.
4. **Easy to integrate into practical projects.** The availability of public code and weights makes the model accessible. In our ROS 2 implementation, we only needed to apply a confidence threshold to the model's final predictions.

## Weaknesses

1. **Limited evaluation outside COCO.** The paper mainly evaluates the models on COCO. This makes it difficult to judge their performance in specialized environments, especially with mobile robot cameras.
2. **Hardware-dependent performance.** The reported latency is measured using a T4 GPU with TensorRT. These results do not necessarily represent the speed achievable on a CPU or a small robotic platform.
3. **High training requirements.** Training for 500 epochs on the full dataset requires resources that may not be available to students or small research teams. Our own training setup illustrates this limitation, although our results cannot be directly compared with the official results.
4. **NMS-free detection still has limitations.** Smaller models lose some accuracy compared with one-to-many detection using NMS. Also, one-to-one training does not completely guarantee that duplicate boxes will never appear.
5. **Robustness needs further investigation.** In our TiROD experiment, motion blur reduced mAP@50 from 26.6 to 4.8. Although this was our locally trained model rather than the official model, it shows why challenging camera conditions deserve more attention.

## Possible Improvements

1. Fine-tune the model using images collected from mobile robots to improve its performance in the target environment.
2. Include motion blur, low-light conditions and other realistic image augmentations during training, then evaluate whether they improve robustness.
3. Evaluate the complete detection pipeline on CPUs and embedded devices, including inference speed and memory usage, rather than focusing only on GPU latency.
4. Investigate transfer learning and knowledge distillation to improve smaller models when training data and computational resources are limited.
5. Study the remaining duplicate predictions and missed detections to improve the reliability of NMS-free detection without introducing unnecessary processing overhead.

Overall, I think YOLOv10 is a useful step toward simpler and faster object detection. Its NMS-free approach is particularly relevant to robotics, but accuracy, robustness and hardware limitations still need to be considered before using it in real-world applications.
