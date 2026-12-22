"""Exception hierarchy for Stage 6.

All errors raised deliberately by this package derive from ``VisionError`` so a
caller (for example a future ROS node) can catch one base class.
"""


class VisionError(Exception):
    """Base class for all Stage 6 errors."""


class InvalidImageError(VisionError):
    """The input image or mask has an unsupported type, shape, or dtype."""


class ConfigError(VisionError):
    """The configuration is missing fields or contains invalid values."""


class ProcessingError(VisionError):
    """A preprocessing or segmentation step failed unexpectedly."""
