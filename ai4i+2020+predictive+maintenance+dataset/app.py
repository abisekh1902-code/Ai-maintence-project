import sqlite3
from datetime import datetime
from flask import Flask, render_template, request
import joblib
import pandas as pd

app = Flask(__name__)
model = joblib.load("rf_model.joblib")
DB_PATH = "maintenance.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prediction_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checked_at TEXT NOT NULL,
            operator_name TEXT NOT NULL,
            machine_type TEXT NOT NULL,
            air_temperature_k REAL NOT NULL,
            process_temperature_k REAL NOT NULL,
            rotational_speed_rpm REAL NOT NULL,
            torque_nm REAL NOT NULL,
            tool_wear_min REAL NOT NULL,
            predicted_failure INTEGER NOT NULL,
            failure_probability REAL NOT NULL,
            alert_status TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_log(row):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO prediction_logs (
            checked_at, operator_name, machine_type,
            air_temperature_k, process_temperature_k,
            rotational_speed_rpm, torque_nm, tool_wear_min,
            predicted_failure, failure_probability, alert_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, row)
    conn.commit()
    conn.close()


def get_recent_logs(limit=10):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, checked_at, operator_name, machine_type,
               torque_nm, tool_wear_min, predicted_failure,
               failure_probability, alert_status
        FROM prediction_logs
        ORDER BY id DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return rows


init_db()


@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    if request.method == "POST":
        user_name = request.form.get("user_name", "Operator").strip() or "Operator"
        machine_type = request.form.get("machine_type", "L")
        air_temp = float(request.form["air_temp"])
        process_temp = float(request.form["process_temp"])
        rpm = float(request.form["rpm"])
        torque = float(request.form["torque"])
        tool_wear = float(request.form["tool_wear"])

        sample = pd.DataFrame([{
            "air_temperature_k": air_temp,
            "process_temperature_k": process_temp,
            "rotational_speed_rpm": rpm,
            "torque_nm": torque,
            "tool_wear_min": tool_wear,
            "type_H": 1 if machine_type == "H" else 0,
            "type_L": 1 if machine_type == "L" else 0,
            "type_M": 1 if machine_type == "M" else 0,
        }])

        pred = int(model.predict(sample)[0])
        prob = float(model.predict_proba(sample)[0][1])
        alert = (
            "Alert: Failure probability is 2% or higher!"
            if prob >= 0.02
            else "Status: Safe (failure probability below 2%)"
        )
        checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        save_log((
            checked_at, user_name, machine_type,
            air_temp, process_temp, rpm, torque, tool_wear,
            pred, prob, alert
        ))

        result = {
            "user_name": user_name,
            "pred": pred,
            "prob_pct": f"{prob:.2%}",
            "alert": alert,
        }

    history = [
        {
            "id": r[0],
            "checked_at": r[1],
            "operator_name": r[2],
            "machine_type": r[3],
            "torque": r[4],
            "tool_wear": r[5],
            "pred": r[6],
            "prob_pct": f"{r[7]:.2%}",
            "alert": r[8],
        }
        for r in get_recent_logs(10)
    ]

    return render_template("index.html", result=result, history=history)


if __name__ == "__main__":
    app.run(debug=True)