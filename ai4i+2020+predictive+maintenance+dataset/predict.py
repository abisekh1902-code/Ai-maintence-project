import joblib
import pandas as pd

model = joblib.load("rf_model.joblib")

sample_machine = pd.DataFrame([{
    "air_temperature_k": 302.5,
    "process_temperature_k": 310.2,
    "rotational_speed_rpm": 1350,
    "torque_nm": 58.4,
    "tool_wear_min": 210,
    "type_H": 0,
    "type_L": 1,
    "type_M": 0,
}])

pred = model.predict(sample_machine)[0]
prob = model.predict_proba(sample_machine)[0][1]

print("Predicted failure (0=No, 1=Yes):", pred)
print(f"Failure probability: {prob:.2%}")
if prob >= 0.02:
  print("Alert: Failure probability is 2% or higher!")
else:
  print("Status: Safe (failure probability below 2%)")


def run_prediction(data: dict) -> dict:
  df = pd.DataFrame([data])
  pred_val = int(model.predict(df)[0])
  prob_val = float(model.predict_proba(df)[0][1])
  alert = (
      "Alert: Failure probability is 2% or higher!"
      if prob_val >= 0.02
      else "Status: Safe (failure probability below 2%)"
  )
  return {
      "predicted_failure": pred_val,
      "failure_probability": round(prob_val, 4),
      "failure_probability_percent": f"{prob_val:.2%}",
      "alert": alert,
  }