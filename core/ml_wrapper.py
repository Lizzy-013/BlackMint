# core/ml_wrapper.py
import os, json, time, threading, logging
from typing import Dict, List
import math
import logging # Asegúrate de que este import esté al inicio del archivo si no lo está

logger = logging.getLogger(__name__)

# --- Fallback clásico (tu pipeline actual) ---
try:
    from models.model_manager import predecir_machine_learning as _ml_clasico_async
except Exception as e:
    _ml_clasico_async = None
    logger.warning(f"[ML] No se pudo importar el modelo clásico: {e}")

# --- Refuerzo opcional (scikit-learn MLP ligero) ---
try:
    from models import nn_refuerzo as _nnr  # nuevo módulo, carga joblib si existe
    NNR_OK = True
except Exception as e:
    _nnr = None
    NNR_OK = False
    logger.warning(f"[ML] Refuerzo (nn_refuerzo) no disponible: {e}")

# Dependencias ligeras
try:
    import numpy as np
    NUMPY_OK = True
except Exception:
    np = None
    NUMPY_OK = False

try:
    import pandas as pd
    PANDAS_OK = True
except Exception:
    pd = None
    PANDAS_OK = False

try:
    from sklearn.preprocessing import StandardScaler
    SKLEARN_OK = True
except Exception:
    StandardScaler = None
    SKLEARN_OK = False

