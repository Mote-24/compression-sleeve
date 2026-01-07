# ===============================
# 1. Imports
# ===============================
from fileinput import filename
import time
import math
import csv
import numpy as np
import random
import pandas as pd
import os
import serial
import json

# ===============================
# 2. Configuration
# ===============================
# ESP32 Serial Configuration
ESP32_PORT = 'COM11'  # Change this to your ESP32's COM port
ESP32_BAUDRATE = 115200
TIMEOUT = 1  # seconds

# ===============================
# ESP32 PIN CONFIGURATION
# ===============================
# EMG Sensor (Analog)
EMG_PIN = 'A2'  # GPIO35 (Analog Input Pin 2)

# IMU Sensor (I2C) - MPU6050 or similar
IMU_I2C_SDA = 'SDA'  # GPIO21
IMU_I2C_SCL = 'SCL'  # GPIO22
IMU_ADDRESSES = {
    'accel_x': 0x3B,  # Accelerometer X (high byte)
    'accel_y': 0x3D,  # Accelerometer Y (high byte)
    'accel_z': 0x3F,  # Accelerometer Z (high byte)
    'gyro_x': 0x43,   # Gyroscope X (high byte)
    'gyro_y': 0x45,   # Gyroscope Y (high byte)
    'gyro_z': 0x47    # Gyroscope Z (high byte)
}

# Temperature Sensor (I2C) - Shares I2C with IMU
TEMP_I2C_SDA = 'SDA'  # GPIO21 (same as IMU)
TEMP_I2C_SCL = 'SCL'  # GPIO22 (same as IMU)
TEMP_SENSOR_I2C_ADDRESS = 0x48  # Default address for common I2C temp sensors (e.g., TMP102, LM75)

# ===============================
# 3. Data Storage
# ===============================
data_columns = ["timestamp", "temp_c", "emg", "ax", "ay", "az", "gx", "gy", "gz"]
data_log = []
emg_buffer = []
analysis_buffer = []
accel_buffer = []  
gyro_buffer = []
temp_buffer = []
second_buffer = []
third_buffer = []
accel_second_buffer = []
gyro_second_buffer = []
accel_third_buffer = []
gyro_third_buffer = []
fourth_buffer = []
fifth_buffer = []
sixth_buffer = []
BUFFER_SIZE = 175/1.4 # Number of samples to collect before processing
CSV_FILENAME = 'baseline_values.csv'
IMU_FILE = 'imu_data_simulated.csv'
loop_count = 20

# Create CSV file with header
with open(CSV_FILENAME, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["temp_c", "rms", "peak"])

# ===============================
# 4. Function Definitions
# ===============================

def initialize_esp32_connection():
    """
    Initialize serial connection to ESP32.
    Returns the serial object if successful, None if failed.
    """
    try:
        ser = serial.Serial(ESP32_PORT, ESP32_BAUDRATE, timeout=TIMEOUT)
        print(f"Connected to ESP32 on {ESP32_PORT} at {ESP32_BAUDRATE} baud")
        time.sleep(2)  # Wait for ESP32 to reset
        return ser
    except serial.SerialException as e:
        print(f"Error connecting to ESP32: {e}")
        print(f"Make sure ESP32 is connected to {ESP32_PORT}")
        return None

def read_from_esp32(ser):
    """
    Read a line of data from ESP32.
    Expected format: JSON string with sensor data from specific pins.
    
    Pin Configuration:
    - EMG: A2 (GPIO35, Analog Input)
    - IMU (I2C): Accelerometer & Gyroscope (MPU6050 or similar)
    - Temperature: I2C (Shared with IMU on SDA/SCL)
    
    Expected JSON format:
    {
        "emg": 512,
        "ax": 0.5, "ay": 0.2, "az": 9.8,
        "gx": 10, "gy": 5, "gz": 2,
        "temp_c": 34.5
    }
    
    Returns a list: [temp_c, emg, ax, ay, az, gx, gy, gz] or None if error
    """
    try:
            line = ser.readline().decode('utf-8').strip()
            if line:
                data = json.loads(line)
                
                # Extract values from specific pins/sensors
                # EMG from A2 pin
                emg = data.get('emg', 0)
                
                # IMU (I2C SDA/SCL) - Accelerometer
                ax = data.get('ax', 0)
                ay = data.get('ay', 0)
                az = data.get('az', 0)
                
                # IMU (I2C SDA/SCL) - Gyroscope
                gx = data.get('gx', 0)
                gy = data.get('gy', 0)
                gz = data.get('gz', 0)
                
                # Temperature sensor (I2C SDA/SCL)
                temp_c = data.get('temp_c', 0)
                
                # Return values in the expected order
                values = [temp_c, emg, ax, ay, az, gx, gy, gz]
                #print(values)
                return values
    except json.JSONDecodeError:
        print(f"Invalid JSON received: {line}")
    except Exception as e:
        print(f"Error reading from ESP32: {e}")
    
    return None

