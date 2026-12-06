import numpy as np
from ai.anomaly_detection import detect_anomaly


def run_test(name, frame, expected_count):

    print("\n" + "=" * 50)
    print(name)

    result = detect_anomaly(frame)
    count = len(result["anomalies"])

    print("Anomaly detected:", result["anomaly"])
    print("Background temperature:", result["background_temp"])
    print("Number of anomalies:", count)

    for i, region in enumerate(result["anomalies"]):
        print(f"Region {i + 1}: {region}")

    if count == expected_count:
        print("Test: PASS")
    else:
        print("Test: FAIL")


# Test 1: Single hot region
frame = np.full((24, 32), 25.0, dtype=np.float32)
frame[8:15, 12:20] = 55.0
run_test("Test 1: Single hot region", frame, 1)


# Test 2: Normal temperature
frame = np.full((24, 32), 25.0, dtype=np.float32)
run_test("Test 2: Normal temperature", frame, 0)


# Test 3: Multiple hot regions
frame = np.full((24, 32), 25.0, dtype=np.float32)
frame[3:7, 4:9] = 50.0
frame[12:18, 20:27] = 65.0
run_test("Test 3: Multiple hot regions", frame, 2)


# Test 4: Single noisy pixel
frame = np.full((24, 32), 25.0, dtype=np.float32)
frame[10, 15] = 80.0
run_test("Test 4: Single noisy pixel", frame, 0)


# Test 5: Relative temperature difference
frame = np.full((24, 32), 25.0, dtype=np.float32)
frame[8:13, 10:16] = 36.0
run_test("Test 5: Relative temperature difference", frame, 1)


# Test 6: Invalid input shape
print("\n" + "=" * 50)
print("Test 6: Invalid input shape")

try:
    frame = np.full((32, 32), 25.0, dtype=np.float32)
    detect_anomaly(frame)
    print("Test: FAIL")

except ValueError as e:
    print("Error:", e)
    print("Test: PASS")

# Test 7: Uniform high temperature
frame = np.full((24, 32), 50.0, dtype=np.float32)
run_test("Test 7: Uniform high temperature", frame, 0)


# Test 8: Local anomaly on a hot roof
frame = np.full((24, 32), 50.0, dtype=np.float32)
frame[8:15, 12:20] = 65.0
run_test("Test 8: Local anomaly on hot roof", frame, 1)


# Test 9: Local anomaly in cold environment
frame = np.full((24, 32), 15.0, dtype=np.float32)
frame[8:15, 12:20] = 30.0
run_test("Test 9: Local anomaly in cold environment", frame, 1)