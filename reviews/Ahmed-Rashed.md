# Paper Review: YOLOv10: Real-Time End-to-End Object Detection

&#91;Ahmed Rashed\]

## Summary

The paper (Wang et al., NeurIPS 2024) targets two problems in YOLO detectors: the dependence on non-maximum suppression (NMS), which adds latency, and redundancy in the architecture. It proposes:

- **Consistent dual assignments.** A one-to-many head supplies rich supervision during training, and a one-to-one head is used alone at inference. Both share the same matching metric.
- **Efficiency-driven design.** A lightweight classification head, spatial-channel decoupled downsampling and rank-guided compact inverted blocks (CIB).
- **Accuracy-driven design.** Large-kernel convolutions (N and S only) and partial self-attention (PSA).

On COCO, the six models (N to X) reach 38.5 to 54.4 AP at 1.84 to 10.70 ms on a T4 GPU. Compared with YOLOv9-C, YOLOv10-B has 46% lower latency at the same AP.

## Strengths

1. Removing NMS gives a large end-to-end speed gain: on YOLOv8-S, latency drops from 7.07 to 2.44 ms.
2. YOLOv10 uses fewer parameters and FLOPs than YOLOv8 at every shared scale, with higher AP.
3. The consistent matching metric has a theoretical justification and reduces hyperparameter tuning.
4. Ablations show the contribution of the main components, and code and models are public.

## Weaknesses

1. **Limited accuracy for a very long training schedule.** The models train for 500 epochs from scratch. Table 19 shows that going from 300 to 500 epochs (67% more) adds only 0.7 to 0.9 AP:

| Model | AP at 300 epochs | AP at 500 epochs | Gain |
| --- | --- | --- | --- |
| N | 37.7 | 38.5 | 0.8 |
| S | 45.6 | 46.3 | 0.7 |
| M | 50.3 | 51.1 | 0.8 |
| B | 51.6 | 52.5 | 0.9 |
| L | 52.4 | 53.2 | 0.8 |
| X | 53.6 | 54.4 | 0.8 |

2. **Low absolute accuracy in the small models.** COCO is large and difficult, yet YOLOv10-N reaches only 38.5 AP (53.8 AP50). These values are competitive for its size, but may be insufficient for accuracy-critical uses.
3. **Weak small-object detection.** AP on small objects ranges from 18.9 (N) to 37.0 (X), far below large objects (54.6 to 70.9).
4. **NMS-free training costs accuracy.** One-to-many training with NMS is better by 1.0 AP for N, 0.5 for S and 0.2 for M, B and L. Only X shows no gap.
5. **Not the most accurate at every scale.** YOLOv10-S (46.3 AP) is below YOLOv9-S (46.7) and RT-DETR-R18 (46.5), although it is cheaper than RT-DETR-R18.
6. **No statistical significance.** No error bars are reported, while several design choices rest on differences of 0.1 to 0.3 AP.
7. **Limited evaluation scope.** Only COCO is used, with no pretraining on larger data such as Objects365 and no cross-domain tests.
8. **Incomplete ablations.** The main component ablations cover mostly S and M, and components are added cumulatively, so their interactions are unclear.
9. **High design and training cost.** Training uses 8 RTX 3090 GPUs (29.1 hours for M), and rank-guided block selection requires retraining as each stage is replaced.

## Possible Improvements

1. **Change the learning-rate schedule.** The paper uses linear decay from 0.01 to 0.0001. Compare it with cosine, one-cycle and warm-restart schedules at 300, 400 and 500 epochs. The goal is to reach the same or higher AP with fewer epochs. Early stopping on a held-out split could help control the epoch budget.
2. **Extend the Transformer component.** The model already includes PSA (self-attention plus a feed-forward network). Test PSA in additional stages or in the neck, or more PSA blocks in the larger models. The paper shows that two blocks on S raise AP from 46.3 to 46.5 for 0.1 ms extra latency, and that a full Transformer block was worse (46.0). Compare AP, small-object AP, latency and FLOPs.
3. **Target small objects.** Add a higher-resolution detection level or stronger multi-scale fusion, and measure the latency cost.
4. **Narrow the NMS-free gap.** Try distillation from the one-to-many head to the one-to-one head, especially for N and S.
5. **Strengthen the evaluation.** Pretrain on Objects365, test on other datasets and report the mean and standard deviation over several seeds.
