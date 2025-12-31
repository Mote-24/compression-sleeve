#include <Arduino.h>

// ===============================
// Pin assignments
// ===============================
const int EMG_PIN = 34;     // Analog pin for EMG
const int TEMP_PIN = 35;    // Analog pin for Temperature
const int ACCEL_X_PIN = 32; // Analog pins for accelerometer
const int ACCEL_Y_PIN = 33;
const int ACCEL_Z_PIN = 25;
const int GYRO_X_PIN = 26;  // Analog pins for gyroscope
const int GYRO_Y_PIN = 27;
const int GYRO_Z_PIN = 14;

// ===============================
// Constants
// ===============================
const int SAMPLING_RATE = 1200; // Hz
const unsigned long SAMPLING_INTERVAL = 1000000 / SAMPLING_RATE; // microseconds

void setup() {
  Serial.begin(115200); // USB serial
  // Wait for Serial connection
  while (!Serial) { delay(10); }
}

void loop() {
  static unsigned long last_sample_time = 0;
  unsigned long current_time = micros();
  if (current_time - last_sample_time >= SAMPLING_INTERVAL) {
    last_sample_time = current_time;

    // Read sensors
    float emg = analogRead(EMG_PIN) * (3.3 / 4095.0) * 1000; // scale to uV
    float temp = analogRead(TEMP_PIN) * (3.3 / 4095.0) * 100; // scale to Celsius approx
    float ax = analogRead(ACCEL_X_PIN) * (8.0 / 4095.0);      // scale to 0–8g
    float ay = analogRead(ACCEL_Y_PIN) * (8.0 / 4095.0);
    float az = analogRead(ACCEL_Z_PIN) * (8.0 / 4095.0);
    float gx = analogRead(GYRO_X_PIN) * (500.0 / 4095.0);     // deg/s
    float gy = analogRead(GYRO_Y_PIN) * (500.0 / 4095.0);
    float gz = analogRead(GYRO_Z_PIN) * (500.0 / 4095.0);

    // Print CSV line
    Serial.print(temp); Serial.print(",");
    Serial.print(emg); Serial.print(",");
    Serial.print(ax); Serial.print(",");
    Serial.print(ay); Serial.print(",");
    Serial.print(az); Serial.print(",");
    Serial.print(gx); Serial.print(",");
    Serial.print(gy); Serial.print(",");
    Serial.println(gz);
  }
}
