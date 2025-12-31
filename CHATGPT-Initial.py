import serial
import time
import numpy as np
import pandas as pd
import csv
import os

# ===============================
# Serial Setup
# ===============================
SERIAL_PORT = 'COM3'  # Replace with your ESP32 port
BAUD_RATE = 115200

BUFFER_SIZE = 1200
CSV_FILENAME = 'emg_temp_features.csv'

# ===============================
# Buffers
# ===============================
emg_buffer = []
temp_buffer = []
accel_buffer = []
gyro_buffer = []
analysis_buffer = []

# Create CSV if not exists
if not os.path.exists(CSV_FILENAME):
    with open(CSV_FILENAME, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["temp_avg", "rms", "peak", "avg_acceleration", "avg_gyroscope"])

# ===============================
# Feature Calculation
# ===============================
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

def calculate_temperature_features(buffer):
    return np.mean(buffer)

def calc_muscle_firing(threshold, data_buffer):
    data_array = np.array(data_buffer)
    crossings = np.abs(data_array) >= threshold
    indices = np.where(crossings)[0]
    if len(indices) == 0:
        return []
    events = []
    start = indices[0]
    for i in range(1, len(indices)):
        if indices[i] != indices[i-1] + 1:
            events.append(start)
            start = indices[i]
    events.append(start)
    return [idx / 1200 for idx in events]  # convert to seconds

# ===============================
# Serial Reading
# ===============================
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
time.sleep(2)  # Wait for ESP32

print("Recording workout... Press Ctrl+C to end and calculate risk.")

try:
    while True:
        line = ser.readline().decode().strip()
        if not line:
            continue
        try:
            values = [float(x) for x in line.split(",")]
            temp, emg, ax, ay, az, gx, gy, gz = values

            emg_buffer.append(emg)
            temp_buffer.append(temp)
            accel_buffer.append([ax, ay, az])
            gyro_buffer.append([gx, gy, gz])
            analysis_buffer.append(emg)

        except ValueError:
            continue  # ignore invalid lines

except KeyboardInterrupt:
    print("Workout ended. Calculating risk...")

# ===============================
# Compute Baselines and Features
# ===============================
rms, peak = calculate_features(emg_buffer)
temp_avg = calculate_temperature_features(temp_buffer)
accel_avg = np.mean(np.array(accel_buffer), axis=0)
gyro_avg = np.mean(np.array(gyro_buffer), axis=0)
avg_acceleration = np.sqrt(np.sum(accel_avg**2))
avg_gyroscope = np.sqrt(np.sum(gyro_avg**2))

# Muscle firing
threshold = rms * 1.35
muscle_firing_times = calc_muscle_firing(threshold, analysis_buffer)
firing_time_baseline = np.mean(muscle_firing_times) if muscle_firing_times else 0

# ===============================
# Risk Calculation Functions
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
    ratio = avg_firing_time / firing_time_baseline if firing_time_baseline else 1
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
    return clamp(0.45 * emg_combined_score + 0.15 * temp_score + 0.2 * accel_score + 0.2 * gyro_score)

def risk_label(score):
    if score < 30:
        return "LOW"
    elif score < 60:
        return "MODERATE"
    else:
        return "HIGH"

# ===============================
# Calculate Final Risk Scores
# ===============================
emg_combined_score = combined_emg_risk_score(rms, rms, np.mean(muscle_firing_times), firing_time_baseline)
temp_score = temperature_risk_score(temp_avg, temp_avg)
accel_score = accel_risk_score(avg_acceleration)
gyro_score = gyro_risk_score(avg_gyroscope)

final_risk = total_risk_score(emg_combined_score, temp_score, accel_score, gyro_score)

print(f"EMG (RMS + Firing) Risk: {emg_combined_score:.1f}")
print(f"Temp Risk: {temp_score:.1f}")
print(f"Accel Risk: {accel_score:.1f}")
print(f"Gyro Risk: {gyro_score:.1f}")
print(f"TOTAL RISK SCORE: {final_risk:.1f}")
print("RISK LEVEL:", risk_label(final_risk))
