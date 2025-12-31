#include <Arduino.h>

// Define pin numbers if using sensors (example)
const int tempPin = A0;    // example analog pin for temperature
const int emgPin = A1;     // analog EMG input
const int accelX = A2;     // example pins for accelerometer
const int accelY = A3;
const int accelZ = A4;
const int gyroX = A5;
const int gyroY = A6;
const int gyroZ = A7;

void setup() {
  Serial.begin(115200); // fast serial for USB
}

void loop() {
  // Read sensors
  float temp_c = analogRead(tempPin) * (50.0 / 1023.0);   // example scaling
  float emg = analogRead(emgPin) * (1000.0 / 1023.0);      // scale to EMG units
  float ax = analogRead(accelX) * 8.0 / 1023.0;
  float ay = analogRead(accelY) * 8.0 / 1023.0;
  float az = analogRead(accelZ) * 8.0 / 1023.0;
  float gx = analogRead(gyroX) * 500.0 / 1023.0;
  float gy = analogRead(gyroY) * 500.0 / 1023.0;
  float gz = analogRead(gyroZ) * 500.0 / 1023.0;

  // Print CSV line
  Serial.print(temp_c, 2); Serial.print(",");
  Serial.print(emg, 2); Serial.print(",");
  Serial.print(ax, 2); Serial.print(",");
  Serial.print(ay, 2); Serial.print(",");
  Serial.print(az, 2); Serial.print(",");
  Serial.print(gx, 2); Serial.print(",");
  Serial.print(gy, 2); Serial.print(",");
  Serial.println(gz, 2);

  delayMicroseconds(833); // ~1200 Hz
}
