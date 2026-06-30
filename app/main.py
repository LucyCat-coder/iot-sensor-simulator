import os, sys, time, random, logging, json, threading
from datetime import datetime
from fastapi import FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from .database import SessionLocal, engine, Base
from .models import SensorReading
from .generator import SENSORS, generate_value, save_reading, current_values
from sqlalchemy import func
from dotenv import load_dotenv
from .metrics import sensor_value, sensor_anomalies, sensor_last_update
load_dotenv()

class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_data = {"timestamp": datetime.utcnow().isoformat()+"Z", "level": record.levelname, "module": record.module, "message": record.getMessage()}
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_data)

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))
if logger.hasHandlers(): logger.handlers.clear()
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(JSONFormatter())
logger.addHandler(console_handler)
log_file = os.getenv("LOG_FILE")
if log_file:
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir): os.makedirs(log_dir, exist_ok=True)
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(JSONFormatter())
    logger.addHandler(file_handler)
app_logger = logging.getLogger(__name__)

UPDATE_INTERVAL = int(os.getenv("UPDATE_INTERVAL", "3"))
ANOMALY_RATE = float(os.getenv("ANOMALY_RATE", "0.05"))

app = FastAPI(title="IoT Sensor Simulator", version="1.0.0")
Instrumentator().instrument(app).expose(app)
Base.metadata.create_all(bind=engine)

@app.get("/")
async def root():
    return {"message": "IoT Sensor Simulator. See /docs for API, /metrics for Prometheus."}

@app.get("/sensors")
async def get_all_sensors():
    return current_values

@app.get("/sensors/{name}")
async def get_sensor(name: str):
    if name not in SENSORS: raise HTTPException(404, "Sensor not found")
    return {"sensor": name, "value": current_values.get(name, 0.0), "unit": SENSORS[name]["unit"]}

@app.get("/sensors/history/{name}")
async def get_history(name: str, limit: int = 100):
    if name not in SENSORS: raise HTTPException(404, "Sensor not found")
    db = SessionLocal()
    readings = db.query(SensorReading).filter(SensorReading.sensor_name == name).order_by(SensorReading.created_at.desc()).limit(limit).all()
    db.close()
    return [{"timestamp": r.created_at.isoformat(), "value": r.value, "unit": r.unit, "anomaly": r.is_anomaly} for r in readings]

@app.post("/sensors/anomaly")
async def trigger_anomaly(name: str):
    if name not in SENSORS: raise HTTPException(404, "Sensor not found")
    value, is_anomaly = generate_value(name, force_anomaly=True)
    save_reading(name, value, is_anomaly)
    sensor_value.labels(sensor=name).set(value)
    if is_anomaly: sensor_anomalies.labels(sensor=name).inc()
    app_logger.warning(f"Manual anomaly triggered on {name}: {value} {SENSORS[name]['unit']}")
    return {"sensor": name, "value": value, "anomaly": is_anomaly}

@app.get("/sensors/stats")
async def get_stats():
    db = SessionLocal()
    total = db.query(SensorReading).count()
    anomalies = db.query(SensorReading).filter(SensorReading.is_anomaly == 1).count()
    last_update = db.query(func.max(SensorReading.created_at)).scalar()
    db.close()
    return {"total_readings": total, "total_anomalies": anomalies, "last_update": last_update.isoformat() if last_update else None, "active_sensors": list(SENSORS.keys())}

def sensor_worker():
    while True:
        try:
            for name in SENSORS:
                value, is_anomaly = generate_value(name)
                save_reading(name, value, is_anomaly)
                sensor_value.labels(sensor=name).set(value)
                sensor_last_update.labels(sensor=name).set(time.time())
                if is_anomaly:
                    sensor_anomalies.labels(sensor=name).inc()
                    app_logger.warning(f"Anomaly detected on {name}: {value} {SENSORS[name]['unit']}")
                else:
                    app_logger.debug(f"Sensor {name}: {value} {SENSORS[name]['unit']}")
            time.sleep(UPDATE_INTERVAL)
        except Exception as e:
            app_logger.error(f"Generator error: {e}", exc_info=True)
            time.sleep(UPDATE_INTERVAL)

if os.getenv("ENABLE_SENSOR_GENERATOR", "true").lower() == "true":
    thread = threading.Thread(target=sensor_worker, daemon=True)
    thread.start()
    app_logger.info(f"Sensor generator started, update interval: {UPDATE_INTERVAL}s")
