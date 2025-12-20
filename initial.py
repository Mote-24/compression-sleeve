# ===============================
# 1. Imports
# ===============================
import serial
import time
import math
import csv
import numpy as np

# ===============================
# 2. Serial Configuration
# ===============================
SERIAL_PORT = "COM3"    # Replace with your ESP32 port
BAUD_RATE = 115200      #We can increase the BAUD rate later as needed.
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
BUFFER_SIZE = 1000
CSV_FILENAME = 'emg_features.csv'

# Create CSV file with header
with open(CSV_FILENAME, mode='w', newline='') as file:
    writer = csv.writer(file)
    writer.writerow(["RMS", "Peak"])

# Function to calculate RMS and Peak
def calculate_features(buffer):
    data = np.array(buffer)
    rms = np.sqrt(np.mean(data**2))
    peak = np.max(np.abs(data))
    return rms, peak

# Main loop
while True:
    line = ser.readline().decode("utf-8").strip()
    if not line:
        continue

    try:
        values = [float(v) for v in line.split(",")]
        emg_value = values[2]          # EMG is 3rd value
        emg_buffer.append(emg_value)

        if len(emg_buffer) >= BUFFER_SIZE:
            rms, peak = calculate_features(emg_buffer)
            #timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

            # Append to CSV
            with open(CSV_FILENAME, mode='a', newline='') as file:
                writer = csv.writer(file)
                writer.writerow([rms, peak])

            emg_buffer.clear()  # reset buffer

    except ValueError:
        continue  # skip bad lines
