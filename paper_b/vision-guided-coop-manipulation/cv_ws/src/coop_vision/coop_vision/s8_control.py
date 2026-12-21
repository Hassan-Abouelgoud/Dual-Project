import math

from geometry_msgs.msg import Twist

from coop_vision.baseline_controller import BaselineController


def interpolate(x, x_low, y_low, x_high, y_high):
    if x <= x_low:
        return y_low
    if x >= x_high:
        return y_high
    return y_low + (y_high - y_low) * (x - x_low) / (x_high - x_low)


class Stage8Controller(BaselineController):
    def reset(self):
        super().reset()
        self.last_speed = 0.0

    def stop_reached(self, m):
        stop = self.config["stop"]
        return ("distance" in stop and m.distance <= stop["distance"]) or ("area" in stop and m.area >= stop["area"])

    def kp(self, m):
        return self.config["kp"]

    def forward_speed(self, m, error):
        return self.config["forward_speed"]

    def phase2(self, m, stamp):
        cmd, c = Twist(), self.config
        if not m.detected:
            cmd.angular.z = -self.side * c["search_yaw_rate"]
            return cmd, False
        if self.stop_reached(m):
            return cmd, True
        error = self._error(m)
        self.side = math.copysign(1.0, error)
        cmd.linear.x = self.forward_speed(m, error)
        cmd.angular.z = -self.kp(m) * error
        return cmd, False


class PLateralController(Stage8Controller):
    def lateral_speed(self, m):
        edge = self.config["image_width"] if self.slide > 0 else 0.0
        remaining = abs(edge - m.cx)
        return min(self.config["lateral_speed"], max(self.config["min_speed"], self.config["kp_lateral"] * remaining))

    def phase1(self, m, stamp):
        cmd, finished = super().phase1(m, stamp)
        if finished or not self.slide:
            return cmd, finished
        if m.detected:
            self.last_speed = self.lateral_speed(m)
        cmd.linear.y = self.slide * self.last_speed
        return cmd, False


class GainScheduledController(Stage8Controller):
    def kp(self, m):
        c = self.config
        if not math.isfinite(m.distance):
            return c["kp"]
        return interpolate(m.distance, c["d_near"], c["kp_near"], c["d_far"], c["kp_far"])


class SpeedScheduledController(Stage8Controller):
    def forward_speed(self, m, error):
        c = self.config
        if not math.isfinite(m.distance):
            return c["forward_speed"]
        speed = interpolate(m.distance, c["d_near"], c["speed_near"], c["d_far"], c["speed_far"])
        return min(speed, c["forward_speed"])


class HysteresisStopController(Stage8Controller):
    def reset(self):
        super().reset()
        self.below = 0

    def stop_reached(self, m):
        c = self.config
        d = m.distance
        if math.isfinite(d):
            if d <= c["stop"]["distance"]:
                self.below += 1
            elif d > c["stop"]["distance"] + c["band"]:
                self.below = 0
        return self.below >= c["confirm_frames"]


class CombinedController(Stage8Controller):
    def forward_speed(self, m, error):
        c = self.config
        scale = max(c["min_scale"], 1.0 - abs(error) / c["error_full"])
        return c["forward_speed"] * scale
