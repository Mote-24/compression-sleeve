#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_TMP117.h>
#include <MPU6050.h>

// ===============================
// Pin Definitions
// ===============================
const int EMG_PIN = 34;   // Analog EMG input (ADC)

// ===============================
// Sensor Objects
// ===============================
Adafruit_TMP117 tmp117;
MPU6050 imu;

// ===============================
// Sampling Configuration
// ===============================
const int SAMPLING_RATE = 300;                     // Hz
const unsigned long SAMPLING_INTERVAL = 1000000UL / SAMPLING_RATE;

// ===============================
// EMG Smoothing Configuration
// ===============================
#define EMG_BUFFER_SIZE 64   // Larger buffer for better smoothing
float emg_buffer[EMG_BUFFER_SIZE];
int emg_index = 0;
float emg_baseline = 0;
bool baseline_ready = false;

// ===============================
// Function to read smoothed EMG
// ===============================
float read_emg() {
  int raw = analogRead(EMG_PIN);

  // Convert ADC to voltage
  float voltage = raw * (3.3f / 4095.0f);

  // Store in circular buffer
  emg_buffer[emg_index] = voltage;
  emg_index = (emg_index + 1) % EMG_BUFFER_SIZE;

  // Compute moving average
  float sum = 0;
  for (int i = 0; i < EMG_BUFFER_SIZE; i++) sum += emg_buffer[i];
  float mean = sum / EMG_BUFFER_SIZE;

  // Save baseline after buffer fills once
  if (!baseline_ready && emg_index == 0) {
    emg_baseline = mean;
    baseline_ready = true;
  }

  // Remove baseline (high-pass effect)
  float centered = voltage - emg_baseline;

  // Full-wave rectification
  if (centered < 0) centered = -centered;

  // Convert to microvolts for Python consistency
  return centered * 1000.0f;
}

// ===============================
// Setup
// ===============================
void setup() {
  Serial.begin(115200);
  Wire.begin();

  // Configure ADC for full 0–3.3V range
  analogSetWidth(12);         // 0–4095 ADC
  analogSetAttenuation(ADC_11db);

  // Initialize TMP117 temperature sensor
  if (!tmp117.begin()) {
    Serial.println("ERROR: TMP117 not detected");
    while (1);
  }

  // Initialize MPU6050 IMU
  imu.initialize();
  if (!imu.testConnection()) {
    Serial.println("ERROR: MPU6050 not detected");
    while (1);
  }

  // Initialize EMG buffer to zero
  for (int i = 0; i < EMG_BUFFER_SIZE; i++) emg_buffer[i] = 0;

  Serial.println("All sensors initialized successfully");
}

// ===============================
// Main Loop
// ===============================
void loop() {
  static unsigned long last_sample_time = 0;
  unsigned long now = micros();

  // Enforce precise sampling rate
  if (now - last_sample_time >= SAMPLING_INTERVAL) {
    last_sample_time = now;

    // ===============================
    // EMG (Analog, smoothed)
    // ===============================
    float emg = read_emg();

    // ===============================
    // Temperature (TMP117 - Digital)
    // ===============================
    sensors_event_t tempEvent;
    tmp117.getEvent(&tempEvent);
    float tempC = tempEvent.temperature;

    // ===============================
    // IMU (MPU6050 - Digital)
    // ===============================
    int16_t ax_raw, ay_raw, az_raw;
    int16_t gx_raw, gy_raw, gz_raw;

    imu.getMotion6(&ax_raw, &ay_raw, &az_raw,
                   &gx_raw, &gy_raw, &gz_raw);

    // Convert to physical units (datasheet-based)
    float ax = ax_raw / 16384.0f;   // g (±2g range)
    float ay = ay_raw / 16384.0f;
    float az = az_raw / 16384.0f;

    float gx = gx_raw / 131.0f;     // deg/s (±250 dps range)
    float gy = gy_raw / 131.0f;
    float gz = gz_raw / 131.0f;

    // ===============================
    // JSON Output (Python-friendly)
    // ===============================
    Serial.print("{");
    Serial.print("\"temp_c\":"); Serial.print(tempC); Serial.print(",");
    Serial.print("\"emg\":"); Serial.print(emg); Serial.print(",");
    Serial.print("\"ax\":"); Serial.print(ax); Serial.print(",");
    Serial.print("\"ay\":"); Serial.print(ay); Serial.print(",");
    Serial.print("\"az\":"); Serial.print(az); Serial.print(",");
    Serial.print("\"gx\":"); Serial.print(gx); Serial.print(",");
    Serial.print("\"gy\":"); Serial.print(gy); Serial.print(",");
    Serial.print("\"gz\":"); Serial.print(gz);
    Serial.println("}");
  }
}
