# ===============================
# 1. Imports
# ===============================
import time
import math
import csv
import numpy as np
import pandas as pd
import os
import serial
import json

# ===============================
# 2. Configuration
# ===============================
# ESP32 Serial Configuration
ESP32_PORT = 'COM11'  # Change to your ESP32's COM port
ESP32_BAUDRATE = 115200
TIMEOUT = 1  # seconds

# EMG Sampling Rate
EMG_SAMPLING_RATE = 300  # Must match ESP32

# ===============================
# 3. Data Storage
# ===============================
data_columns = ["timestamp", "temp_c", "emg", "ax", "ay", "az", "gx", "gy", "gz"]
data_log = []
emg_buffer = []
firing_buffer = []      # Separate buffer for muscle firing
temp_buffer = []
accel_buffer = []
gyro_buffer = []
BUFFER_SIZE = 300       # Number of samples for processing
CSV_FILENAME = 'baseline_values.csv'
loop_count = 5

# Create CSV files with headers
with open(CSV_FILENAME, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["temp_c", "rms", "peak"])

with open('emg_temp_features.csv', mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["temp_avg", "rms", "peak", "avg_acceleration", "avg_gyroscope"])

with open('muscle_firing_times_values.csv', mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["muscle_firing"])

# ===============================
# 4. Function Definitions
# ===============================

def initialize_esp32_connection():
    try:
        ser = serial.Serial(ESP32_PORT, ESP32_BAUDRATE, timeout=TIMEOUT)
        print(f"Connected to ESP32 on {ESP32_PORT} at {ESP32_BAUDRATE} baud")
        time.sleep(2)  # Wait for ESP32 reset
        return ser
    except serial.SerialException as e:
        print(f"Error connecting to ESP32: {e}")
        return None

def read_from_esp32(ser):
    try:
        if ser.in_waiting > 0:
            line = ser.readline().decode('utf-8').strip()
            if line:
                data = json.loads(line)
                temp_c = data.get('temp_c', 0)
                emg = data.get('emg', 0)
                ax = data.get('ax', 0)
                ay = data.get('ay', 0)
                az = data.get('az', 0)
                gx = data.get('gx', 0)
                gy = data.get('gy', 0)
                gz = data.get('gz', 0)
                return [temp_c, emg, ax, ay, az, gx, gy, gz]
    except Exception as e:
        print(f"Error reading from ESP32: {e}")
    return None

def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

def calculate_temperature_features(buffer):
    data = np.array(buffer)
    temp_avg = np.mean(data)
    return temp_avg

def calculate_accel_features(buffer):
    data = np.array(buffer)
    accel_magnitude = np.sqrt(np.sum(data**2, axis=1))
    avg_accel = np.mean(accel_magnitude)
    return avg_accel

def calculate_gyro_features(buffer):
    data = np.array(buffer)
    gyro_magnitude = np.sqrt(np.sum(data**2, axis=1))
    avg_gyro = np.mean(gyro_magnitude)
    return avg_gyro

# Correct muscle firing calculation
def calc_muscle_firing(threshold):
    data = np.array(firing_buffer)
    if len(data) < BUFFER_SIZE:
        return []

    above = data >= threshold
    firing_events = []
    in_event = False
    start_idx = 0

    for i, val in enumerate(above):
        if val and not in_event:
            start_idx = i
            in_event = True
        elif not val and in_event:
            duration = (i - start_idx) / EMG_SAMPLING_RATE
            firing_events.append(duration)
            in_event = False

    if in_event:  # Handle ongoing event at buffer end
        duration = (len(data) - start_idx) / EMG_SAMPLING_RATE
        firing_events.append(duration)

    return firing_events

# ===============================
# 5. Main Loop (ESP32 Data Collection)
# ===============================
ser = initialize_esp32_connection()
if ser is None:
    exit(1)

