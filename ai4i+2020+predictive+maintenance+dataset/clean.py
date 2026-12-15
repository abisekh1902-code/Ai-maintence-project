import pandas as pd
import sqlite3

df = pd.read_csv("ai4i2020.csv")
df = df.drop(columns=["UDI"])

print(df.head())
print("\nMissing values:\n", df.isnull().sum())
print("\nDuplicates:", df.duplicated().sum())
df.columns = [
    col.strip()
    .lower()
    .replace(" ", "_")
    .replace("[", "")
    .replace("]", "")
    for col in df.columns
]
print("\nClean Columns:\n", df.columns.tolist())
df.to_csv("ai4i2020_cleaned.csv", index=False)
print("\nSaved ai4i2020_cleaned.csv successfully!")
conn = sqlite3.connect("maintenance.db")
df.to_sql("machine_data", conn, if_exists="replace", index=False)

query = """
SELECT type, COUNT(*) AS total_rows, SUM(machine_failure) AS total_failures
FROM machine_data
GROUP BY type;
"""
print(pd.read_sql_query(query, conn))
conn.close()
conn = sqlite3.connect("maintenance.db")
query = """
SELECT type, COUNT(*) AS total_rows, SUM(machine_failure) AS total_failures
FROM machine_data
GROUP BY type;
"""
print(pd.read_sql_query(query, conn))
conn.close()
conn = sqlite3.connect("maintenance.db")
failure_query = """
SELECT
    SUM(twf) AS tool_wear_failures,
    SUM(hdf) AS heat_dissipation_failures,
    SUM(pwf) AS power_failures,
    SUM(osf) AS overstrain_failures,
    SUM(rnf) AS random_failures
FROM machine_data;
"""
print("\nFailure breakdown:\n", pd.read_sql_query(failure_query, conn))
conn.close()
conn = sqlite3.connect("maintenance.db")
target_query = """
SELECT machine_failure, COUNT(*) AS count
FROM machine_data
GROUP BY machine_failure;
"""
print("\nTarget distribution:\n", pd.read_sql_query(target_query, conn))
conn.close()
conn = sqlite3.connect("maintenance.db")
sensor_query = """
SELECT
    machine_failure,
    ROUND(AVG(air_temperature_k), 2) AS avg_air_temp_k,
    ROUND(AVG(process_temperature_k), 2) AS avg_proc_temp_k,
    ROUND(AVG(rotational_speed_rpm), 1) AS avg_rpm,
    ROUND(AVG(torque_nm), 2) AS avg_torque_nm,
    ROUND(AVG(tool_wear_min), 1) AS avg_tool_wear_min
FROM machine_data
GROUP BY machine_failure;
"""
print("\nSensor averages by failure:\n", pd.read_sql_query(sensor_query, conn))
conn.close()
conn = sqlite3.connect("maintenance.db")
sensor_query = """
SELECT
    machine_failure,
    ROUND(AVG(air_temperature_k), 2) AS avg_air_temp_k,
    ROUND(AVG(process_temperature_k), 2) AS avg_proc_temp_k,
    ROUND(AVG(rotational_speed_rpm), 1) AS avg_rpm,
    ROUND(AVG(torque_nm), 2) AS avg_torque_nm,
    ROUND(AVG(tool_wear_min), 1) AS avg_tool_wear_min
FROM machine_data
GROUP BY machine_failure;
"""
print("\nSensor averages by failure:\n", pd.read_sql_query(sensor_query, conn))
conn.close()