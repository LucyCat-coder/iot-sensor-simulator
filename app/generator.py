import random, math, os
from datetime import datetime
from .models import SensorReading
from .database import SessionLocal

SENSORS = {
    "temperature": {"unit": "°C", "base": 22.0, "amplitude": 5.0, "noise": 0.5, "anomaly_offset": 15.0},
    "humidity":    {"unit": "%",   "base": 55.0, "amplitude": 15.0, "noise": 2.0, "anomaly_offset": 30.0},
    "pressure":    {"unit": "hPa", "base": 1013.0, "amplitude": 10.0, "noise": 1.0, "anomaly_offset": -20.0},
    "co2":         {"unit": "ppm", "base": 450.0, "amplitude": 100.0, "noise": 20.0, "anomaly_offset": 800.0},
}
current_values = {name: 0.0 for name in SENSORS}

def generate_value(name, force_anomaly=False):
    config = SENSORS[name]
    hour = datetime.utcnow().hour + datetime.utcnow().minute / 60.0
    daily_cycle = math.sin((hour - 6) * math.pi / 12)
    value = config["base"] + config["amplitude"] * daily_cycle + random.uniform(-config["noise"], config["noise"])
    if force_anomaly or random.random() < float(os.getenv("ANOMALY_RATE", "0.05")):
        value += random.uniform(0.5, 1.0) * config["anomaly_offset"] * random.choice([-1, 1])
        is_anomaly = 1
    else:
        is_anomaly = 0
    if name == "temperature":
        value = max(-10, min(50, value))
    elif name == "humidity":
        value = max(0, min(100, value))
    elif name == "pressure":
        value = max(950, min(1060, value))
    elif name == "co2":
        value = max(300, min(5000, value))
    current_values[name] = value
    return round(value, 2), is_anomaly

def save_reading(name, value, is_anomaly):
    db = SessionLocal()
    reading = SensorReading(sensor_name=name, value=value, unit=SENSORS[name]["unit"], is_anomaly=is_anomaly)
    db.add(reading)
    db.commit()
    db.close()
