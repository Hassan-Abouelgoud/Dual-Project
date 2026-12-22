import cv2

from stage6_vision import (
    PipelineConfig,
    CueColor,
    build_pipeline,
)

config = PipelineConfig.from_yaml(
    "configs/clahe_hsv_v.yaml"
)

pipeline = build_pipeline(config)

image = cv2.imread("sample_image.png")

result = pipeline.process(image)

print(
    "Preprocessing time (ms):",
    result.preprocessing_time_s * 1000,
)

print(
    "Total processing time (ms):",
    result.total_time_s * 1000,
)

for color in CueColor:

    detection = result.get(color)

    print("Color:", color.value)
    print("Detected:", detection.detected)
    print("Centroid:", detection.centroid_px)
    print("Area:", detection.area_px)