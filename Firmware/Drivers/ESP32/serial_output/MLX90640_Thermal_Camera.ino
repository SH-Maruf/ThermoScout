#include "Arduino.h"
#include <Wire.h>
#include "MLX90640_API.h"
#include "MLX90640_I2C_Driver.h"
#include <WiFi.h>
#include <WebServer.h>
#include "c_library_v2-master/common/mavlink.h"

#define EMMISIVITY 0.95
#define TA_SHIFT 8 

HardwareSerial Pixhawk(2);

double latitude = 0.0;
double longitude = 0.0;
int battery = -1;

bool gpsReceived = false;
unsigned long lastGPS = 0;

mavlink_message_t msg;
mavlink_status_t status;

unsigned long lastPrint = 0;

// Wi-Fi Access Point Credentials
const char* ssid = "ThermoScout";
const char* password = "thermal123";

// Create a web server object on port 80
WebServer server(80);

paramsMLX90640 mlx90640;
const byte MLX90640_address = 0x33; // Default address of the MLX90640
static float tempValues[768];

// Function declarations
void readTempValues();
void handleMatrix();
void readGPS();
void handleGPS();

void setup() {
  Serial.begin(115200);
  Pixhawk.setRxBufferSize(8192);
  Pixhawk.begin(115200, SERIAL_8N1, 16, 17);
  delay(1000);

  // 1. Start Wi-Fi Access Point and Web Server
  Serial.println();
  Serial.print("Configuring access point...");
  WiFi.softAP(ssid, password);

  IPAddress myIP = WiFi.softAPIP();
  Serial.print("AP IP address: ");
  Serial.println(myIP);

  // Define HTTP route for the Python receiver
  server.on("/matrix", handleMatrix);
  server.on("/gps", handleGPS);

  server.begin();
  Serial.println("HTTP server started");

  // 2. Initialize I2C and MLX90640 Sensor
  Wire.begin();
  Wire.setClock(400000); 
  Wire.beginTransmission((uint8_t)MLX90640_address);
  if (Wire.endTransmission() != 0) {
    Serial.println("MLX90640 not detected at default I2C address.");
  }
  else {
    Serial.println("MLX90640 online!");
  }
  
  int status;
  uint16_t eeMLX90640[832];
  status = MLX90640_DumpEE(MLX90640_address, eeMLX90640);
  if (status != 0) Serial.println("Failed to load system parameters");
  
  status = MLX90640_ExtractParameters(eeMLX90640, &mlx90640);
  if (status != 0) Serial.println("Parameter extraction failed");
  
  MLX90640_SetRefreshRate(MLX90640_address, 0x06); 
  Wire.setClock(1000000);
}

void loop(void) {
  // Handle incoming HTTP requests from the Python script continuously
  readGPS();
  server.handleClient();
  readTempValues();
  readGPS();

  if (millis() - lastPrint >= 5000) {
    lastPrint = millis();
    printDemoData();
  }
}

void handleMatrix() {
  // Build a comma-separated string of the 768 temperature values for Python
  String payload = "";
  payload.reserve(7000);
  for (int i = 0; i < 768; i++) {
    payload += String(tempValues[i], 2);
    if (i < 767) {
      payload += ",";
    }
  }
  // Send HTTP 200 OK response with the raw CSV string
  server.send(200, "text/plain", payload);
}

void readTempValues() {
  for (byte x = 0 ; x < 2 ; x++) 
  {
    uint16_t mlx90640Frame[834];
    int status = MLX90640_GetFrameData(MLX90640_address, mlx90640Frame);
    if (status < 0)
    {
      Serial.print("GetFrame Error: ");
      Serial.println(status);
      continue;
    }

    float vdd = MLX90640_GetVdd(mlx90640Frame, &mlx90640);
    float Ta = MLX90640_GetTa(mlx90640Frame, &mlx90640);
    float tr = Ta - TA_SHIFT; 

    MLX90640_CalculateTo(mlx90640Frame, &mlx90640, EMMISIVITY, tr, tempValues);
  }
}


void readGPS() {
  while (Pixhawk.available()) {
    uint8_t c = Pixhawk.read();

    if (mavlink_parse_char(MAVLINK_COMM_0, c, &msg, &status)) {
    

      if (msg.msgid == MAVLINK_MSG_ID_SYS_STATUS) {
        mavlink_sys_status_t status;
        mavlink_msg_sys_status_decode(&msg, &status);

        battery = status.battery_remaining;
      }

      if (msg.msgid == MAVLINK_MSG_ID_GPS_RAW_INT) {

        mavlink_gps_raw_int_t gps;
        mavlink_msg_gps_raw_int_decode(&msg, &gps);
        

        if (gps.fix_type >= 3) {
          latitude = gps.lat / 10000000.0;
          longitude = gps.lon / 10000000.0;

          gpsReceived = true;
          lastGPS = millis();

        
        } else {
          gpsReceived = false;
        }
      }
    }
  }
}

void handleGPS() {
  if (!gpsReceived || millis() - lastGPS > 3000) {
    server.send(503, "text/plain", "No valid GPS fix");
    return;
  }

  String payload = String(latitude, 7);
  payload += ",";
  payload += String(longitude, 7);
  payload += ",";
  payload += String(battery);

  server.send(200, "text/plain", payload);
}

void printDemoData() {
  Serial.println("\n========== ThermoScout ==========");

  Serial.println("Thermal Array (C):");

  for (int row = 0; row < 24; row++) {
    for (int col = 0; col < 32; col++) {
      Serial.print(tempValues[row * 32 + col], 1);
      Serial.print("\t");
    }
    Serial.println();
  }

  Serial.println("\nGPS Telemetry:");

  if (gpsReceived && millis() - lastGPS <= 3000) {
    Serial.print("Latitude:  ");
    Serial.println(latitude, 7);

    Serial.print("Longitude: ");
    Serial.println(longitude, 7);
  } else {
    Serial.println("No valid GPS fix");
  }

  Serial.print("Battery: ");
  if (battery >= 0) {
    Serial.print(battery);
    Serial.println("%");
  } else {
    Serial.println("N/A");
  }

  Serial.println("=================================");
}
