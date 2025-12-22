# ===============================
# 1. Imports
# ===============================
import serial
import time
import math
import csv
import numpy as np
import random
import pandas as pd


# ===============================
# 2. Serial Configuration
# ===============================
SERIAL_PORT = "COM3"    # Replace with your ESP32 port
BAUD_RATE = 115200
TIMEOUT = 1             # seconds

# ===============================
# 3. Initialize Serial
# ===============================
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=TIMEOUT)
time.sleep(2)  # wait for ESP32 to reset

# ===============================
# 4. Data Storage
# ===============================
data_columns = ["timestamp", "temp_c", "emg", "ax", "ay", "az", "gx", "gy", "gz"]
data_log = []
    # EMG: 
emg_buffer = []
analysis_buffer = []
accel_buffer = []
gyro_buffer = []
BUFFER_SIZE = 1000
CSV_FILENAME = 'emg_features.csv'
IMU_FILE = 'emg_features_simulated.csv'

# Create CSV file with header
with open(CSV_FILENAME, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["timestamp", "rms", "peak"])

# Function to calculate RMS and Peak
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

# Main loop
try:
    while True:
        line = ser.readline().decode("utf-8").strip()
        if not line:
            continue

        try:
            values = [float(v) for v in line.split(",")]
            #Safety check for correct number of values
            if len(values) != 8:
                continue
            
            emg_value = values[2]          # EMG is 3rd value
            emg_buffer.append(emg_value)
            analysis_buffer.append(emg_value)     # for analysis
            if len(analysis_buffer) > BUFFER_SIZE:
                analysis_buffer.pop(0)

            if len(emg_buffer) >= BUFFER_SIZE:
                rms, peak = calculate_features(emg_buffer)
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            
            # Append to CSV
                with open(CSV_FILENAME, mode='a', newline='') as file:
                    writer = csv.writer(file)
                    writer.writerow([timestamp, rms, peak])

                    emg_buffer.clear()  # reset buffer

        except ValueError:
            continue  # skip bad lines
except KeyboardInterrupt:
    print("Data collection stopped.")
    ser.close()


# Step 5: Analyze the EMG values:
while True:
        try:
            # Load data (only if file exists)
            df = pd.read_csv(CSV_FILENAME)
            if len(df) >= 20:
           #     # Assuming 'rms_column' is the name of your data column
                # Calculate the mean of the entire column or a specific range
                rms_values = df['rms'].tolist()
                baseline = np.mean(rms_values)
                break  # Exit the loop once calculated
            
        except FileNotFoundError:
            print("Waiting for file...")
threshold = baseline * 1.35
print(baseline)
print(f"Threshold set at: {threshold}")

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
        line = ser.readline().decode("utf-8").strip()
        if not line:
            continue
        try:
            values = [float(v) for v in line.split(",")]
            #Safety check for correct number of values
            if len(values) != 8:
                continue
        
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
        except ValueError:
            continue  # skip bad lines
except KeyboardInterrupt:
    print("Accelerometer & Gyroscope processing stopped.")

### Temperature Analysis ###
with open ('temperature_analysis.csv', mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["avg_temperature"])

temp_buffer = []
try:
    while True:
        # Simulate reading from serial
        line = ser.readline().decode("utf-8").strip()
        if not line:
            continue
        try:
            values = [float(v) for v in line.split(",")]
            #Safety check for correct number of values
            if len(values) != 8:
                continue
        
            temp_c = values[0]
            temp_buffer.append(temp_c)
        
        # Process every 5 seconds
            if len(temp_buffer) >= 5000:  # 5000 samples at 1000 Hz = 5 seconds
                temp_avg = np.mean(temp_buffer)
                with open('temperature_analysis.csv', mode='a', newline='') as file:
                    writer = csv.writer(file)
                    writer.writerow([temp_avg])
            
                temp_buffer.clear()  # reset buffer
        
        # Short delay to simulate 1000 Hz sampling rate
            time.sleep(1/1000)
        except ValueError:
            continue  # skip bad lines
except KeyboardInterrupt:
    print("Temperature analysis stopped.")

TEMP_FILENAME = 'temperature_analysis.csv'

while True:
    try:
            # Load data (only if file exists)
            df = pd.read_csv(TEMP_FILENAME)
            if len(df) >= 6:
           #     # Assuming 'rms_column' is the name of your data column
                # Calculate the mean of the entire column or a specific range
                temp_values = df['avg_temperature'].tolist()
                temp_baseline = np.mean(temp_values)
                break  # Exit the loop once calculated
    except FileNotFoundError:
            print("Waiting for temperature file...")
    except KeyboardInterrupt:
            print("Temperature analysis interrupted.")
            break

temp_threshold = temp_baseline * 1.10 # will update this later
print(f"Temperature baseline: {temp_baseline}")
