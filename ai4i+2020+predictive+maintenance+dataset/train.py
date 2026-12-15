import sqlite3
import pandas as pd
from sklearn.model_selection import train_test_split

conn = sqlite3.connect("maintenance.db")
df = pd.read_sql_query("SELECT * FROM machine_data", conn)
conn.close()

X = df.drop(columns=["product_id", "machine_failure", "twf", "hdf", "pwf", "osf", "rnf"])
y = df["machine_failure"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print("Train shape:", X_train.shape, "Test shape:", X_test.shape)
print("Train failures:", y_train.sum(), "Test failures:", y_test.sum())
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report

X_train_enc = pd.get_dummies(X_train, columns=["type"], drop_first=False)
X_test_enc = pd.get_dummies(X_test, columns=["type"], drop_first=False)
X_test_enc = X_test_enc.reindex(columns=X_train_enc.columns, fill_value=0)

model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train_enc, y_train)

y_pred = model.predict(X_test_enc)
print("\nAccuracy:", accuracy_score(y_test, y_pred))
print("\nClassification Report:\n", classification_report(y_test, y_pred))
importances = pd.Series(model.feature_importances_, index=X_train_enc.columns).sort_values(ascending=False)
print("\nTop Feature Importances:\n", importances)
from sklearn.metrics import confusion_matrix

print("\nConfusion Matrix:\n", confusion_matrix(y_test, y_pred))
import joblib

joblib.dump(model, "rf_model.joblib")
print("\nModel saved to rf_model.joblib")
model = RandomForestClassifier(
    n_estimators=100,
    class_weight="balanced",
    random_state=42,
)