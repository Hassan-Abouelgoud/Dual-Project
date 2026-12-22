# Paper Review: Hassan Abouelgoud

**Paper:** A. Wang, H. Chen, L. Liu, K. Chen, Z. Lin, J. Han, G. Ding. *YOLOv10: Real-Time End-to-End Object Detection.* NeurIPS 2024. [arXiv 2405.14458](https://arxiv.org/abs/2405.14458)

## Summary

**Problem.** YOLO detectors usually predict several boxes for the same object. A post-processing step called non-maximum suppression (NMS) removes the duplicates. NMS adds delay, and its settings are chosen by hand. The authors also argue that earlier YOLO networks do more computation than they need.

**Main idea: training without NMS.** During training, the model has two heads:

- The *one-to-many* head matches several predictions to each object, which gives a strong learning signal.
- The *one-to-one* head matches a single prediction to each object, so it learns to give one clean box.

A *consistent matching metric* makes both heads prefer the same best prediction. When the model runs, only the one-to-one head is used, so NMS is not needed.

**Network design.** For efficiency, the authors use a lighter classification head, downsampling split into two cheaper steps, and simpler blocks in stages with a lot of redundancy. For accuracy, they add large 7x7 depthwise kernels in the deep stages of the small models, and partial self-attention at the lowest resolution only.

**Results.** The paper presents six models (N, S, M, B, L, X), tested on COCO with a T4 GPU and TensorRT FP16. YOLOv10-N reaches 38.5 AP at 1.84 ms, and YOLOv10-X reaches 54.4 AP at 10.70 ms. YOLOv10-S is 1.8 times faster than RT-DETR-R18 at similar AP. YOLOv10-B has 46% lower latency than YOLOv9-C at the same AP.

## What We Did With This Paper

As a team, we did not only read the paper. We tried its ideas in our own project:

- **Training:** we trained YOLOv10-N from scratch on 27,000 COCO images for 100 epochs. It reached 24.7 mAP@50:95 on our test split of 1,500 images. The paper reports 38.5 with the full training set, 500 epochs and the official validation images, so the two numbers are not directly comparable.
- **Testing:** we ran a quick test on 100 images each from two new datasets. We measured 77.7 mAP@50 on UA-DETRAC (traffic cameras) and 26.6 on TiROD (a small mobile robot).
- **Deployment:** we exported the model to ONNX and ran it in a ROS 2 node with a simulated TurtleBot3. It detected the person in all 159 frames of our driving test.

This helped us see which claims of the paper matter most in practice, and we use these results in the points below.

## Strengths

1. **It solves a real deployment problem.** The output is already the final list of objects. When we wrote our ROS 2 node, we only had to apply a confidence threshold.
2. **The gain from removing NMS is clear.** In Table 1, YOLOv8-N and YOLOv10-N need almost the same time for the network itself (1.77 ms and 1.79 ms). With post-processing, YOLOv8-N needs 6.16 ms and YOLOv10-N only 1.84 ms.
3. **The ablation study is useful.** For YOLOv10-S, NMS-free training alone reduces latency by 4.63 ms while keeping 44.3 AP. Large kernels then add 0.4 AP and partial self-attention adds 1.4 AP.
4. **It is practical.** There are six sizes for different hardware, and the code and weights are public.

## Weaknesses

1. **Small models lose accuracy without NMS.** The authors report that one-to-many training with NMS is still better by 1.0 AP for N and 0.5 AP for S. These are the sizes most likely to be used on robots.
2. **The main results use one dataset.** They are on COCO, so they say little about other cameras and scenes. In our TiROD test, our model found only 4 of 221 objects at confidence 0.25. We trained it on much less data than the official one, so this does not measure the official model, but it shows why such tests matter.
3. **The speed results use one setup.** All latencies are for a T4 GPU with TensorRT. Our node ran at about 4 images per second on a laptop CPU with the simulator running, so the reported speed does not transfer directly to small robots.
4. **Training is expensive.** The models are trained from scratch for 500 epochs, with extra tests at 300. We could only afford 100 epochs on part of the data, and our accuracy was much lower. The paper does not show how the method behaves with limited data.
5. **Duplicates can still appear.** One-to-one training teaches the model to avoid duplicates but does not guarantee it. In one of our test images, the same oven received two boxes.

## Possible Improvements

1. **Reduce the accuracy gap in small models,** for example by letting a larger YOLOv10 model teach a smaller one (knowledge distillation).
2. **Pretrain on a larger dataset** such as Objects365. The authors say they did not do this because of limited computing resources.
3. **Test on more datasets and image conditions,** including robot cameras, low light and motion blur. Motion blur caused the largest drop in our TiROD quick test, from 26.6 to 4.8 mAP@50.
4. **Report speed on CPUs and small robot computers,** not only on a server GPU.
5. **Study training with fewer images and epochs,** which would help students and small teams.
