/*
 * ESP32 Sensor Data Collection Sketch
 * 
 * Pin Configuration:
 * - EMG Sensor: A2 (GPIO35 - ADC1_CH7)
 * - IMU (I2C): SDA (GPIO21), SCL (GPIO22) - MPU6050
 * - Temperature Sensor (I2C): SDA (GPIO21), SCL (GPIO22) - TMP102 or LM75
 * 
 * This sketch reads from all three sensors and sends data as JSON via Serial
 */

#include <Wire.h>
#include <MPU6050.h>  // Download: https://github.com/jarzebski/Arduino-MPU6050
#include <ArduinoJson.h>  // Download: Sketch > Include Library > Manage Libraries > Search "ArduinoJson"

// ===============================
// PIN DEFINITIONS
// ===============================
#define EMG_PIN A2  // GPIO35 - Analog Input Pin 2
#define SDA_PIN 21  // I2C Data
#define SCL_PIN 22  // I2C Clock

// ===============================
// SENSOR OBJECTS
// ===============================
MPU6050 mpu;  // IMU sensor (I2C address: 0x68 by default)

// Temperature sensor I2C address (adjust based on your sensor)
#define TEMP_SENSOR_ADDRESS 0x48  // Common default for TMP102, LM75, etc.

// ===============================
// GLOBAL VARIABLES
// ===============================
int16_t ax, ay, az;  // Accelerometer values
int16_t gx, gy, gz;  // Gyroscope values
float temp_c = 0;    // Temperature in Celsius
int emg_raw = 0;     // Raw EMG reading from A2

// ===============================
// FUNCTION DECLARATIONS
// ===============================
void initializeSensors();
float readTemperature();
void readIMU();
void readEMG();
void sendSensorData();

// ===============================
// SETUP
// ===============================
void setup() {
  Serial.begin(115200);  // Match Python baud rate
  delay(2000);  // Wait for serial to initialize
  
  Serial.println("\n=== ESP32 Sensor Initialization ===");
  
  // Initialize I2C
  Wire.begin(SDA_PIN, SCL_PIN);
  delay(100);
  
  initializeSensors();
  
  Serial.println("=== Initialization Complete ===\n");
}

// ===============================
// MAIN LOOP
// ===============================
void loop() {
  // Read all sensors
  readEMG();
  readIMU();
  temp_c = readTemperature();
  
  // Send data as JSON
  sendSensorData();
  
  // Control data rate (adjust as needed)
  delay(1);  // ~120 Hz sampling rate (1000ms / 8ms = 125 Hz)
}

// ===============================
// FUNCTION IMPLEMENTATIONS
// ===============================

void initializeSensors() {
  // Initialize MPU6050 (IMU)
  Serial.println("Initializing MPU6050...");
  if (!mpu.begin(MPU6050_SCALE_2000DPS, MPU6050_RANGE_16G)) {
    Serial.println("ERROR: Could not find MPU6050!");
    while (1);
  }
  
  // Calibrate MPU6050
  mpu.calibrateGyro();
  mpu.setThreshold(3);
  
  Serial.println("MPU6050 initialized successfully!");
  
  // Initialize Temperature Sensor
  Serial.println("Initializing Temperature Sensor...");
  Wire.beginTransmission(TEMP_SENSOR_ADDRESS);
  int error = Wire.endTransmission();
  
  if (error == 0) {
    Serial.println("Temperature Sensor found!");
  } else {
    Serial.println("WARNING: Temperature Sensor not responding at address 0x48");
    Serial.println("Check I2C connections or verify sensor I2C address");
  }
  
  // Initialize EMG ADC
  Serial.println("EMG Sensor initialized on A2 (GPIO35)");
}

void readEMG() {
  // Read analog value from EMG sensor on A2 pin
  // ADC range: 0-4095 for 0-3.3V
  emg_raw = analogRead(EMG_PIN);
  
  // Optional: Convert to voltage
  // float emg_voltage = (emg_raw / 4095.0) * 3.3;
}

void readIMU() {
  // Read IMU data (I2C on SDA/SCL pins)
  Vector rawAccel = mpu.readRawAccel();
  Vector rawGyro = mpu.readRawGyro();
  
  ax = rawAccel.XAxis;
  ay = rawAccel.YAxis;
  az = rawAccel.ZAxis;
  
  gx = rawGyro.XAxis;
  gy = rawGyro.YAxis;
  gz = rawGyro.ZAxis;
  
  // Optional: Convert to m/s² and °/s
  // Vector accel = mpu.readNormalizeAccel();
  // Vector gyro = mpu.readNormalizeGyro();
}

float readTemperature() {
  // Read temperature from I2C temperature sensor
  // This is a generic implementation for common I2C temp sensors
  // Adjust based on your specific sensor's datasheet
  
  float temperature = 0.0;
  
  Wire.beginTransmission(TEMP_SENSOR_ADDRESS);
  Wire.write(0x00);  // Temperature register (common for many sensors)
  Wire.endTransmission();
  
  // Request 2 bytes (most I2C temp sensors return 16-bit value)
  int bytesReceived = Wire.requestFrom(TEMP_SENSOR_ADDRESS, 2);
  
  if (bytesReceived == 2) {
    int msb = Wire.read();   // Most significant byte
    int lsb = Wire.read();   // Least significant byte
    
    // Convert to temperature (varies by sensor)
    // For TMP102: 12-bit resolution, LSB = 0.0625°C
    // For LM75: 8-bit integer + 4-bit fractional part
    // Using simplified version that works for most sensors:
    temperature = msb + (lsb >> 4) * 0.0625;
  } else {
    temperature = 0.0;  // Return 0 if read fails
  }
  
  return temperature;
}

void sendSensorData() {
  // Create JSON document
  StaticJsonDocument<200> doc;
  
  // Add sensor data
  doc["emg"] = emg_raw;
  doc["ax"] = ax;
  doc["ay"] = ay;
  doc["az"] = az;
  doc["gx"] = gx;
  doc["gy"] = gy;
  doc["gz"] = gz;
  doc["temp_c"] = temp_c;
  
  // Serialize to JSON string and send
  serializeJson(doc, Serial);
  Serial.println();  // Newline for line-based reading
}

/*
 * LIBRARY INSTALLATION GUIDE:
 * 
 * 1. MPU6050 Library:
 *    - Sketch > Include Library > Manage Libraries
 *    - Search: "MPU6050" by Jarzebski
 *    - Click Install
 * 
 * 2. ArduinoJson Library:
 *    - Sketch > Include Library > Manage Libraries
 *    - Search: "ArduinoJson" by Benoit Blanchon
 *    - Install version 6.x or 7.x
 * 
 * 3. Wire Library: Built-in with ESP32
 * 
 * TEMPERATURE SENSOR NOTES:
 * - If using TMP102: I2C address 0x48 (with ADD0 pin floating)
 * - If using LM75: I2C address 0x48 (with A0-A2 pins floating)
 * - If using DHT22: Requires separate library (not I2C)
 * - Adjust readTemperature() function based on your specific sensor
 * 
 * TESTING:
 * - Open Serial Monitor (115200 baud)
 * - You should see JSON data like:
 *   {"emg":512,"ax":100,"ay"-50,"az":16384,"gx":2,"gy":1,"gz":0,"temp_c":34.5}
 */
