from datetime import datetime
from database import Base
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from datetime import datetime
from sqlalchemy import Column, DateTime, Float, Integer, String

class User(Base):
  __tablename__ = "users"

  id = Column(Integer, primary_key=True, index=True)
  email = Column(String, unique=True, index=True, nullable=False)
  hashed_password = Column(String, nullable=False)
  role = Column(String, default="OPERATOR")


class Machine(Base):
  __tablename__ = "machines"

  id = Column(Integer, primary_key=True, index=True)
  name = Column(String, index=True, nullable=False)
  location = Column(String, nullable=True)
  status = Column(String, default="ACTIVE")

  readings = relationship("SensorReading", back_populates="machine")
  maintenance_logs = relationship("MaintenanceRecord", back_populates="machine")


class SensorReading(Base):
  __tablename__ = "sensor_readings"

  id = Column(Integer, primary_key=True, index=True)
  machine_id = Column(Integer, ForeignKey("machines.id"), nullable=False)
  air_temperature = Column(Float, nullable=True)
  process_temperature = Column(Float, nullable=True)
  rotational_speed = Column(Float, nullable=True)
  torque = Column(Float, nullable=True)
  tool_wear = Column(Float, nullable=True)
  recorded_at = Column(DateTime, default=datetime.utcnow)

  machine = relationship("Machine", back_populates="readings")


class MaintenanceRecord(Base):
  __tablename__ = "maintenance_records"

  id = Column(Integer, primary_key=True, index=True)
  machine_id = Column(Integer, ForeignKey("machines.id"), nullable=False)
  maintenance_type = Column(String, default="PREVENTIVE")
  notes = Column(String, nullable=True)
  performed_at = Column(DateTime, default=datetime.utcnow)

  machine = relationship("Machine", back_populates="maintenance_logs")
class PredictionLog(Base):
  __tablename__ = "prediction_logs"

  id = Column(Integer, primary_key=True, index=True)
  user_email = Column(String, index=True, nullable=False)
  air_temperature_k = Column(Float, nullable=False)
  process_temperature_k = Column(Float, nullable=False)
  rotational_speed_rpm = Column(Float, nullable=False)
  torque_nm = Column(Float, nullable=False)
  tool_wear_min = Column(Float, nullable=False)
  type_H = Column(Integer, nullable=False)
  type_L = Column(Integer, nullable=False)
  type_M = Column(Integer, nullable=False)
  predicted_failure = Column(Integer, nullable=False)
  failure_probability = Column(Float, nullable=False)
  alert = Column(String, nullable=False)
  created_at = Column(DateTime, default=datetime.utcnow)