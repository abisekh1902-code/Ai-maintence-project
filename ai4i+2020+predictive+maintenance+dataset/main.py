from auth import create_access_token, decode_access_token, hash_password, verify_password
from database import Base, engine, get_db
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import models
from predict import run_prediction
from pydantic import BaseModel
from sqlalchemy.orm import Session

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Predictive Maintenance API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


class RegisterRequest(BaseModel):
  email: str
  password: str


class PredictRequest(BaseModel):
  air_temperature_k: float
  process_temperature_k: float
  rotational_speed_rpm: float
  torque_nm: float
  tool_wear_min: float
  type_H: int = 0
  type_L: int = 1
  type_M: int = 0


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
  user = (
      db.query(models.User).filter(models.User.email == form_data.username).first()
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
  result = run_prediction(payload.model_dump())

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

  return {
      "user": current_email,
      "log_id": log_entry.id,
      "prediction": result,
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