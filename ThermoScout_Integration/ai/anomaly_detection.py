
import numpy as np
import cv2
from numpy.lib.stride_tricks import sliding_window_view


# Detection parameters
LOCAL_TEMP_DIFFERENCE = 8.0
MIN_AREA = 3

# Local window settings
WINDOW_SIZE = 13
INNER_SIZE = 7


def calculate_local_background(frame):

    padding = WINDOW_SIZE // 2

    # Pad the matrix without adding fake temperatures
    padded = np.pad(
        frame,
        padding,
        mode="constant",
        constant_values=np.nan
    )

    # Create local windows for all temperature points
    windows = sliding_window_view(
        padded,
        (WINDOW_SIZE, WINDOW_SIZE)
    )

    # Create a surrounding reference region
    ring = np.ones(
        (WINDOW_SIZE, WINDOW_SIZE),
        dtype=bool
    )

    start = (WINDOW_SIZE - INNER_SIZE) // 2
    end = start + INNER_SIZE

    # Exclude the central region
    ring[start:end, start:end] = False

    # Calculate the local median temperature
    local_background = np.nanmedian(
        windows[..., ring],
        axis=-1
    )

    return local_background


def detect_anomaly(thermal_matrix):

    frame = np.asarray(
        thermal_matrix,
        dtype=np.float32
    )

    # Validate input data
    if frame.shape != (24, 32):
        raise ValueError("Invalid thermal matrix shape")

    if not np.isfinite(frame).all():
        raise ValueError("Invalid temperature values")

    # Global background for UI information
    background = float(np.median(frame))

    # Calculate local background temperature
    local_background = calculate_local_background(frame)

    # Calculate local temperature difference
    temperature_difference = frame - local_background

    # Detect local hot regions
    mask = (
        temperature_difference >= LOCAL_TEMP_DIFFERENCE
    ).astype(np.uint8)

    # Find connected abnormal regions
    num_labels, labels, stats, _ = (
        cv2.connectedComponentsWithStats(
            mask,
            connectivity=8
        )
    )

    anomalies = []

    for i in range(1, num_labels):

        x, y, w, h, area = map(int, stats[i])

        # Remove small noisy regions
        if area < MIN_AREA:
            continue

        region_mask = labels == i

        region = frame[region_mask]

        local_region = local_background[region_mask]

        difference_region = temperature_difference[region_mask]

        anomalies.append({

            "bbox": [x, y, x + w, y + h],

            "max_temp": float(np.max(region)),

            "avg_temp": float(np.mean(region)),

            "local_background_temp": float(
                np.mean(local_region)
            ),

            "max_local_difference": float(
                np.max(difference_region)
            ),

            "avg_local_difference": float(
                np.mean(difference_region)
            ),

            "area": area
        })

    # Return detection results to Core
    return {

        "anomaly": len(anomalies) > 0,

        "background_temp": background,

        "anomalies": anomalies
    }