# Paths y parámetros
STATE_PATH  = os.path.join("data", "ml_state.json")
DATA_PATH   = os.path.join("data", "historial_operaciones.csv")  # Unificado con executor
os.makedirs("models", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Reentrenamiento
OPS_UMBRAL   = 200
HORAS_UMBRAL = 24
MIN_SAMPLES  = 150

def _peso_refuerzo() -> float:
    try:
        v = float(os.getenv("REFUERZO_WEIGHT", "0.30"))
        return max(0.0, min(0.9, v))
    except Exception:
        return 0.30

_training_flag = False
_lock = threading.Lock()

def _load_state():
    try:
        if os.path.exists(STATE_PATH):
            with open(STATE_PATH, "r") as f:
                return json.load(f)
    except Exception:
        pass
    return {"ops_since_train": 0, "last_train_ts": 0}

def _save_state(st):
    try:
        with open(STATE_PATH, "w") as f:
            json.dump(st, f)
    except Exception as e:
        logger.error(f"[ML] No se pudo guardar estado: {e}")

def _refuerzo_disponible() -> bool:
    if os.getenv("DISABLE_REFUERZO", "0") == "1":
        return False
    if not NNR_OK:
        return False
    try:
        return _nnr.cargar_modelo()
    except Exception:
        return False

def _features_a_float(features: Dict) -> Dict:
    out = {}
    for k, v in (features or {}).items():
        try:
            out[k] = float(0 if v is None else v)
        except Exception:
            out[k] = 0.0
    return out

def _combinar_probabilidades(p_clasico: float, p_refuerzo: float, w_ref: float) -> float:
    """
    Combina dos probabilidades (clásica y de refuerzo) usando una media ponderada 
    en el espacio log-odds (logit) para mayor precisión.
    """
    try:
        p_cl = float(p_clasico)
        p_rf = float(p_refuerzo)
        w = float(max(0.0, min(1.0, w_ref)))
        
        # ----------------------------------------------------
        # --> ESTA ES LA PARTE CRÍTICA CON 'epsilon'
        epsilon = 1e-9 # Un valor muy pequeño para evitar log(0) o divisiones por cero
        # ----------------------------------------------------

        def _logit(p):
            """Convierte probabilidad a log-odds."""
            # Se asegura de que p esté estrictamente entre epsilon y 1 - epsilon
            p = max(epsilon, min(1 - epsilon, p))
            return math.log(p / (1 - p))

        def _sigmoid(x):
            """Convierte log-odds de nuevo a probabilidad."""
            # Implementación robusta para evitar desbordamientos
            if x >= 0:
                return 1 / (1 + math.exp(-x))
            else:
                return math.exp(x) / (1 + math.exp(x))
        
        # Convertir probabilidades a log-odds
        logit_cl = _logit(p_cl)
        logit_rf = _logit(p_rf)

        # Promedio ponderado de los log-odds
        logit_combinado = (1.0 - w) * logit_cl + w * logit_rf
        
        # Convertir de vuelta a probabilidad
        prob_final = _sigmoid(logit_combinado)
        return round(max(0.0, min(1.0, prob_final)), 4)

    except (ValueError, OverflowError, TypeError) as e:
        logging.error(f"[ML Wrapper] Error en _combinar_probabilidades: {e}. Usando p_clasico como fallback.")
        # Fallback seguro que devuelve la probabilidad clásica si hay un error
        return round(max(0.0, min(1.0, float(p_clasico))), 4)

async def predecir_ml_unificado(features: Dict, client=None, asset=None) -> float:
    features = _features_a_float(features)

    base_prob = 0.5
    if _ml_clasico_async:
        try:
            base_prob = float(await _ml_clasico_async(features, client=client, asset=asset))
        except Exception as e:
            logger.warning(f"[ML] Fallback clásico falló: {e}")
            base_prob = 0.5

    if _refuerzo_disponible():
        try:
            p_ref = float(_nnr.predecir(features))
            return _combinar_probabilidades(base_prob, p_ref, _peso_refuerzo())
        except Exception as e:
            logger.warning(f"[ML] Refuerzo disponible pero falló predicción: {e}")
            return round(max(0.0, min(1.0, base_prob)), 4)

    return round(max(0.0, min(1.0, base_prob)), 4)

def registrar_operacion(features: Dict, resultado: int):
    if os.getenv("DISABLE_TRAIN", "0") == "1":
        return

    st = _load_state()
    st["ops_since_train"] = int(st.get("ops_since_train", 0)) + 1
    _save_state(st)

    th = threading.Thread(target=_maybe_train_refuerzo, daemon=True)
    th.start()

def _maybe_train_refuerzo():
    global _training_flag
    if not (NNR_OK and PANDAS_OK and SKLEARN_OK and NUMPY_OK):
        return
    if os.getenv("DISABLE_REFUERZO", "0") == "1":
        return

    if _training_flag:
        return
    with _lock:
        if _training_flag:
            return
        _training_flag = True

    try:
        st = _load_state()
        ops = int(st.get("ops_since_train", 0))
        last_ts = float(st.get("last_train_ts", 0))
        age_h = (time.time() - last_ts) / 3600.0 if last_ts > 0 else 999.0

        if not os.path.exists(DATA_PATH):
            return
        df = pd.read_csv(DATA_PATH)
        if df is None or df.empty:
            return

        if "target" in df.columns:
            y = df["target"].astype(int)
            X = df.drop(columns=["target"])
        elif "resultado" in df.columns:
            df = df[df["resultado"].isin([0, 1])].copy()
            y = df["resultado"].astype(int)
            X = df.drop(columns=["resultado"])
        else:
            logger.warning("[ML] No hay columna target/resultado para entrenar refuerzo.")
            return

        X = X.select_dtypes(include=["number"]).fillna(0.0)
        n_samples = int(len(y))
        if n_samples < MIN_SAMPLES:
            return

        if not (ops >= OPS_UMBRAL or age_h >= HORAS_UMBRAL):
            return

        try:
            corr_df = X.copy()
            corr_df["__y__"] = y.values
            corr = corr_df.corr(numeric_only=True)["__y__"].dropna()
            selected = [f for f, c in corr.items() if (f != "__y__" and abs(float(c)) >= 0.05)]
            if not selected:
                selected = list(X.columns)
            X = X[selected]
        except Exception as e:
            logger.warning(f"[ML] Error calculando correlación, se usan todas las columnas: {e}")

        try:
            feats_list: List[Dict] = [dict(zip(X.columns, map(float, row))) for row in X.to_numpy()]
            ok = _nnr.entrenar_modelo(feats_list, y.astype(int).tolist())
            if ok:
                st["ops_since_train"] = 0
                st["last_train_ts"] = time.time()
                _save_state(st)
                logger.info("[ML] Refuerzo entrenado y guardado (models/nn_refuerzo.joblib).")
        except Exception as e:
            logger.error(f"[ML] Error entrenando refuerzo: {e}")

    except Exception as e:
        logger.error(f"[ML] Error en _maybe_train_refuerzo: {e}")
    finally:
        _training_flag = False
