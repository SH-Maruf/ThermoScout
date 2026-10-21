#include <WiFi.h>

const char* ssid = "ThermoScout";
const char* password = "thermal123";

void setup() {
  Serial.begin(115200);

  WiFi.softAP(ssid, password);

  Serial.print("ESP32 IP: ");
  Serial.println(WiFi.softAPIP());
}

void loop() {
}