line_count = 0
try:
    while True:
        values = read_from_esp32(ser)
        if values is None or len(values) != 8:
            continue
        temp_c = values[0]
        emg_value = values[1]
        ax, ay, az = values[2:5]
        gx, gy, gz = values[5:8]

        emg_buffer.append(emg_value)
        firing_buffer.append(emg_value)
        temp_buffer.append(temp_c)
        accel_buffer.append([ax, ay, az])
        gyro_buffer.append([gx, gy, gz])

        # Keep buffer size limited
        if len(emg_buffer) > BUFFER_SIZE:
            emg_buffer.pop(0)
        if len(firing_buffer) > BUFFER_SIZE:
            firing_buffer.pop(0)
        if len(temp_buffer) > BUFFER_SIZE:
            temp_buffer.pop(0)
        if len(accel_buffer) > BUFFER_SIZE:
            accel_buffer.pop(0)
        if len(gyro_buffer) > BUFFER_SIZE:
            gyro_buffer.pop(0)

        # Process and write CSV when enough data
        if len(emg_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(emg_buffer)
            temp_avg = calculate_temperature_features(temp_buffer)
            accel_avg = np.mean(np.array(accel_buffer), axis=0)
            gyro_avg = np.mean(np.array(gyro_buffer), axis=0)
            avg_acceleration = np.sqrt(accel_avg[0]**2 + accel_avg[1]**2 + accel_avg[2]**2)
            avg_gyroscope = np.sqrt(gyro_avg[0]**2 + gyro_avg[1]**2 + gyro_avg[2]**2)

            with open('emg_temp_features.csv', mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([temp_avg, rms, peak, avg_acceleration, avg_gyroscope])

            line_count += 1

            # Clear buffers for next batch
            emg_buffer.clear()
            temp_buffer.clear()
            accel_buffer.clear()
            gyro_buffer.clear()

        if line_count >= loop_count:
            break

except KeyboardInterrupt:
    print("Data collection stopped.")

# ===============================
# 6. Calculate Baseline Values
# ===============================
df = pd.read_csv(CSV_FILENAME)
rms_values = df['rms'].tolist()
temp_values = df['temp_c'].tolist()
emg_baseline = np.mean(rms_values)
temp_baseline = np.mean(temp_values)
threshold = max(emg_baseline * 1.35, emg_baseline + 20)
print(f"EMG baseline: {emg_baseline}")
print(f"Temp baseline: {temp_baseline}")
print(f"Threshold set at: {threshold}")

# ===============================
# 7. Muscle Firing Times
# ===============================
muscle_firing_times = calc_muscle_firing(threshold)
if muscle_firing_times:
    firing_time_baseline = np.mean(muscle_firing_times)
else:
    firing_time_baseline = 0.1  # fallback

with open('muscle_firing_times_values.csv', mode='a', newline='') as file:
    writer = csv.writer(file)
    for val in muscle_firing_times:
        writer.writerow([val])

print(f"Muscle Firing Times: {muscle_firing_times}")
print(f"Firing Time Baseline: {firing_time_baseline}")

# ===============================
# 8. Risk Scoring Functions (unchanged)
# ===============================
def clamp(x, low=0, high=100):
    return max(low, min(high, x))

def emg_risk_score(mean_rms, emg_baseline):
    ratio = mean_rms / emg_baseline
    if ratio <= 1.0:
        score = 10 * ratio
    elif ratio <= 1.35:
        score = 30 + (ratio - 1.0) * 100
    else:
        score = 70 + (ratio - 1.35) * 200
    return clamp(score)

def firing_time_risk_score(avg_firing_time, firing_time_baseline):
    ratio = avg_firing_time / firing_time_baseline
    if ratio <= 1.0:
        score = ratio * 15
    elif ratio <= 1.5:
        score = 15 + (ratio - 1.0) * 60
    else:
        score = 45 + (ratio - 1.5) * 40
    return clamp(score)

def combined_emg_risk_score(mean_rms, emg_baseline, avg_firing_time, firing_time_baseline):
    rms_score = emg_risk_score(mean_rms, emg_baseline)
    firing_score = firing_time_risk_score(avg_firing_time, firing_time_baseline)
    return clamp(0.6 * rms_score + 0.4 * firing_score)

def temperature_risk_score(mean_avg, temp_baseline):
    delta = mean_avg - temp_baseline
    if delta <= 0.5:
        score = delta * 10
    elif delta <= 2.0:
        score = 10 + (delta - 0.5) * 25
    else:
        score = 50 + (delta - 2.0) * 20
    return clamp(score)

def accel_risk_score(mean_acceleration):
    if mean_acceleration < 2.0:
        score = mean_acceleration * 5
    elif mean_acceleration < 4.0:
        score = 10 + (mean_acceleration - 2.0) * 15
    else:
        score = 40 + (mean_acceleration - 4.0) * 30
    return clamp(score)

def gyro_risk_score(mean_gyroscope):
    if mean_gyroscope < 250:
        score = mean_gyroscope * 0.04
    elif mean_gyroscope < 500:
        score = 10 + (mean_gyroscope - 250) * 0.08
    else:
        score = 30 + (mean_gyroscope - 500) * 0.07
    return clamp(score)

def total_risk_score(emg_combined_score, temp_score, accel_score, gyro_score):
    return clamp(
        0.45 * emg_combined_score +
        0.15 * temp_score +
        0.2  * accel_score +
        0.2  * gyro_score
    )

def risk_label(score):
    if score < 30:
        return "LOW"
    elif score < 60:
        return "MODERATE"
    else:
        return "HIGH"

# ===============================
# 9. Final Risk Score Calculation
# ===============================
df_features = pd.read_csv('emg_temp_features.csv')
mean_rms = df_features['rms'].mean()
temp_avg = df_features['temp_avg'].mean()
avg_acceleration = df_features['avg_acceleration'].mean()
avg_gyroscope = df_features['avg_gyroscope'].mean()

emg_combined_score = combined_emg_risk_score(
    mean_rms,
    emg_baseline,
    np.mean(muscle_firing_times),
    firing_time_baseline
)
temp_score = temperature_risk_score(temp_avg, temp_baseline)
accel_score = accel_risk_score(avg_acceleration)
gyro_score = gyro_risk_score(avg_gyroscope)

final_risk = total_risk_score(
    emg_combined_score,
    temp_score,
    accel_score,
    gyro_score
)

print(f"EMG (RMS + Firing) Risk: {emg_combined_score:.1f}")
print(f"Temp Risk: {temp_score:.1f}")
print(f"Accel Risk: {accel_score:.1f}")
print(f"Gyro Risk: {gyro_score:.1f}")
print(f"TOTAL RISK SCORE: {final_risk:.1f}")
print("RISK LEVEL:", risk_label(final_risk))
