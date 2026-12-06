import numpy as np
from core.core import Core


core = Core()

# Generate simulated thermal data
frame = np.full((24, 32), 25.0, dtype=np.float32)
frame[8:15, 12:20] = 55.0

# Send data to Core
result = core.process_frame(frame)

print("Frame ID:", result["frame_id"])
print("Timestamp:", result["timestamp"])
print("Processing time:", result["processing_time_ms"], "ms")
print("Detection result:", result["detection"])