import serial
import json
import time
import numpy as np
import csv
import os

# ===============================
# CONFIGURATION
# ===============================
PORT = "/dev/tty.usbserial-0001"  # Update for your ESP32
BAUD = 115200
BUFFER_SIZE = 1200
SAMPLE_RATE = 1200  # Hz

# ===============================
# DATA STORAGE
# ===============================
emg_buffer = []
accel_buffer = []
gyro_buffer = []
temp_buffer = []
analysis_buffer = []

CSV_FILENAME = 'emg_temp_features.csv'

# Initialize CSV
with open(CSV_FILENAME, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(["temp_avg", "rms", "peak", "avg_acceleration", "avg_gyroscope"])

# ===============================
# HELPER FUNCTIONS
# ===============================
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

def calculate_temperature_features(buffer):
    return np.mean(buffer)

def clamp(x, low=0, high=100):
    return max(low, min(high, x))

# ------------------------------
# EMG + Firing Risk
# ------------------------------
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

def temperature_risk_score(mean_temp, temp_baseline):
    delta = mean_temp - temp_baseline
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

# ------------------------------
# Muscle firing detection
# ------------------------------
def calc_muscle_firing(analysis_buffer, threshold):
    arr = np.array(analysis_buffer)
    crossings = np.abs(arr) >= threshold
    indices = np.where(crossings)[0]

    firings = []
    if len(indices) > 0:
        start = indices[0]
        for i in range(1, len(indices)):
            if indices[i] != indices[i-1] + 1:
                firings.append(start)
                start = indices[i]
        firings.append(start)
    return [i / SAMPLE_RATE for i in firings]

# ===============================
# MAIN LOOP (DATA COLLECTION)
# ===============================
ser = serial.Serial(PORT, BAUD)
time.sleep(2)
print("Collecting workout data... Press Ctrl+C when finished.")

baseline_temp = None
line_count = 0

try:
    while True:
        line = ser.readline().decode('utf-8').strip()
        try:
            data = json.loads(line)
        except:
            continue

        temp_c = data['temp_c']
        emg = data['emg']
        ax, ay, az = data['ax'], data['ay'], data['az']
        gx, gy, gz = data['gx'], data['gy'], data['gz']

        emg_buffer.append(emg)
        analysis_buffer.append(emg)
        accel_buffer.append([ax, ay, az])
        gyro_buffer.append([gx, gy, gz])
        temp_buffer.append(temp_c)

        if baseline_temp is None:
            baseline_temp = temp_c

        # Flush every BUFFER_SIZE
        if len(emg_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(emg_buffer)
            temp_avg = calculate_temperature_features(temp_buffer)
            accel_avg = np.mean(np.array(accel_buffer), axis=0)
            gyro_avg = np.mean(np.array(gyro_buffer), axis=0)
            avg_acceleration = np.sqrt(np.sum(accel_avg**2))
            avg_gyroscope = np.sqrt(np.sum(gyro_avg**2))

            with open(CSV_FILENAME, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([temp_avg, rms, peak, avg_acceleration, avg_gyroscope])

            emg_buffer.clear()
            temp_buffer.clear()
            accel_buffer.clear()
            gyro_buffer.clear()

except KeyboardInterrupt:
    print("\nWorkout finished. Calculating risk score...")

ser.close()

# ===============================
# FINAL FEATURE CALCULATION
# ===============================
# Load all CSV data
df = []
with open(CSV_FILENAME, 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        df.append(row)

# Mean values
rms_values = [float(r['rms']) for r in df]
temp_values = [float(r['temp_avg']) for r in df]
accel_values = [float(r['avg_acceleration']) for r in df]
gyro_values = [float(r['avg_gyroscope']) for r in df]

mean_rms = np.mean(rms_values)
mean_temp = np.mean(temp_values)
mean_acceleration = np.mean(accel_values)
mean_gyroscope = np.mean(gyro_values)

# EMG baseline & threshold (from initial CSV)
baseline_df = pd.read_csv('baseline_values.csv')
emg_baseline = np.mean(baseline_df['rms'])
temp_baseline = np.mean(baseline_df['temp_c'])
threshold = emg_baseline * 1.35

# Muscle firing
muscle_firing_times = calc_muscle_firing(analysis_buffer, threshold)
firing_time_baseline = 0.05  # Example baseline, adjust based on calibration

# ===============================
# RISK CALCULATION
# ===============================
emg_combined_score = combined_emg_risk_score(
    mean_rms,
    emg_baseline,
    np.mean(muscle_firing_times) if muscle_firing_times else firing_time_baseline,
    firing_time_baseline
)

temp_score = temperature_risk_score(mean_temp, temp_baseline)
accel_score = accel_risk_score(mean_acceleration)
gyro_score = gyro_risk_score(mean_gyroscope)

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
