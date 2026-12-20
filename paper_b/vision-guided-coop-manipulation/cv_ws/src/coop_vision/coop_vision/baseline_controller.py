"""The paper's controller (sections 3.3.1 and 3.3.2).

Phase 1: slide sideways towards the blue stripe's side of the image until blue is absent for N frames.
Phase 2: drive forward, yaw rate proportional to the rim's offset, until the stop condition.

Two things the paper's main text leaves open (decision D21):
- The slide direction is chosen once, at the first detection. Choosing it in every frame would
  make the robot hover where the stripe is centred, and blue would never disappear.
- If the rim is not visible in Phase 2, the robot turns towards the side it was last seen on (at
  first: the side where blue left the image) without driving forward.
"""
import math

from geometry_msgs.msg import Twist

from coop_vision.interfaces import ApproachController


class BaselineController(ApproachController):
    def __init__(self, config):
        super().__init__(config)
        self.reset()

    def reset(self):
        self.side = 0.0     # image side of the cue: -1 left, +1 right
        self.slide = 0.0    # +1 = robot moves left
        self.absent = 0

    def _error(self, m):
        return m.cx - self.config["image_centre"]

    def phase1(self, m, stamp):
        cmd = Twist()
        if m.detected:
            self.absent = 0
            if not self.slide:
                self.slide = -math.copysign(1.0, self._error(m))
        elif self.slide:
            self.absent += 1
            if self.absent >= self.config["absent_frames"]:
                self.side = self.slide   # moving left makes the cue leave on the right
                return cmd, True
        cmd.linear.y = self.slide * self.config["lateral_speed"]
        return cmd, False

    def phase2(self, m, stamp):
        cmd, c = Twist(), self.config
        if not m.detected:
            cmd.angular.z = -self.side * c["search_yaw_rate"]
            return cmd, False
        stop = c["stop"]
        if ("distance" in stop and m.distance <= stop["distance"]) or ("area" in stop and m.area >= stop["area"]):
            return cmd, True
        error = self._error(m)
        self.side = math.copysign(1.0, error)
        cmd.linear.x = c["forward_speed"]
        cmd.angular.z = -c["kp"] * error     # cue on the right -> turn right (negative yaw)
        return cmd, False
