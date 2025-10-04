import pandas as pd
import joblib
import os
import logging
from sklearn.metrics import classification_report, confusion_matrix

MODELO_PATH = "models/xgb_model.pkl"
HISTORIAL_PATH = "data/historial_operaciones.csv"

def valida_modelo():
    if not os.path.exists(MODELO_PATH):
        print("❌ No existe el modelo entrenado. Corre el bot primero para generarlo.")
        return
    if not os.path.exists(HISTORIAL_PATH):
        print("❌ No existe historial. Corre el bot primero para generarlo.")
        return
    df = pd.read_csv(HISTORIAL_PATH)
    if "resultado" not in df.columns:
        print("❌ Historial sin columna 'resultado'.")
        return
    X = df.drop(columns=["resultado"])
    y = df["resultado"]
    modelo = joblib.load(MODELO_PATH)
    y_pred = modelo.predict(X)
    print("=== Reporte de clasificación del modelo actual ===")
    print(classification_report(y, y_pred))
    print("=== Matriz de confusión ===")
    print(confusion_matrix(y, y_pred))
    print(f"=== Features usados ===\n{list(X.columns)}")
    # Muestra ejemplos
    print("\n=== Ejemplo de primeras predicciones ===")
    for i, fila in enumerate(X.head(5).to_dict(orient="records")):
        prob = modelo.predict_proba([list(fila.values())])[0][1]
        print(f"Fila {i+1}: Probabilidad de subir: {prob:.3f} | Real: {y.iloc[i]}")

if __name__ == "__main__":
    valida_modelo()
