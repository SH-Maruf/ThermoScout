import numpy as np
import cv2
import time
from core.core import Core

core = Core()


WIDTH = 640
HEIGHT = 480

frame_id = 0

while True:

    # Generate simulated thermal data
    frame = np.random.normal(
        25, 0.3, (24, 32)
    ).astype(np.float32)

    # Create a moving hot region
    x = frame_id % 26
    y = 8

    frame[y:y+5, x:x+6] = 55.0

    
    # Send raw thermal data to Core
    output = core.process_frame(frame)

    # Receive data and detection results from Core
    result = output["detection"]
    elapsed = output["processing_time_ms"]

    frame = np.asarray(
    output["thermal_data"], dtype=np.float32
)

    # Convert temperature data for display only
    normalized = cv2.normalize(
        frame, None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)

    thermal_image = cv2.resize(
        normalized, (WIDTH, HEIGHT)
    )

    thermal_image = cv2.applyColorMap(
        thermal_image, cv2.COLORMAP_INFERNO
    )

    # Display detected anomalies
    for region in result["anomalies"]:

        x1, y1, x2, y2 = region["bbox"]

        x1 = int(x1 * WIDTH / 32)
        x2 = int(x2 * WIDTH / 32) - 1
        y1 = int(y1 * HEIGHT / 24)
        y2 = int(y2 * HEIGHT / 24) - 1

        cv2.rectangle(
            thermal_image,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )

        label = f'Anomaly: {region["max_temp"]:.1f} C'

        cv2.putText(
            thermal_image,
            label,
            (x1, max(y1 - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2
        )

    # Display processing time
    cv2.putText(
        thermal_image,
        f"Detection time: {elapsed:.2f} ms",
        (10, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        1
    )

    cv2.imshow(
        "ThermoScout AI - Simulation",
        thermal_image
    )

    frame_id += 1

    if cv2.waitKey(100) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()