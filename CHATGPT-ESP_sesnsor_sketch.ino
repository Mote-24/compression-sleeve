#include <Arduino.h>
#include <Wire.h>
#include <ArduinoJson.h> // Install via Library Manager if not installed

// Simulated data or replace with actual sensor reading
float readTemp() { return 34.0 + random(-400, 400) / 100.0; }
float readEMG()  { return random(-1000, 1000) / 1.0; }
float readAccel() { return random(0, 800) / 100.0; }
float readGyro()  { return random(0, 50000) / 100.0; }

const int SAMPLE_RATE = 1200; // Hz
const int DELAY_US = 1000000 / SAMPLE_RATE;

void setup() {
  Serial.begin(115200);
  while (!Serial); // Wait for Serial
  randomSeed(analogRead(0));
}

void loop() {
  unsigned long startMicros = micros();

  // Read simulated sensors (replace with actual sensor code)
  float temp_c = readTemp();
  float emg    = readEMG();
  float ax     = readAccel();
  float ay     = readAccel();
  float az     = readAccel();
  float gx     = readGyro();
  float gy     = readGyro();
  float gz     = readGyro();

  // Create JSON object
  StaticJsonDocument<256> doc;
  doc["temp_c"] = temp_c;
  doc["emg"]    = emg;
  doc["ax"]     = ax;
  doc["ay"]     = ay;
  doc["az"]     = az;
  doc["gx"]     = gx;
  doc["gy"]     = gy;
  doc["gz"]     = gz;

  // Serialize JSON to Serial
  serializeJson(doc, Serial);
  Serial.println();

  // Maintain 1200 Hz sample rate
  unsigned long elapsed = micros() - startMicros;
  if (elapsed < DELAY_US) {
    delayMicroseconds(DELAY_US - elapsed);
  }
}
