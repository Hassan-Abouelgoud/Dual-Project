# TA meeting, Stage 0 (task 0.7)

**Bring:** `docs/suitability_report.md` (printed or on screen), this sheet, one laptop with the probe world running.
**Goal:** approval of the new focus. Afterwards: update `proposal_paper_b.md` and copy every answer into `docs/decisions.md` (table "TA answers").

## 1. Two-minute pitch

We rebuild the paper's two-robot grasp-and-transport in ROS 2 + Gazebo, keep everything fixed except the vision module, and improve task performance by changing only the vision. The paper's HSV + largest contour + centroid/area + proportional yaw pipeline is the **baseline**; a simulator-truth **oracle** is the upper bound. Every result is baseline vs. candidate under identical, paired conditions, tuned on development start poses and judged once on the paper's test configurations (fixed position and T6–T11).

## 2. Suitability result

- Decision: GO / NO-GO. Failed checks and workarounds: …
- Real-time factor with two cameras: … (laptops) → who runs trials.

## 3. Questions (README, section 10)

| # | Question | Our proposal | TA answer |
|---|----------|--------------|-----------|
| 1 | Approve the new focus: vision improvement instead of reproducing the synchronization? | Yes; synchronization kept as in the paper and frozen | |
| 2 | ROS 2 Jazzy + Gazebo Harmonic as the simulator? | Yes (suitability report) | |
| 3 | Include Stage 9 (learned detector vs. classical)? | Optional; only if time allows after Stage 8 | |
| 4 | Add a barrier ablation (run without synchronization)? | No (out of scope: not a vision change) | |
| 5 | Success criterion: reproduce the paper's trend that grip latency grows with approach asymmetry? | Report it as a sanity check of the environment, not as a criterion | |
| 6 | Number of trials? | 20 seeds at the fixed position + 5 seeds per configuration T6–T11, per pipeline (= 50 per pipeline) | |
| 7 | Deadline and deliverables (report, demo video, presentation, code)? | — | |

## 4. After the meeting (same day)

- [ ] Copy each answer into `docs/decisions.md` → "TA answers", with the date.
- [ ] Update `proposal_paper_b.md`: vision improvement focus, baseline and oracle, fixed environment, Stage 11 experiments, trial counts from Q6.
- [ ] If Q3 = yes: everyone runs `setup_windows.bat --with-torch`.
- [ ] Tick the last two boxes of the Stage 0 "Done when" list and open the Stage 1 branch.
