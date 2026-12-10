# Smart Compression Sleeve: Muscle Strain Risk Monitor

A wearable compression sleeve that watches muscle activity, movement and skin temperature in real
time and turns them into a single **injury-risk score (0–100)** with a LOW / MODERATE / HIGH
label. Built for the **Conrad Challenge**.

The idea: muscle strains usually build up before they happen. Fatigued muscles fire harder and
longer, skin over an overworked muscle warms up, and movement gets more intense. A sleeve that
learns your normal baseline can flag when you drift away from it, before you get hurt.

## How it works

```
 Sensors in the sleeve  ──►  ESP32  ──JSON over serial──►  Python  ──►  Risk score
 • EMG (muscle activity)                                   1. learn your baseline
 • IMU: accelerometer + gyroscope                          2. extract features every window
 • Skin temperature                                        3. score each signal, combine
```

### 1. Hardware

| Sensor | Connection | What it measures |
|---|---|---|
| EMG sensor | ESP32 analog pin (GPIO35) | Electrical activity of the muscle |
| MPU6050 IMU | I²C (GPIO21 SDA / GPIO22 SCL) | Acceleration and rotation of the limb |
| TMP117 temperature sensor | Shared I²C bus | Skin temperature over the muscle |

The ESP32 (`firmware/sleeve_sensors/sleeve_sensors.ino`) streams one JSON reading per sample at 115200 baud:

```json
{"emg": 512, "ax": 0.5, "ay": 0.2, "az": 9.8, "gx": 10, "gy": 5, "gz": 2, "temp_c": 34.5}
```

### 2. Calibration: learning your baseline

When you start, the sleeve records you at rest. For each window of samples it computes the
EMG **RMS** and **peak** plus the average temperature, then averages the windows into your
personal `emg_baseline` and `temp_baseline`. The muscle-firing threshold is set at
**1.35 × baseline RMS**.

### 3. Monitoring: features per window

During activity, each window produces:

- **EMG RMS and peak:** how hard the muscle is working
- **Muscle firing times:** moments the EMG signal crosses the threshold, grouped into separate firing events
- **Average temperature**
- **Acceleration and gyroscope magnitude:** how intense the movement is

Features are logged to CSV (`emg_temp_features.csv`, `muscle_firing_times_values.csv`) so each
session can be reviewed afterwards.

### 4. Scoring

Each signal gets its own 0–100 sub-score, compared against **your** baseline rather than a
population average. The scores rise gently near normal and steeply once you're well past it:

| Sub-score | Based on | Weight |
|---|---|---|
| EMG | RMS vs baseline (60%) + firing time vs baseline (40%) | 45% |
| Acceleration | Average acceleration magnitude | 20% |
| Gyroscope | Average rotation magnitude | 20% |
| Temperature | Rise above baseline temperature | 15% |

**Total risk** = weighted sum, clamped to 0–100 → **LOW** (< 30), **MODERATE** (30–59), **HIGH** (≥ 60).

## Project layout

```
compression-sleeve/
├── firmware/
│   ├── sleeve_sensors/
│   │   └── sleeve_sensors.ino      # ESP32 firmware: reads EMG, IMU and temperature, streams JSON
│   └── experiments/
│       ├── emg_smoothing_v1.ino    # moving-average EMG smoothing test
│       └── emg_smoothing_v2.ino    # larger smoothing buffer (64 samples)
└── python/
    ├── risk_monitor.py             # main program: reads the ESP32, calibrates, monitors, scores
    ├── risk_monitor_simulated.py   # same pipeline on simulated data, no hardware needed
    └── experiments/
        └── risk_monitor_v2.py      # alternate version with reworked muscle-firing detection
```

## Run it

```bash
pip install numpy pandas pyserial
```

1. Open `firmware/sleeve_sensors/sleeve_sensors.ino` in the Arduino IDE, install the `Adafruit TMP117` and `MPU6050` libraries, and flash it to the ESP32.
2. Set `ESP32_PORT` at the top of `python/risk_monitor.py` (for example `COM11` on Windows or `/dev/ttyUSB0` on Linux).
3. Put on the sleeve, stay relaxed for calibration, then run:
   ```bash
   python python/risk_monitor.py
   ```
   Press `Ctrl+C` to end the session and print the risk report.

No hardware? Run `python python/risk_monitor_simulated.py`.

## Example output

The report printed at the end of a session (illustrative numbers):

```
EMG (RMS + Firing) Risk: 42.7
Temp Risk: 12.5
Accel Risk: 18.0
Gyro Risk: 6.4
TOTAL RISK SCORE: 27.4
RISK LEVEL: LOW
```

## Next steps

- Validate the score weights and thresholds against labelled fatigue sessions
- Move scoring onto the ESP32 and send alerts to a phone over Bluetooth
- A companion app showing risk trends over a training week

## Team

Built by [@Mote-24](https://github.com/Mote-24) and [@28neelmehta](https://github.com/28neelmehta) for the Conrad Challenge.

> Prototype for research and competition purposes. Not a medical device.
