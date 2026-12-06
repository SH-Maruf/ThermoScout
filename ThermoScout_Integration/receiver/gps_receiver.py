
import urllib.request
import urllib.error
import math
import time


GPS_URL = "http://192.168.4.1/gps"


def fetch_gps_data():

    result = {
        "latitude": None,
        "longitude": None,
        "battery": None,
        "gps_valid": False,
        "timestamp": None
    }

    try:

        with urllib.request.urlopen(
            GPS_URL, timeout=1.0
        ) as response:

            data = response.read().decode(
                "utf-8"
            ).strip()

        parts = data.split(",")

        if len(parts) != 3:
            return result

        latitude = float(parts[0])
        longitude = float(parts[1])
        battery = int(parts[2])

        # Validate GPS coordinates
        if not math.isfinite(latitude):
            return result

        if not math.isfinite(longitude):
            return result

        if not -90 <= latitude <= 90:
            return result

        if not -180 <= longitude <= 180:
            return result

        result["latitude"] = latitude
        result["longitude"] = longitude

        if 0 <= battery <= 100:
            result["battery"] = battery

        result["gps_valid"] = True
        result["timestamp"] = time.time()

    except urllib.error.HTTPError as e:

        if e.code != 503:
            print("GPS HTTP error:", e)

    except Exception as e:

        print("GPS connection error:", e)

    return result


# Independent GPS test
if __name__ == "__main__":

    while True:

        print(fetch_gps_data())

        time.sleep(1)
