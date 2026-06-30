from sqlalchemy import Column, Integer, String, Float, DateTime
from datetime import datetime
from .database import Base

class SensorReading(Base):
    __tablename__ = "sensor_readings"
    id = Column(Integer, primary_key=True, index=True)
    sensor_name = Column(String, index=True)
    value = Column(Float)
    unit = Column(String)
    is_anomaly = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
