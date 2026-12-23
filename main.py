import logging
import os
import time
import uuid

from auth import create_access_token, decode_access_token, hash_password, verify_password
from database import Base, engine, get_db
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import models
from predict import run_prediction
from pydantic import BaseModel, Field, field_validator
from rag import retrieve_guidance
from sqlalchemy.orm import Session

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("ai_maintenance_api")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Predictive Maintenance API")

allowed_origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = (
    ["*"]
    if allowed_origins_raw.strip() == "*"
    else [o.strip() for o in allowed_origins_raw.split(",") if o.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allowed_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


class RegisterRequest(BaseModel):
  email: str = Field(..., min_length=5, max_length=255)
  password: str = Field(..., min_length=8, max_length=128)

  @field_validator("email")
  @classmethod
  def normalize_email(cls, v: str) -> str:
    cleaned = v.strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
      raise ValueError("Invalid email format")
    return cleaned


class PredictRequest(BaseModel):
  air_temperature_k: float = Field(..., ge=200.0, le=500.0)
  process_temperature_k: float = Field(..., ge=200.0, le=600.0)
  rotational_speed_rpm: float = Field(..., ge=0.0, le=10000.0)
  torque_nm: float = Field(..., ge=0.0, le=500.0)
  tool_wear_min: float = Field(..., ge=0.0, le=2000.0)
  type_H: int = Field(default=0, ge=0, le=1)
  type_L: int = Field(default=1, ge=0, le=1)
  type_M: int = Field(default=0, ge=0, le=1)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
  request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
  start = time.perf_counter()

  try:
    response = await call_next(request)
  except Exception:
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.exception(
        "request_id=%s method=%s path=%s status=500 duration_ms=%s",
        request_id,
        request.method,
        request.url.path,
        duration_ms,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error", "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )

  duration_ms = round((time.perf_counter() - start) * 1000, 2)
  response.headers["X-Request-ID"] = request_id
  response.headers["X-Process-Time-Ms"] = str(duration_ms)
  logger.info(
      "request_id=%s method=%s path=%s status=%s duration_ms=%s",
      request_id,
      request.method,
      request.url.path,
      response.status_code,
      duration_ms,
  )
  return response


def get_current_user_email(token: str = Depends(oauth2_scheme)) -> str:
  payload = decode_access_token(token)
  email = payload.get("sub") if payload else None
  if not email:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
  return email


@app.get("/health")
def health_check():
  return {"status": "ok"}


@app.get("/")
def serve_ui():
  return FileResponse("templates/index.html")


@app.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
  existing = db.query(models.User).filter(models.User.email == req.email).first()
  if existing:
    raise HTTPException(status_code=400, detail="Email already registered")
  user = models.User(
      email=req.email,
      hashed_password=hash_password(req.password),
  )
  db.add(user)
  db.commit()
  db.refresh(user)
  return {"message": "User registered successfully", "email": user.email}


@app.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
  normalized_username = form_data.username.strip().lower()
  user = (
      db.query(models.User)
      .filter(models.User.email == normalized_username)
      .first()
  )
  if not user or not verify_password(form_data.password, user.hashed_password):
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )
  access_token = create_access_token(data={"sub": user.email})
  return {"access_token": access_token, "token_type": "bearer"}


@app.get("/me")
def me(current_email: str = Depends(get_current_user_email)):
  return {"email": current_email}


@app.post("/predict")
def predict(
    payload: PredictRequest,
    current_email: str = Depends(get_current_user_email),
    db: Session = Depends(get_db),
):
  t0 = time.perf_counter()
  payload_dict = payload.model_dump()
  result = run_prediction(payload_dict)
  inference_ms = round((time.perf_counter() - t0) * 1000, 2)

  try:
    guidance = retrieve_guidance(payload_dict, result)
  except Exception:
    logger.exception("rag_guidance_failed user=%s", current_email)
    guidance = {
        "summary": "RAG guidance unavailable; review SOP documents manually.",
        "risk_factors": [],
        "recommended_actions": [],
        "sources": [],
    }

  log_entry = models.PredictionLog(
      user_email=current_email,
      air_temperature_k=payload.air_temperature_k,
      process_temperature_k=payload.process_temperature_k,
      rotational_speed_rpm=payload.rotational_speed_rpm,
      torque_nm=payload.torque_nm,
      tool_wear_min=payload.tool_wear_min,
      type_H=payload.type_H,
      type_L=payload.type_L,
      type_M=payload.type_M,
      predicted_failure=int(result["predicted_failure"]),
      failure_probability=float(result["failure_probability"]),
      alert=str(result["alert"]),
  )
  db.add(log_entry)
  db.commit()
  db.refresh(log_entry)

  logger.info(
      "prediction_completed user=%s log_id=%s inference_ms=%s"
      " predicted_failure=%s",
      current_email,
      log_entry.id,
      inference_ms,
      log_entry.predicted_failure,
  )

  return {
      "user": current_email,
      "log_id": log_entry.id,
      "inference_ms": inference_ms,
      "prediction": result,
      "guidance": guidance,
  }


@app.post("/explain")
def explain_prediction(
    payload: PredictRequest,
    current_email: str = Depends(get_current_user_email),
):
  payload_dict = payload.model_dump()
  result = run_prediction(payload_dict)
  guidance = retrieve_guidance(payload_dict, result)
  return {
      "user": current_email,
      "prediction": result,
      "guidance": guidance,
  }


@app.get("/predictions")
def get_predictions(
    current_email: str = Depends(get_current_user_email),
    db: Session = Depends(get_db),
):
  logs = (
      db.query(models.PredictionLog)
      .filter(models.PredictionLog.user_email == current_email)
      .order_by(models.PredictionLog.id.desc())
      .all()
  )
  return {"count": len(logs), "logs": logs}