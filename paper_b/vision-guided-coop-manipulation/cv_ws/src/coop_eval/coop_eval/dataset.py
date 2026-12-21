"""Layout of the ground-truth dataset in data/gt/ (plan: Stage 3). See docs/dataset.md.

A recording is one drive: (split, start pose, seed, light). Each robot's part of it is a sequence,
<split>/<pose>_s<seed>_<light>_<robot>/ with rgb/, seg/ and frames.csv.

Only the light is different in Gazebo. Images are stored before the degrader, without noise. The image
conditions (noise, blur, hue, jpeg, gain) and the camera's own noise are applied when a frame is read,
by the degrader's own code, so the result is the image the vision would have got in the simulation.
"""
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import yaml

from coop_task.conditions import SCENE, image_effects, load_conditions
from coop_task.image_degrader import Degrader, noise_seed
from coop_task.sim_control import load_params

SEEDS = (0, 1)
DETOUR_SEED = 10          # sequences off the normal path, nominal light only
VISIBLE = 50              # mask pixels from which a cue counts as visible
SIDE = {"r1": "left", "r2": "right"}


def light_of(name, conds):
    """Name of the recorded light that a condition needs."""
    return name if set(conds[name]) & SCENE else "nominal"


def dev_split(pose_id, seed, pose_ids):
    """dev_tune or dev_val. One drive in all its lights stays together: the images are near-copies.

    Seed 0 gives 2 of 8 poses to dev_val, seed 1 gives 3 others, the detours 2: 7 of 24 drives.
    """
    order = list(np.random.default_rng(429).permutation(sorted(pose_ids)))
    val = {0: order[:2], 1: order[2:5], DETOUR_SEED: order[5:7]}
    return "dev_val" if pose_id in val[seed] else "dev_tune"


def jobs(which, repo):
    """[(split, pose id, start pose, seed, light)] of everything to record."""
    conds = load_conditions(repo / "configs/conditions.yaml")
    poses = yaml.safe_load((repo / "configs/start_poses.yaml").read_text())[which]
    lights = sorted({light_of(c, conds) for c in conds}, key=list(conds).index)
    out = []
    for light in lights:
        for seed in (*SEEDS, DETOUR_SEED) if light == "nominal" else SEEDS:
            for pid, pose in poses.items():
                split = "test" if which == "test" else dev_split(pid, seed, list(poses))
                out.append((split, pid, pose, seed, light))
    return out


def sequence_id(pose_id, seed, light, robot):
    return f"{pose_id}_s{seed}_{light}_{robot}"


class Sequence:
    """One stored sequence, read back under one condition."""

    def __init__(self, folder, condition, conds, params=None):
        self.dir = Path(folder)
        self.meta = json.loads((self.dir / "meta.json").read_text())
        if light_of(condition, conds) != self.meta["light"]:
            raise ValueError(f"{self.dir.name} was not recorded for {condition}")
        self.frames = pd.read_csv(self.dir / "frames.csv")
        self.robot, self.side = self.meta["robot"], SIDE[self.meta["robot"]]
        params = params or load_params()
        self.labels = params["labels"]
        self.degrader = Degrader(params["camera"], image_effects(conds[condition]),
                                 noise_seed(self.meta["pose"], self.meta["seed"]), f"/{self.robot}")

    def __len__(self):
        return len(self.frames)

    def read(self, i):
        """-> (row, image as the vision gets it, true mask of the cue of this phase)"""
        f = self.frames.iloc[i]
        name = f"{int(f.frame):06d}.png"
        img = cv2.imread(str(self.dir / "rgb" / name), cv2.IMREAD_COLOR)
        seg = cv2.imread(str(self.dir / "seg" / name), cv2.IMREAD_GRAYSCALE)
        if img is None or seg is None:
            raise FileNotFoundError(self.dir / name)
        return f, self.degrader.apply(img, int(f.frame)), seg == self.labels[f"{f.cue}_{self.side}"]


def build_manifest(root, conds):
    """manifest.csv, rebuilt from the sequences' meta files."""
    rows = []
    for m in sorted(Path(root).glob("*/*/meta.json")):
        meta = json.loads(m.read_text())
        usable = [c for c in conds if light_of(c, conds) == meta["light"]] if meta["seed"] != DETOUR_SEED else ["nominal"]
        rows.append({"sequence_id": m.parent.name, "split": m.parent.parent.name, **meta,
                     "conditions": " ".join(usable)})
    df = pd.DataFrame(rows)
    df.to_csv(Path(root) / "manifest.csv", index=False)
    return df

