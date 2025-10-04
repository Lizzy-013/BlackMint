from models.model_manager import predecir_machine_learning
from models.stats_model import calcular_probabilidad_estadistica
from utils.indicators import obtener_indicadores_tecnicos, detectar_pivotes
from utils.sentiment import obtener_sentimiento
from utils.patterns import detectar_patrones_vela
from utils.fibonacci import calcular_fibonacci
from settings.config import obtener_configuracion
from core.adaptive_memory import score_señal, señales_similares

import pandas as pd
import time
import logging

config = obtener_configuracion()
DURACION_INI = int(config["parametros"]["duracion_maxima"])
PROB_MIN = float(config["parametros"]["probabilidad_minima"])

def forzar_duracion_valida(valor):
    """
    Redondea la duración sugerida al múltiplo válido más cercano (30, 60, 90, 120).
    """
    valores_validos = [30, 60, 90, 120]
    return min(valores_validos, key=lambda x: abs(x - valor))

from core.adaptive_memory import score_señal, señales_similares  # Agrega este import al inicio del archivo

async def analizar_mercado_y_decidir(client, asset, duracion_maxima=120):
    saldo_actual = await client.get_balance()
    if saldo_actual is None or saldo_actual <= 1:
        return {
            "asset": asset,
            "direction": None,
            "duracion": 0,
            "features": {},
            "probabilidad": 0,
            "nivel_sr": None,
            "tipo_sr": None,
            "esperar_nivel": False,
            "precio_objetivo": 0
        }

    indicadores = await obtener_indicadores_tecnicos(client, asset)
    sentimiento = await obtener_sentimiento(client, asset)
    patrones = await detectar_patrones_vela(client, asset)
    fibonacci = await calcular_fibonacci(client, asset)

    candles = await client.get_candles(asset=asset, period=60, end_from_time=int(time.time()), offset=300)
    df_recent = pd.DataFrame(candles)
    pivotes = detectar_pivotes(df_recent, ventana=5)
    tipo_mercado = detectar_regimen_mercado(df_recent)
    precio_actual = df_recent["close"].iloc[-1]
    nivel_sr = tipo_sr = None

    direction = decidir_direccion(sentimiento, patrones, indicadores, tipo_mercado)
    fluct_direccion = detectar_fluctuacion_extrema_y_reversion(df_recent)
    if fluct_direccion:
        direction = fluct_direccion

    if direction == "call" and pivotes["support"]:
        nivel_sr = max([p for p in pivotes["support"] if p < precio_actual], default=None)
        tipo_sr = "support"
    elif direction == "put" and pivotes["resistance"]:
        nivel_sr = min([p for p in pivotes["resistance"] if p > precio_actual], default=None)
        tipo_sr = "resistance"

    features_raw = {
        **indicadores,
        "sentimiento_buy": sentimiento.get("buy", 50),
        "sentimiento_sell": sentimiento.get("sell", 50),
        **patrones,
        **fibonacci
    }

    # Seguridad: reemplaza None con 0
    features = {k: (0 if v is None else v) for k, v in features_raw.items()}

    # -------- BLOQUE MEJORADO --------
    from core.pesos_dinamicos import combinar_probabilidades
    from core.ml_wrapper import predecir_ml_unificado  # agregar al inicio si no está

    # 🔹 Probabilidades base
    prob_ml = await predecir_ml_unificado(features, client=client, asset=asset) or 0.5
    prob_stats = calcular_probabilidad_estadistica(features) or 0.5
    prob_patrones = calcular_probabilidad_patrones(patrones, sentimiento, indicadores) or 0.5

    # 🔹 Consenso inicial (más robusto)
    prob_combinada = (
        0.5 * prob_ml +
        0.3 * prob_patrones +
        0.2 * prob_stats
    )

    # 🔹 Ajustes por confluencia y condiciones extremas
    confluencia_score = await evaluar_confluencia_1_a_5_min(client, asset)
    if confluencia_score >= 3:
        prob_combinada += 0.05
    if indicadores.get("rsi", 50) < 25 or indicadores.get("rsi", 50) > 75:
        prob_combinada += 0.05
    if patrones.get("engulfing") == 1 and sentimiento.get("buy", 50) > 60:
        prob_combinada += 0.05

    # 🔹 Penalización si hay señales dudosas
    if prob_stats < 0.45 and prob_ml < 0.55:
        prob_combinada -= 0.1
    if prob_patrones < 0.4:
        prob_combinada -= 0.05

    # 🔹 Normalizar
    prob_combinada = min(max(prob_combinada, 0), 1)
    # -------- FIN BLOQUE MEJORADO --------

    # --- Lógica inteligente para determinar duración ---
    volatilidad = indicadores.get("bb_volatilidad", 0)
    rsi = indicadores.get("rsi", 50)
    macd = indicadores.get("macd_histogram", 0)

    duracion_sugerida = 60
    if confluencia_score >= 4 and abs(macd) > 0.1:
        duracion_sugerida = 120
    elif confluencia_score >= 2:
        duracion_sugerida = 90
    elif volatilidad < 0.0003 or 45 <= rsi <= 55:
        duracion_sugerida = 30
    elif rsi < 30 or rsi > 70:
        duracion_sugerida = 30
    elif patrones.get("engulfing", 0) == 1:
        duracion_sugerida = 90

    duracion_elegida = forzar_duracion_valida(duracion_sugerida)

    decision = {
        "asset": asset,
        "direction": direction,
        "duracion": duracion_elegida,
        "features": features,
        "probabilidad": prob_combinada,
        "nivel_sr": nivel_sr,
        "tipo_sr": tipo_sr,
        "esperar_nivel": bool(nivel_sr),
        "precio_objetivo": nivel_sr if nivel_sr else 0
    }

    if prob_combinada < PROB_MIN:
        decision["esperar_nivel"] = False
        decision["direction"] = None

    # --------- INICIO APRENDIZAJE ADAPTATIVO ---------
    señal_adaptativa = {
        "rsi": round(indicadores.get("rsi", 50), -1),
        "macd": round(indicadores.get("macd_histogram", 0), 1),
        "tendencia": tipo_mercado,
        "patron": patrones.get("engulfing", 0),
        "patron_bear": patrones.get("engulfing_bear", 0) if "engulfing_bear" in patrones else 0,
        "doji": patrones.get("doji", 0)
    }
    score_actual = score_señal(señal_adaptativa)
    score_similar = señales_similares(señal_adaptativa)

    if score_actual <= -0.5 and score_similar <= -0.5:
        logging.info("⚠️ Señal penalizada por pérdidas recientes o contexto similar. No operar.")
        decision["direction"] = None
        decision["esperar_nivel"] = False
        decision["razon_adaptativa"] = "Penalizada por memoria de pérdidas"
    # --------- FIN APRENDIZAJE ADAPTATIVO ---------

    return decision



