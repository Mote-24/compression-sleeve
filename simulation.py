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

# ===============================
# 2. Data Storage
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
BUFFER_SIZE = 1000
CSV_FILENAME = 'baseline_values.csv'
IMU_FILE = 'imu_data_simulated.csv'

# Create CSV file with header
with open(CSV_FILENAME, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["temp_c", "rms", "peak"])

# Function to calculate RMS and Peak
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

def calculate_temperature_features(buffer):
    data = np.array(buffer)
    avg_temp = np.mean(data)
    return avg_temp
# ===============================
# 3. Simulate serial data
# ===============================
def generate_fake_data():
    """
    Generates a fake line of data as if coming from ESP32:
    temp_c, emg, ax, ay, az, gx, gy, gz
    """
    temp_c = 25 + random.uniform(-0.5, 0.5)           # small temp fluctuation
    emg = random.uniform(-1, 1) * 1000               # simulate EMG signal
    ax = random.uniform(0, 16)
    ay = random.uniform(0, 16)
    az = random.uniform(0, 16)
    gx = random.uniform(0, 2000)
    gy = random.uniform(0, 2000)
    gz = random.uniform(0, 2000)
    return [temp_c, emg, ax, ay, az, gx, gy, gz]

# ===============================
# 4. Main loop (simulated)
# ===============================
line_count = 0
try:
    while True:
        # Simulate reading from serial
        values = generate_fake_data()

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

        analysis_buffer.append(emg_values)     # for analysis
        if len(analysis_buffer) > BUFFER_SIZE:
            analysis_buffer.pop(0)      

        if len(emg_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(emg_buffer)
            #timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

        if len(temp_buffer) >= BUFFER_SIZE:  # 5000 samples at 1000 Hz = 5 seconds
            temp_avg = np.mean(temp_buffer)

            # Append to CSV
            with open(CSV_FILENAME, mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([temp_avg, rms, peak])
                line_count += 1
            #analysis_buffer = emg_buffer.copy()  # store for later analysis
            emg_buffer.clear()  # reset buffer
            temp_buffer.clear()  # reset buffer
        # Wait a short time to simulate serial data rate
        time.sleep(0.001)  # 1000 Hz
        if line_count >= 20:
            break  # Exit loop after collecting enough data
except KeyboardInterrupt:
    print("Data collection simulation stopped.")


# Step 5: Analyze the EMG values:
while True:
        try:
            # Load data (only if file exists)
            df = pd.read_csv(CSV_FILENAME)
            if len(df) >= 20:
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

with open('emg_temp_features.csv', mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["temp_avg", "rms", "peak"])

try:
    while True:
        values = generate_fake_data()  
        emg_value = values[1]
        temp_c = values[0]

        second_buffer.append(emg_value)
        third_buffer.append(temp_c)

        #if len(second_buffer) >= BUFFER_SIZE:
        #    second_buffer.pop(0) 
        #if len(third_buffer) >= BUFFER_SIZE:
        #    third_buffer.pop(0)
        
        if len(second_buffer) >= BUFFER_SIZE and len(third_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(second_buffer)
            temp_avg = calculate_temperature_features(third_buffer)
            with open('emg_temp_features.csv', mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([temp_avg, rms, peak])
                file.flush()
                os.fsync(file.fileno())  # flush OS buffer

            second_buffer.clear()
            third_buffer.clear()
        time.sleep(0.001)  # 1000 Hz
except KeyboardInterrupt:
    with open('emg_temp_features.csv', 'w', newline='') as file:
        pass
    print("EMG and Temperature feature logging stopped.")

analysis_array = np.array(analysis_buffer)

# Detect crossings above threshold
crossings = np.abs(analysis_array) >= threshold

# Find indices where crossings occur
crossing_indices = np.where(crossings)[0]

# Group consecutive indices into single events
muscle_firings = []
if len(crossing_indices) > 0:
    start = crossing_indices[0]
    for i in range(1, len(crossing_indices)):
        if crossing_indices[i] != crossing_indices[i-1] + 1:
            muscle_firings.append(start)
            start = crossing_indices[i]
    muscle_firings.append(start)

# Convert indices to time in seconds (assuming 1000 Hz sampling rate)
muscle_firing_times = [idx / 1000 for idx in muscle_firings]

# Calculate average firing time
if len(muscle_firing_times) > 0:
    average_firing_time = np.mean(muscle_firing_times)
    print(f"Average muscle firing time: {average_firing_time:.3f} s")
else:
    print("No muscle firings detected")

# ===============================
# Accelerometer & Gyroscope Analysis
# ===============================

ACCEL_BUFFER_SIZE = 1200  # 1200 samples = 1 second
GYRO_BUFFER_SIZE = 1200

with open(IMU_FILE, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["avg_acceleration", "avg_gyroscope"])

# Buffers for one-second processing
accel_second_buffer = []
gyro_second_buffer = []

try:
    while True:
        # Simulate reading from serial
        values = generate_fake_data()
        
        # Extract accelerometer and gyroscope values
        ax, ay, az = values[2:5]
        gx, gy, gz = values[5:8]
        
        # Add to 1-second buffers
        accel_second_buffer.append([ax, ay, az])
        gyro_second_buffer.append([gx, gy, gz])
        
        
        # Process every second
        if len(accel_second_buffer) >= ACCEL_BUFFER_SIZE and len(gyro_second_buffer) >= GYRO_BUFFER_SIZE:
            accel_avg = np.mean(np.array(accel_second_buffer), axis=0)
            gyro_avg = np.mean(np.array(gyro_second_buffer), axis=0)
            avg_acceleration = np.sqrt(accel_avg[0]**2 + accel_avg[1]**2 + accel_avg[2]**2)
            avg_gyroscope = np.sqrt(gyro_avg[0]**2 + gyro_avg[1]**2 + gyro_avg[2]**2)


            with open(IMU_FILE, mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([avg_acceleration, avg_gyroscope])

            # Reset both buffer
            accel_second_buffer.clear()
            gyro_second_buffer.clear()
        
        # Short delay to simulate 1200 Hz sampling rate
        time.sleep(1/1200)

except KeyboardInterrupt:
    print("Accelerometer & Gyroscope processing stopped.")

mean_acceleration = np.mean(avg_acceleration) 
mean_gyroscope = np.mean(avg_gyroscope)
print(f"Mean Acceleration: {mean_acceleration}")
print(f"Mean Gyroscope: {mean_gyroscope}")
