import pandas as pd
import logging
import os

RUTA_HISTORIAL = "data/historial_operaciones.csv"

def cargar_historial():
    if not os.path.exists(RUTA_HISTORIAL):
        logging.warning("⚠️ No se encontró historial_operaciones.csv. Se usará uno vacío.")
        return pd.DataFrame(columns=["rsi", "macd_histogram", "engulfing", "doji", "sentimiento_buy", "resultado"])
    try:
        return pd.read_csv(RUTA_HISTORIAL)
    except Exception as e:
        logging.error(f"❌ Error al cargar historial: {e}")
        return pd.DataFrame(columns=["rsi", "macd_histogram", "engulfing", "doji", "sentimiento_buy", "resultado"])

def calcular_probabilidad_estadistica(features_actuales):
    df = cargar_historial()
    if df is None or df.empty or len(df) < 10:
        logging.warning("⚠️ Historial insuficiente para cálculo estadístico.")
        return 0.5

    try:
        condiciones = []

        rsi = features_actuales.get("rsi", 50)
        if rsi < 30:
            condiciones.append(df["rsi"] < 30)
        elif rsi > 70:
            condiciones.append(df["rsi"] > 70)
        else:
            condiciones.append((df["rsi"] >= 30) & (df["rsi"] <= 70))

        macd = features_actuales.get("macd_histogram", 0)
        if macd > 0:
            condiciones.append(df["macd_histogram"] > 0)
        else:
            condiciones.append(df["macd_histogram"] <= 0)

        engulfing = features_actuales.get("engulfing", 0)
        condiciones.append(df["engulfing"] == engulfing)

        doji = features_actuales.get("doji", 0)
        condiciones.append(df["doji"] == doji)

        sentimiento = features_actuales.get("sentimiento_buy", 50)
        condiciones.append(df["sentimiento_buy"] >= sentimiento - 10)

        filtro = condiciones[0]
        for cond in condiciones[1:]:
            filtro &= cond

        subset = df[filtro]

        if len(subset) < 5:
            logging.info("⚠️ Muy pocos datos coincidentes. Usando probabilidad neutra.")
            return 0.5

        probabilidad = subset["resultado"].mean()
        return round(probabilidad, 4)

    except Exception as e:
        logging.error(f"❌ Error al calcular probabilidad estadística: {e}")
        return 0.5
