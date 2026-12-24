"""Perfect vision: true mask from the segmentation camera, true distance from the poses."""
import numpy as np

from coop_vision.interfaces import Measurement, VisionPipeline


class OraclePipeline(VisionPipeline):
    needs_truth = True

    def process(self, bgr, cue, stamp):
        mask, distance = self.truth(cue, stamp)
        ys, xs = np.nonzero(mask)
        if len(xs) < self.config.get("min_pixels", 1):
            return Measurement(False)
        return Measurement(True, float(xs.mean()), float(ys.mean()), float(len(xs)), float(distance),
                           mask.astype(np.uint8) * 255)
