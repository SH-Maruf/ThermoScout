from ai.anomaly_detection import detect_anomaly
import time


class Core:

    def __init__(self):
        self.frame_id = 0

    def process_frame(self, thermal_matrix):

        self.frame_id += 1

        # Send raw data to AI module
        start = time.perf_counter()

        result = detect_anomaly(thermal_matrix)

        elapsed = (time.perf_counter() - start) * 1000

        # Collect results from AI module
        output = {
            "frame_id": self.frame_id,
            "timestamp": time.time(),
            "processing_time_ms": round(elapsed, 3),
            "thermal_data": thermal_matrix.tolist(),
            "detection": result
        }

        return output