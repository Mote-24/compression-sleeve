#include <Wire.h>
#include <MPU6050.h>
#include <ArduinoJson.h>

#define EMG_PIN 35
#define SDA_PIN 21
#define SCL_PIN 22
#define TEMP_ADDR 0x48

MPU6050 mpu;

float readTemperature() {
  Wire.beginTransmission(TEMP_ADDR);
  Wire.write(0x00);
  Wire.endTransmission();
  Wire.requestFrom(TEMP_ADDR, 2);

  if (Wire.available() == 2) {
    int msb = Wire.read();
    int lsb = Wire.read();
    return msb + (lsb >> 4) * 0.0625;
  }
  return 0;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(SDA_PIN, SCL_PIN);
  delay(1000);

  mpu.begin(MPU6050_SCALE_2000DPS, MPU6050_RANGE_16G);
  mpu.calibrateGyro();
  mpu.setThreshold(3);
}

void loop() {
  StaticJsonDocument<256> doc;

  // EMG (centered)
  int emg = analogRead(EMG_PIN) - 2048;

  // IMU normalized units
  Vector accel = mpu.readNormalizeAccel(); // g
  Vector gyro  = mpu.readNormalizeGyro();  // deg/s

  doc["emg"] = emg;
  doc["ax"] = accel.XAxis;
  doc["ay"] = accel.YAxis;
  doc["az"] = accel.ZAxis;
  doc["gx"] = gyro.XAxis;
  doc["gy"] = gyro.YAxis;
  doc["gz"] = gyro.ZAxis;
  doc["temp_c"] = readTemperature();

  serializeJson(doc, Serial);
  Serial.println();

  delay(1); // ~1000 Hz
}
