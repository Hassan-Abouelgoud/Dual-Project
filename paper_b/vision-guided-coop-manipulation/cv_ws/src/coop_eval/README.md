# coop_eval: ground truth and offline scoring (Stage 3)

Run from the repository's root folder. The dataset itself is described in `docs/dataset.md`.

```bash
ros2 run coop_eval record_gt --set dev                 # only drives that are still missing
ros2 run coop_eval evaluate --pipeline configs/pipelines/oracle.yaml \
    --split dev_val --conditions all --out results/<name>
```

| File | Content |
|------|---------|
| `dataset.py` | Layout, splits, reading a sequence under a condition |
| `record_gt.py` | Recorder. `--worker 0/2` and `1/2` in two terminals record side by side |
| `evaluate.py` | Metrics per condition and cue, area plot, worst frames |
| `preflight.py` | Checks to run before every long batch |
| `headroom.py` | Pipeline against oracle, every metric and condition (Stage 5) |
| `grasp_window.py` | Which stop distances allow a grasp (D42) |
| `run_parallel.py` | Trial batches in several simulations side by side, merged afterwards |
| `test/` | The plan's four sanity tests and two more |

`metrics.csv` has one row per condition and cue (`both`, `blue`, `red`). `ms_*` is measured afterwards, one frame at a time with nothing else running in the evaluation, so run it on an idle computer. The test split is refused without `--final` (rule R2).
