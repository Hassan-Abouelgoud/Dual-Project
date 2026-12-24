"""CSV logs of an experiment: trials.csv (one row per trial) and frames.csv (one row per processed frame)."""
import csv
import subprocess
from pathlib import Path

from coop_task.sim_control import ROBOTS
from coop_task.trial import PHASES

TRIAL_COLUMNS = [
    "trial_id", "pipeline", "condition", "pose_set", "pose_id", "seed", "success", "failure_reason",
    *(f"t_phase{p}_{r}" for p in PHASES for r in ROBOTS),
    "grip_latency", "t_both_gripped", "total_time", "stop_distance_r1", "stop_distance_r2",
    "approach_r1", "approach_r2", "grip_overlap_r1", "grip_overlap_r2", "carried", "safety_ok", "frames_lost",
    "env_version", "vision_version"]
FRAME_COLUMNS = ["trial_id", "robot", "phase", "stamp", "detected", "cx", "cy", "area", "distance",
                 "error_px", "cmd_vx", "cmd_vy", "cmd_wz", "proc_ms"]
# Frozen at env-v1.0 (rule R8)
ENV_PATHS = ["cv_ws/src/coop_sim", "cv_ws/src/coop_task/coop_task", "configs/limits.yaml",
             "configs/start_poses.yaml", "configs/conditions.yaml", ":(exclude)*.md",
             ":(exclude)cv_ws/src/coop_sim/probe"]


def git(*args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def versions(repo):
    """(env_version, vision_version). '+modified' = the frozen files differ from the tag."""
    tag = git("describe", "--tags", "--match", "env-v*", "--abbrev=0", cwd=repo)
    env = tag or "untagged-" + (git("rev-parse", "--short", "HEAD", cwd=repo) or "unknown")
    ref = tag or "HEAD"
    if git("diff", "--name-only", ref, "--", *ENV_PATHS, cwd=repo) or \
            git("ls-files", "--others", "--exclude-standard", "--", *ENV_PATHS, cwd=repo):
        env += "+modified"
    vision = git("rev-parse", "--short", "HEAD", cwd=repo) or "unknown"
    if git("status", "--porcelain", "--", "cv_ws/src/coop_vision", "configs/pipelines", cwd=repo):
        vision += "+modified"
    return env, vision


class ExperimentLog:
    def __init__(self, out):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)

    def done(self):
        path = self.out / "trials.csv"
        return {row["trial_id"] for row in csv.DictReader(path.open())} if path.exists() else set()

    def _append(self, name, columns, rows):
        path = self.out / name
        new = not path.exists()
        with path.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(columns)
            w.writerows(rows)

    def add(self, row, frames):
        if extra := set(row) - set(TRIAL_COLUMNS):
            raise KeyError(f"columns missing in TRIAL_COLUMNS: {extra}")

        def short(v):
            return round(v, 4) if isinstance(v, float) else v
        # frames first: a trial counts as done only once its row in trials.csv exists
        self._append("frames.csv", FRAME_COLUMNS, [[short(v) for v in f] for f in frames])
        self._append("trials.csv", TRIAL_COLUMNS, [[row.get(c, "") for c in TRIAL_COLUMNS]])