def calcular_probabilidad_patrones(patrones, sentimiento, indicadores):
    prob = 0.5
    rsi = indicadores.get("rsi")
    macd = indicadores.get("macd_histogram")

    # 🔒 Sanitizar valores
    rsi = rsi if isinstance(rsi, (int, float)) else 50
    macd = macd if isinstance(macd, (int, float)) else 0

    if patrones.get("engulfing") == 1 and sentimiento.get("buy", 50) > 55:
        prob += 0.3
    if patrones.get("doji") == 1:
        prob -= 0.1
    if rsi > 70:
        prob -= 0.1
    elif rsi < 30:
        prob += 0.1
    if macd > 0.1:
        prob += 0.05
    elif macd < -0.1:
        prob -= 0.05
    if 45 <= rsi <= 55 and abs(macd) < 0.05:
        prob -= 0.15

    return min(max(prob, 0), 1)


def decidir_direccion(sentimiento, patrones, indicadores, tipo_mercado):
    rsi = indicadores.get("rsi")
    macd = indicadores.get("macd_histogram")

    # 🔒 Sanitizar valores
    rsi = rsi if isinstance(rsi, (int, float)) else 50
    macd = macd if isinstance(macd, (int, float)) else 0

    if tipo_mercado == "tendencia":
        if rsi > 60 and macd > 0:
            return "call"
        elif rsi < 40 and macd < 0:
            return "put"
        elif patrones.get("engulfing") == 1:
            return "call" if sentimiento.get("buy", 50) > 50 else "put"
    elif tipo_mercado == "rango":
        if rsi > 70:
            return "put"
        elif rsi < 30:
            return "call"
        elif patrones.get("doji") == 1 and 45 <= rsi <= 55:
            return "call" if sentimiento.get("buy", 50) > 50 else "put"

    buy = sentimiento.get("buy", 50)
    sell = sentimiento.get("sell", 50)
    if abs(buy - sell) < 5:
        return None
    return "call" if buy > sell else "put"


async def evaluar_confluencia_1_a_5_min(client, asset):
    score = 0
    timeframes = [60, 120, 180, 240, 300]

    try:
        candles = await client.get_candles(asset=asset, period=60, end_from_time=int(time.time()), offset=2)
        precio = candles[-1]["close"]

        for tf in timeframes:
            try:
                rsi = await client.calculate_indicator(asset=asset, indicator="RSI", params={"period": 14}, timeframe=tf)
                ema = await client.calculate_indicator(asset=asset, indicator="EMA", params={"period": 20}, timeframe=tf)
                rsi_val = rsi["current"] if rsi and "current" in rsi and rsi["current"] is not None else 50
                ema_val = ema["current"] if ema and "current" in ema and ema["current"] is not None else 0

                if isinstance(rsi_val, (int, float)) and isinstance(ema_val, (int, float)):
                    if rsi_val > 50 and precio > ema_val:
                        score += 1
                    elif rsi_val < 50 and precio < ema_val:
                        score -= 1
            except Exception as tf_error:
                logging.warning(f"⚠️ Error en indicador timeframe {tf}: {tf_error}")
    except Exception as e:
        logging.error(f"❌ Error en evaluar_confluencia_1_a_5_min: {e}")
    return score

def detectar_regimen_mercado(df, umbral_tendencia=0.002):
    if len(df) < 25:
        return "desconocido"
    df = df.copy()
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    pendiente = df["ema20"].iloc[-1] - df["ema20"].iloc[-5]
    variacion = abs(pendiente) / df["ema20"].iloc[-5]
    return "tendencia" if variacion > umbral_tendencia else "rango"

def detectar_fluctuacion_extrema_y_reversion(df):
    if len(df) < 3:
        return False

    penultima = df.iloc[-3]
    ultima = df.iloc[-2]
    actual = df.iloc[-1]

    cuerpo_ultima = abs(ultima["close"] - ultima["open"])
    rango_ultima = ultima["high"] - ultima["low"]

    cuerpo_actual = abs(actual["close"] - actual["open"])
    rango_actual = actual["high"] - actual["low"]

    if cuerpo_ultima > 0.7 * rango_ultima and cuerpo_actual < 0.3 * rango_actual:
        if ultima["close"] > ultima["open"] and actual["close"] >= actual["open"]:
            return "call"
        elif ultima["close"] < ultima["open"] and actual["close"] <= actual["open"]:
            return "put"
    return False
