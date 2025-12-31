# ===============================
# 1. Imports
# ===============================
import time
import csv
import numpy as np
import pandas as pd
import os
import serial
import json

# ===============================
# 2. Configuration
# ===============================
ESP32_PORT = 'COM3'
ESP32_BAUDRATE = 115200
TIMEOUT = 1

SAMPLE_RATE = 1000
BUFFER_SIZE = SAMPLE_RATE

CSV_BASELINE = 'baseline_values.csv'
CSV_FEATURES = 'emg_temp_features.csv'
CSV_FIRING = 'muscle_firing_times_values.csv'

# ===============================
# 3. Buffers
# ===============================
emg_buffer = []
temp_buffer = []
accel_buffer = []
gyro_buffer = []
analysis_buffer = []

# ===============================
# 4. Serial Functions
# ===============================
def init_serial():
    ser = serial.Serial(ESP32_PORT, ESP32_BAUDRATE, timeout=TIMEOUT)
    time.sleep(2)
    print("ESP32 connected")
    return ser

def read_esp32(ser):
    try:
        line = ser.readline().decode().strip()
        if not line:
            return None
        data = json.loads(line)

        # EMG centered around zero
        emg = data["emg"]

        return [
            data["temp_c"],
            emg,
            data["ax"], data["ay"], data["az"],
            data["gx"], data["gy"], data["gz"]
        ]
    except:
        return None

# ===============================
# 5. Feature Functions
# ===============================
def rms_peak(buffer):
    arr = np.array(buffer)
    return np.sqrt(np.mean(arr**2)), np.max(np.abs(arr))

def magnitude_avg(buffer):
    arr = np.array(buffer)
    mag = np.sqrt(np.sum(arr**2, axis=1))
    return np.mean(mag)

# ===============================
# 6. Baseline Collection
# ===============================
with open(CSV_BASELINE, 'w', newline='') as f:
    csv.writer(f).writerow(["temp_c", "rms", "peak"])

ser = init_serial()

baseline_samples = 10
count = 0

while count < baseline_samples:
    values = read_esp32(ser)
    if values is None:
        continue

    temp, emg, ax, ay, az, gx, gy, gz = values

    emg_buffer.append(emg)
    temp_buffer.append(temp)

    if len(emg_buffer) >= BUFFER_SIZE:
        rms, peak = rms_peak(emg_buffer)
        temp_avg = np.mean(temp_buffer)

        with open(CSV_BASELINE, 'a', newline='') as f:
            csv.writer(f).writerow([temp_avg, rms, peak])

        emg_buffer.clear()
        temp_buffer.clear()
        count += 1

    time.sleep(1 / SAMPLE_RATE)

df = pd.read_csv(CSV_BASELINE)
emg_baseline = df["rms"].mean()
temp_baseline = df["temp_c"].mean()
threshold = emg_baseline * 1.35

print("Baselines ready")

# ===============================
# 7. Feature Logging
# ===============================
with open(CSV_FEATURES, 'w', newline='') as f:
    csv.writer(f).writerow(
        ["temp_avg", "rms", "peak", "avg_accel", "avg_gyro"]
    )

with open(CSV_FIRING, 'w', newline='') as f:
    csv.writer(f).writerow(["firing_time"])

muscle_firing_times = []
last_firing_time = 0

while True:
    values = read_esp32(ser)
    if values is None:
        continue

    temp, emg, ax, ay, az, gx, gy, gz = values

    emg_buffer.append(emg)
    temp_buffer.append(temp)
    accel_buffer.append([ax, ay, az])
    gyro_buffer.append([gx, gy, gz])
    analysis_buffer.append(emg)

    if len(analysis_buffer) > BUFFER_SIZE:
        analysis_buffer.pop(0)

    if len(emg_buffer) >= BUFFER_SIZE:
        rms, peak = rms_peak(emg_buffer)
        temp_avg = np.mean(temp_buffer)
        avg_accel = magnitude_avg(accel_buffer)
        avg_gyro = magnitude_avg(gyro_buffer)

        with open(CSV_FEATURES, 'a', newline='') as f:
            csv.writer(f).writerow(
                [temp_avg, rms, peak, avg_accel, avg_gyro]
            )

        # Muscle firing detection
        arr = np.array(analysis_buffer)
        crossings = np.where(np.abs(arr) >= threshold)[0]
        if len(crossings) > 0:
            firing_time = crossings[0] / SAMPLE_RATE
            now = time.time()
            if now - last_firing_time > 1:
                with open(CSV_FIRING, 'a', newline='') as f:
                    csv.writer(f).writerow([firing_time])
                muscle_firing_times.append(firing_time)
                last_firing_time = now

        emg_buffer.clear()
        temp_buffer.clear()
        accel_buffer.clear()
        gyro_buffer.clear()

    time.sleep(1 / SAMPLE_RATE)