# Function to calculate RMS and Peak
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

def calculate_temperature_features(buffer):
    data = np.array(buffer)
    temp_avg = np.mean(data)
    #temp_std = np.std(data)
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

# ===============================
# 5. Main loop (ESP32 data collection)
# ===============================

# Initialize ESP32 connection
ser = initialize_esp32_connection()

if ser is None:
    print("Failed to initialize ESP32 connection. Exiting...")
    exit(1)

line_count = 0
try:
    while True:
        # Simulate reading from serial
        values = read_from_esp32(ser)
        if values is None or len(values) != 8:
            continue
        temp_c = values[0]
        temp_buffer.append(temp_c)

        emg_values = values[1]  # EMG is 2nd value in simulated list
        emg_buffer.append(emg_values)

        # Accelerometer
        ax, ay, az = values[2:5]
        accel_buffer.append([ax, ay, az])
     
        # Gyroscope
        gx, gy, gz = values[5:8]
        gyro_buffer.append([gx, gy, gz])

        analysis_buffer.append(emg_values)
        if len(analysis_buffer) > BUFFER_SIZE:
            analysis_buffer.pop(0)      

        if len(temp_buffer) >= BUFFER_SIZE and len(emg_buffer) >= BUFFER_SIZE:  # 5000 samples at 1000 Hz = 5 seconds
            temp_avg = np.mean(temp_buffer)
            rms, peak = calculate_features(emg_buffer)
            # Append to CSV
            with open(CSV_FILENAME, mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([temp_avg, rms, peak])
                line_count += 1
                file.flush()
                os.fsync(file.fileno())
            #analysis_buffer = emg_buffer.copy()  # store for later analysis
            emg_buffer.clear()  # reset buffer
            temp_buffer.clear()  # reset buffer
        # Wait a short time to simulate serial data rate
        #time.sleep(1/1200)  # 1200 Hz
        if line_count >= loop_count:
            break  # Exit loop after collecting enough data
except KeyboardInterrupt:
    print("Data collection simulation stopped.")


# Step 5: Analyze the EMG values:
while True:
        try:
            # Load data (only if file exists)
            df = pd.read_csv(CSV_FILENAME)
            if len(df) >= loop_count:
           #     # Assuming 'rms_column' is the name of your data column
                # Calculate the mean of the entire column or a specific range
                rms_values = df['rms'].tolist()
                emg_baseline = np.mean(rms_values)
                temp_values = df['temp_c'].tolist()
                temp_baseline = np.mean(temp_values)
                break  # Exit the loop once calculated
        except FileNotFoundError:
            print("Waiting for file...")
threshold = emg_baseline * 1.35
print(f"emg_baseline: {emg_baseline}")
print(f"temp_baseline: {temp_baseline}")
print(f"Threshold set at: {threshold}")

with open('emg_temp_features.csv', mode='w', newline='') as file1:
        writer = csv.writer(file1)
        writer.writerow(["temp_avg", "rms", "peak", "avg_acceleration", "avg_gyroscope"])

# Ensure muscle firing values CSV exists with header (create once)
with open('muscle_firing_times_values.csv', mode='w', newline='') as file2:
    writer = csv.writer(file2)
    writer.writerow(["muscle_firing"])

# Timestamp to throttle muscle firing appends to once per second
last_firing_append_time = 0.0

second_line_count = 0
try:
    while True:
        values = read_from_esp32(ser)
        if values is None or len(values) != 8:
            continue
        emg_value = values[1]
        temp_c = values[0]

        ax, ay, az = values[2:5]
        gx, gy, gz = values[5:8]
        
        second_buffer.append(emg_value)
        third_buffer.append(temp_c)

        # Add to 1-second buffers
        accel_second_buffer.append([ax, ay, az])
        gyro_second_buffer.append([gx, gy, gz])

        analysis_buffer.append(emg_value)     # for analysis
        if len(analysis_buffer) > BUFFER_SIZE:
            analysis_buffer.pop(0)
        
        if len(second_buffer) >= BUFFER_SIZE and len(third_buffer) >= BUFFER_SIZE and len(accel_second_buffer) >= BUFFER_SIZE and len(gyro_second_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(second_buffer)
            temp_avg = calculate_temperature_features(third_buffer)
            accel_avg = np.mean(np.array(accel_second_buffer), axis=0)
            gyro_avg = np.mean(np.array(gyro_second_buffer), axis=0)
            avg_acceleration = np.sqrt(accel_avg[0]**2 + accel_avg[1]**2 + accel_avg[2]**2)
            avg_gyroscope = np.sqrt(gyro_avg[0]**2 + gyro_avg[1]**2 + gyro_avg[2]**2)
            with open('emg_temp_features.csv', mode='a', newline='') as file1:
                writer = csv.writer(file1)
                writer.writerow([float(temp_avg), float(rms), float(peak), float(avg_acceleration), float(avg_gyroscope)])
                second_line_count += 1
                file1.flush()
                os.fsync(file1.fileno())  # flush OS buffer

            second_buffer.clear()
            third_buffer.clear()
            accel_second_buffer.clear()
            gyro_second_buffer.clear()
        #time.sleep(1/1200)  # 1200 Hz

        if second_line_count >= loop_count:
            break
except KeyboardInterrupt:
    print("EMG and Temperature feature logging stopped.")

def calc_muscle_firing():
    analysis_array = np.array(analysis_buffer)

# Detect crossings above threshold
    crossings = np.abs(analysis_array) >= threshold

# Find indices where crossings occur
    crossing_indices = np.where(crossings)[0]

# Group consecutive indices into single events
    muscle_firings = []
    if len(crossing_indices) > 0:
        #print(crossing_indices)
        start = crossing_indices[0]
        for i in range(1, len(crossing_indices)):
            if crossing_indices[i] != crossing_indices[i-1] + 1:
                muscle_firings.append(start)
                start = crossing_indices[i]
        muscle_firings.append(start)

# Convert indices to time in seconds (assuming 1000 Hz sampling rate)
    global muscle_firing_times
    #print(f"muscle firing 333: {muscle_firings}")
    muscle_firing_times = [idx / 300 for idx in muscle_firings]
    #print(f"muscle_firing_times 334: {muscle_firing_times}")

    return muscle_firing_times

calc_muscle_firing()
# Calculate average firing time

while True:
        dn = pd.read_csv('emg_temp_features.csv')
        if len(dn) >= loop_count and len(muscle_firing_times) > 0:
            firing_time_baseline = np.mean(muscle_firing_times)
            print(f"Muscle Firing: {firing_time_baseline}")
            break

def muscle_firing_values_function():
    global last_firing_append_time
    now = time.time()
    # Only append at most once per second
    if now - last_firing_append_time < 1.0:
        return
    firing_values = calc_muscle_firing()
    last_firing_append_time = now
    if not firing_values:
        return
    muscle_firing_values = np.mean(firing_values)
    with open('muscle_firing_times_values.csv', mode='a', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([muscle_firing_values])
        file.flush()
        os.fsync(file.fileno())

third_line_count = 0
try:
    while True:
        values = read_from_esp32(ser)
        if values is None or len(values) != 8:
            continue
        emg_value = values[1]
        temp_c = values[0]
        ax, ay, az = values[2:5]
        gx, gy, gz = values[5:8]
    
        accel_third_buffer.append([ax, ay, az])
        gyro_third_buffer.append([gx, gy, gz])
        fourth_buffer.append(emg_value)
        fifth_buffer.append(temp_c)
    
        if len(fourth_buffer) >= BUFFER_SIZE and len(fifth_buffer) >= BUFFER_SIZE and len(accel_third_buffer) >= BUFFER_SIZE and len(gyro_third_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(fourth_buffer)
            temp_avg = calculate_temperature_features(fifth_buffer)
            accel_avg = np.mean(np.array(accel_third_buffer), axis=0)
            gyro_avg = np.mean(np.array(gyro_third_buffer), axis=0)
            avg_acceleration = np.sqrt(accel_avg[0]**2 + accel_avg[1]**2 + accel_avg[2]**2)
            avg_gyroscope = np.sqrt(gyro_avg[0]**2 + gyro_avg[1]**2 + gyro_avg[2]**2)

            with open('emg_temp_features.csv', mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([temp_avg, rms, peak, avg_acceleration, avg_gyroscope])
                third_line_count += 1
                file.flush()
                os.fsync(file.fileno())

            fourth_buffer.clear()
            fifth_buffer.clear()
            accel_third_buffer.clear()
            gyro_third_buffer.clear()
        #time.sleep(1/1200)

        # Attempt to append muscle firing average (function throttles to 1s)
        muscle_firing_values_function()

        #if third_line_count >= loop_count:
        #    continue

except KeyboardInterrupt:
    print("finshed")

with open('emg_temp_features.csv', mode='r') as file:
    reader = csv.reader(file)
    next(reader)  # Skip header
    avg_acceleration = []
    avg_gyroscope = []
    avg_temp = []
    rms_data = []
    for row in reader:
        avg_acceleration.append(float(row[3]))
        avg_gyroscope.append(float(row[4]))
        avg_temp.append(float(row[0]))
        rms_data.append(float(row[1]))

mean_acceleration = np.mean(avg_acceleration) 
mean_gyroscope = np.mean(avg_gyroscope)
mean_temp = np.mean(avg_temp)
mean_rms = np.mean(rms_data)
print(f"Mean Acceleration: {mean_acceleration}")
print(f"Mean Gyroscope: {mean_gyroscope}")
print(f"Mean Temperature: {mean_temp}")
print(f"Mean RMS: {mean_rms}")

####Calculate the real muscle firing scores in CSV####
#### Mini Score and Total Score Code ###

# ------------------------------
# Helper function to clamp values
# ------------------------------
def clamp(x, low=0, high=100):
    return max(low, min(high, x))


# ------------------------------
# EMG Risk Score (RMS only)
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


# ------------------------------
# Muscle Firing Time Risk Score
# ------------------------------
def firing_time_risk_score(avg_firing_time, firing_time_baseline):
    """
    avg_firing_time: current average firing time (seconds)
    firing_time_baseline: baseline average firing time (seconds)
    """
    ratio = avg_firing_time / firing_time_baseline

    if ratio <= 1.0:
        score = ratio * 15                 # 0–15
    elif ratio <= 1.5:
        score = 15 + (ratio - 1.0) * 60    # 15–45
    else:
        score = 45 + (ratio - 1.5) * 40    # 45–100

    return clamp(score)


# ------------------------------
# Combined EMG Risk Score (RMS + Firing)
# ------------------------------
def combined_emg_risk_score(mean_rms, emg_baseline, avg_firing_time, firing_time_baseline):
    rms_score = emg_risk_score(mean_rms, emg_baseline)
    firing_score = firing_time_risk_score(avg_firing_time, firing_time_baseline)

    # Weighted combination (60% RMS, 40% firing time)
    return clamp(0.6 * rms_score + 0.4 * firing_score)


# ------------------------------
# Temperature Risk Score
# ------------------------------
def temperature_risk_score(mean_avg, temp_baseline):
    delta = mean_avg - temp_baseline

    if delta <= 0.5:
        score = delta * 10
    elif delta <= 2.0:
        score = 10 + (delta - 0.5) * 25
    else:
        score = 50 + (delta - 2.0) * 20

    return clamp(score)


# ------------------------------
# Accelerometer Risk Score
# ------------------------------
def accel_risk_score(mean_acceleration):
    print(mean_acceleration)
    if mean_acceleration < 2.0:
        score = mean_acceleration * 5      # scale 0–10
    elif mean_acceleration < 4.0:
        score = 10 + (mean_acceleration - 2.0) * 15  # scale 10–40
    else:
        score = 40 + (mean_acceleration - 4.0) * 30  # scale 40–100

    return clamp(score)
    

# ------------------------------
# Gyroscope Risk Score
# ------------------------------
def gyro_risk_score(mean_gyroscope):
    if mean_gyroscope < 250:
        score = mean_gyroscope * 0.04
    elif mean_gyroscope < 500:
        score = 10 + (mean_gyroscope - 250) * 0.08
    else:
        score = 30 + (mean_gyroscope - 500) * 0.07

    return clamp(score)


# ------------------------------
# Final Total Risk Score (UPDATED)
# ------------------------------
def total_risk_score(emg_combined_score, temp_score, accel_score, gyro_score):
    return clamp(
        0.45 * emg_combined_score +  # EMG now includes firing time
        0.15 * temp_score +
        0.2  * accel_score +
        0.2  * gyro_score
    )


# ------------------------------
# Risk Label
# ------------------------------
def risk_label(score):
    if score < 30:
        return "LOW"
    elif score < 60:
        return "MODERATE"
    else:
        return "HIGH"


# ===============================
# USE AFTER FEATURE CALCULATION
# Requires: rms, temp_avg, avg_acceleration, avg_gyroscope
#           emg_baseline, temp_baseline, avg_firing_time, firing_time_baseline
# ===============================
emg_combined_score = combined_emg_risk_score(
    mean_rms,
    emg_baseline,
    np.mean(muscle_firing_times),
    firing_time_baseline
)
temp_score = temperature_risk_score(temp_avg, temp_baseline)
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
