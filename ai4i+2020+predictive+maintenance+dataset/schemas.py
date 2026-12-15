from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
  email: str
  password: str
  role: Optional[str] = "OPERATOR"


class UserResponse(BaseModel):
  id: int
  email: str
  role: str
  model_config = ConfigDict(from_attributes=True)


class MachineCreate(BaseModel):
  name: str
  location: Optional[str] = None
  status: Optional[str] = "ACTIVE"


class MachineResponse(BaseModel):
  id: int
  name: str
  location: Optional[str]
  status: str
  model_config = ConfigDict(from_attributes=True)


class SensorReadingCreate(BaseModel):
  machine_id: int
  air_temperature: Optional[float] = None
  process_temperature: Optional[float] = None
  rotational_speed: Optional[float] = None
  torque: Optional[float] = None
  tool_wear: Optional[float] = None


class SensorReadingResponse(BaseModel):
  id: int
  machine_id: int
  air_temperature: Optional[float]
  process_temperature: Optional[float]
  rotational_speed: Optional[float]
  torque: Optional[float]
  tool_wear: Optional[float]
  recorded_at: datetime
  model_config = ConfigDict(from_attributes=True)