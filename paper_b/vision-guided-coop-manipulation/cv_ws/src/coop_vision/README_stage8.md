# Stage 8: control variants

`s8_control.py`. Every `s8_*.yaml` is `s8_ref.yaml` with one controller change (R1). The estimator is a placeholder (D57) and the numbers are untuned (D58).

| YAML | Change |
|------|--------|
| `s8_ref` | reference: baseline controller rules, same estimator |
| `s8_p_lateral` | Phase 1 lateral speed proportional to the stripe's distance to its exit edge |
| `s8_gain_sched` | Kp from the distance estimate |
| `s8_speed_sched` | forward speed from the distance estimate |
| `s8_hyst_stop` | distance stop with hysteresis |
| `s8_combined` | forward speed scaled down by the centering error |

```bash
python3 -m coop_vision.s8_tools caps --runs results/8_ref results/8_speed_sched
python3 -m coop_vision.s8_tools report --runs results/8_ref results/8_speed_sched --out results/8_report.csv
python3 -m coop_vision.s8_tools plot --runs results/8_ref results/8_speed_sched --pose D7 --seed 0 --out results/8_fig2_D7.png
```

`caps` exits with an error if a logged command exceeds `configs/limits.yaml`. `report` prints success rate, grip latency, stop error, Phase 1/2 times and the error metrics, split into symmetric and asymmetric poses; it refuses non-dev trials.

`report` defaults: asymmetric from |Δd| >= 1.0 m, settling band 30 px, stop target 0.14 m (D70). Settling, overshoot, steady-state error and jitter use the formulas of `coop_eval/headroom.py` (Stage 5), so results are comparable with `results/5_headroom.csv`.
