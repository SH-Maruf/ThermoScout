import urllib.request
import cv2
import numpy as np

# Replace with your ESP32's IP address
ESP32_URL = "http://192.168.4.1/matrix"

# Display window settings
WINDOW_TITLE = "Data Center Thermal Monitor (UI)"
DISPLAY_WIDTH = 640  # Scaled up display size width
DISPLAY_HEIGHT = 480  # Scaled up display size height


def fetch_thermal_frame():
  """Fetches the 768-point float array from the ESP32 and reshapes to 24x32."""
  try:
    req = urllib.request.urlopen(ESP32_URL, timeout=1.5)
    data = req.read().decode("utf-8")
    # Convert comma-separated string to a numpy array of floats and shape to 24x32
    frame = np.array([float(x) for x in data.split(",")], dtype=np.float32)
    return frame.reshape(24, 32)
  except Exception as e:
    print(f"Connection error: {e}")
    return None

def main():
  print(f"Connecting to ESP32 at {ESP32_URL}...")
  cv2.namedWindow(WINDOW_TITLE, cv2.WINDOW_NORMAL)
  cv2.resizeWindow(WINDOW_TITLE, DISPLAY_WIDTH, DISPLAY_HEIGHT)

  while True:
    raw_frame = fetch_thermal_frame()

    if raw_frame is not None:
      # 1. Print min/max temps
      min_t, max_t = np.min(raw_frame), np.max(raw_frame)

      # 2. Upscale the 32x24 grid to a smooth display resolution
      # cv2.INTER_CUBIC provides smooth bicubic interpolation
      interpolated = cv2.resize(
          raw_frame,
          (DISPLAY_WIDTH, DISPLAY_HEIGHT),
          interpolation=cv2.INTER_CUBIC,
      )

      # 3. Normalize the temperature values to an 8-bit range (0 to 255)
      # Replace alpha with coldest temp and beta with warmest
      norm_frame = cv2.normalize(
          interpolated, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX
      )
      norm_uint8 = np.uint8(norm_frame)

      # 4. Apply a thermal color map
      # Options include: cv2.COLORMAP_INFERNO, cv2.COLORMAP_JET, cv2.COLORMAP_TURBO, cv2.COLORMAP_PLASMA
      color_map = cv2.applyColorMap(norm_uint8, cv2.COLORMAP_INFERNO)

      # 5. Overlay temperature stats on the video frame for visual feedback
      text = f"Min: {min_t:.1f}C | Max: {max_t:.1f}C"
      cv2.putText(
          color_map,
          text,
          (20, 35),
          cv2.FONT_HERSHEY_SIMPLEX,
          0.7,
          (255, 255, 255),
          2,
          cv2.LINE_AA,
      )

      # 6. Show the live window
      cv2.imshow(WINDOW_TITLE, color_map)

    # Press 'q' to exit the application
    if cv2.waitKey(1) & 0xFF == ord("q"):
      break

  cv2.destroyAllWindows()


if __name__ == "__main__":
  main()