import os
import logging
import numpy as np

try:
    from sklearn.neural_network import MLPClassifier
    import joblib
    SKLEARN_OK = True
except Exception as e:
    MLPClassifier = None
    joblib = None
    SKLEARN_OK = False
    logging.warning(f"[NN_REFUERZO] scikit-learn no disponible. Motivo: {e}")

# Path donde se guarda/carga el modelo
MODEL_PATH = os.path.join("models", "nn_refuerzo.joblib")

_model = None
_feature_names = None


def cargar_modelo():
    """Carga el modelo si existe."""
    global _model, _feature_names
    if not SKLEARN_OK:
        return False
    if not os.path.exists(MODEL_PATH):
        return False
    try:
        data = joblib.load(MODEL_PATH)
        _model = data["model"]
        _feature_names = data["features"]
        logging.info("[NN_REFUERZO] Modelo cargado correctamente.")
        return True
    except Exception as e:
        logging.warning(f"[NN_REFUERZO] No se pudo cargar el modelo: {e}")
        return False


def guardar_modelo(model, features):
    """Guarda un modelo entrenado."""
    if not SKLEARN_OK:
        return
    try:
        joblib.dump({"model": model, "features": features}, MODEL_PATH)
        logging.info("[NN_REFUERZO] Modelo guardado en disco.")
    except Exception as e:
        logging.error(f"[NN_REFUERZO] Error al guardar modelo: {e}")


def entrenar_modelo(features_list, resultados):
    """
    Entrena el modelo desde cero con una lista de features y resultados.
    - features_list: [ {f1: v1, f2: v2, ...}, {...}, ... ]
    - resultados: lista de 0/1
    """
    global _model, _feature_names
    if not SKLEARN_OK or not features_list or not resultados:
        return False

    # Tomamos todas las keys de los features
    _feature_names = list(features_list[0].keys())
    X = np.array([[f.get(k, 0.0) for k in _feature_names] for f in features_list], dtype=np.float32)
    y = np.array(resultados, dtype=int)

    # Modelo MLP liviano
    model = MLPClassifier(hidden_layer_sizes=(32,), max_iter=500, random_state=42)
    model.fit(X, y)

    _model = model
    guardar_modelo(model, _feature_names)
    return True


def predecir(features: dict) -> float:
    """Devuelve probabilidad [0-1] usando el modelo entrenado."""
    if not SKLEARN_OK or _model is None or _feature_names is None:
        return 0.5
    try:
        x = np.array([[features.get(k, 0.0) for k in _feature_names]], dtype=np.float32)
        prob = _model.predict_proba(x)[0, 1]
        return float(round(prob, 4))
    except Exception as e:
        logging.warning(f"[NN_REFUERZO] Error al predecir: {e}")
        return 0.5


# Carga automática al importar
cargar_modelo()
