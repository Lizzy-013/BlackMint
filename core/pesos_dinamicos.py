import os, json, time, logging
import math
import logging


STATE_FILE = os.path.join("data", "pesos_state.json")
os.makedirs("data", exist_ok=True)

# Pesos iniciales (ML = 60%, patrones = 20%, estadística = 20%)
_pesos = {"ml": 0.6, "patrones": 0.2, "stats": 0.2}
_last_update = 0

def _cargar_pesos():
    global _pesos
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
                if all(k in data for k in ("ml", "patrones", "stats")):
                    _pesos = data
    except Exception as e:
        logging.warning(f"[Pesos] No se pudieron cargar pesos: {e}")

def _guardar_pesos():
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(_pesos, f)
    except Exception as e:
        logging.error(f"[Pesos] No se pudieron guardar pesos: {e}")

def actualizar_pesos(resultados: dict):
    """
    resultados = {"ml": True/False, "patrones": True/False, "stats": True/False}
    Ajusta los pesos en función del desempeño.
    """
    global _pesos, _last_update
    for clave, exito in resultados.items():
        if clave not in _pesos:
            continue
        if exito:
            _pesos[clave] = min(0.8, _pesos[clave] + 0.02)  # recompensa
        else:
            _pesos[clave] = max(0.05, _pesos[clave] - 0.02)  # castigo

    # normalizar a 1.0
    total = sum(_pesos.values())
    for k in _pesos:
        _pesos[k] /= total

    _last_update = time.time()
    _guardar_pesos()

def obtener_pesos():
    _cargar_pesos()
    return _pesos


def combinar_probabilidades(prob_ml: float, prob_patrones: float, prob_stats: float) -> float:
    """
    Combina probabilidades de múltiples fuentes usando una media ponderada 
    en el espacio log-odds (logit) para mayor precisión estadística.
    """
    _cargar_pesos()
    pesos = obtener_pesos()
    epsilon = 1e-9  # Previene errores matemáticos con 0 o 1

    def _logit(p):
        p = max(epsilon, min(1 - epsilon, p))
        return math.log(p / (1 - p))

    def _sigmoid(x):
        if x >= 0:
            z = math.exp(-x)
            return 1 / (1 + z)
        else:
            z = math.exp(x)
            return z / (1 + z)

    try:
        # Convertir cada probabilidad a log-odds
        logit_ml = _logit(prob_ml)
        logit_patrones = _logit(prob_patrones)
        logit_stats = _logit(prob_stats)

        # Calcular el promedio ponderado de los log-odds
        logit_combinado = (
            logit_ml * pesos["ml"] +
            logit_patrones * pesos["patrones"] +
            logit_stats * pesos["stats"]
        )

        # Convertir de vuelta a probabilidad
        prob_final = _sigmoid(logit_combinado)
        return round(max(0.0, min(1.0, prob_final)), 4)

    except (ValueError, OverflowError) as e:
        logging.error(f"Error en combinar_probabilidades: {e}. Usando promedio simple como fallback.")
        # Fallback al método original si algo sale mal
        prob_fallback = (
            prob_ml * pesos["ml"] +
            prob_patrones * pesos["patrones"] +
            prob_stats * pesos["stats"]
        )
        return round(max(0.0, min(1.0, prob_fallback)), 4)
