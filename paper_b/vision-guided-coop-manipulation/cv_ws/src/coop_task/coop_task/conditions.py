"""Degraded conditions: configs/conditions.yaml, and the light changes in Gazebo."""
import subprocess

import yaml

from coop_task.image_degrader import EFFECTS

SCENE = {"light", "tint", "sun_direction", "fill"}


def load_conditions(path):
    conds = yaml.safe_load(open(path))
    for name, c in conds.items():
        if unknown := set(c) - EFFECTS - SCENE:
            raise ValueError(f"condition {name}: unknown keys {sorted(unknown)}")
    return conds


def image_effects(cond):
    return {k: v for k, v in cond.items() if k in EFFECTS}


def light_settings(cond, world):
    """name -> (diffuse RGB, intensity, direction, shadows). Gazebo turns colours above 1 into 0, so
    the brightness goes into the intensity."""
    factor, tint = cond.get("light", 1.0), cond.get("tint", (1, 1, 1))
    lights = {"sun": (world["sun"]["diffuse"], cond.get("sun_direction", world["sun"]["direction"]), True)}
    for name, x in (("fill_left", 1), ("fill_right", -1)):
        lights[name] = (world["fill"]["diffuse"] * cond.get("fill", 1.0), (x, 0, -0.3), False)
    return {n: ([d * t for t in tint], factor, direction, shadows)
            for n, (d, direction, shadows) in lights.items()}


def set_lights(cond, params):
    """All three lights change together (D15). Sends full descriptions: missing fields would be reset."""
    for name, (rgb, intensity, direction, shadows) in light_settings(cond, params["world"]).items():
        d = dict(zip("rgb", rgb))
        req = (f'name: "{name}", type: DIRECTIONAL, pose: {{position: {{z: 5}}}}, '
               f'diffuse: {{r: {d["r"]}, g: {d["g"]}, b: {d["b"]}, a: 1}}, '
               f'specular: {{r: 0.1, g: 0.1, b: 0.1, a: 1}}, '
               f'direction: {{x: {direction[0]}, y: {direction[1]}, z: {direction[2]}}}, '
               f'intensity: {intensity}, cast_shadows: {str(shadows).lower()}')
        cmd = ["gz", "service", "-s", f"/world/{params['world']['name']}/light_config",
               "--reqtype", "gz.msgs.Light", "--reptype", "gz.msgs.Boolean", "--timeout", "5000", "--req", req]
        for _ in range(3):   # the call sometimes times out on a busy computer
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if "data: true" in out.stdout:
                break
        else:
            raise RuntimeError(f"light {name} not changed: {out.stdout} {out.stderr}")
