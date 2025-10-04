import os
import pandas as pd
import xgboost as xgb
import joblib
import numpy as np
import logging
import time
import configparser
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score

from utils.indicators import obtener_indicadores_tecnicos
from utils.sentiment import obtener_sentimiento
from utils.patterns import detectar_patrones_vela
from utils.fibonacci import calcular_fibonacci

def cargar_historial_limpio():
    """Carga historial_operaciones.csv y aplica limpieza básica (sin empates, sin columnas constantes)."""
    if not os.path.exists(HISTORIAL_PATH):
        logging.warning("⚠️ No se encontró historial_operaciones.csv. Se usará uno vacío.")
        return pd.DataFrame()
    try:
        df = pd.read_csv(df = cargar_historial_limpio())
    except Exception as e:
        logging.error(f"❌ Error leyendo historial: {e}")
        return pd.DataFrame()
    df = df.dropna().drop_duplicates()
    if "resultado" not in df.columns:
        logging.warning("⚠️ Historial sin columna 'resultado'.")
        return pd.DataFrame()
    df = df[df["resultado"].isin([0, 1])]
    df = df.loc[:, df.nunique() > 1]
    return df


MODELO_PATH = "models/xgb_model.pkl"
HISTORIAL_PATH = os.path.join(os.path.dirname(__file__), "../data/historial_operaciones.csv")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "../settings/config.ini")

def leer_probabilidad_minima_desde_ini():
    config = configparser.ConfigParser()
    config.read(CONFIG_PATH)
    try:
        return float(config["parametros"]["probabilidad_minima"])
    except:
        logging.warning("⚠️ No se pudo leer probabilidad_minima. Usando 0.7")
        return 0.7

async def entrenar_y_validar_modelo(df):
    X = df.drop(columns=["resultado"])
    y = df["resultado"]

    if len(X) < 40:
        logging.warning("⚠️ No hay suficientes datos para entrenar. Se omite entrenamiento.")
        return
    
    modelo = xgb.XGBClassifier(

        n_estimators=100,
        max_depth=3,
        learning_rate=0.1,
        eval_metric="logloss"
    )

    prob_min = leer_probabilidad_minima_desde_ini()
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    y_true, y_pred = [], []

    for train_idx, test_idx in skf.split(X, y):
        modelo.fit(X.iloc[train_idx], y.iloc[train_idx])
        y_prob = modelo.predict_proba(X.iloc[test_idx])[:, 1]
        y_fold = (y_prob >= prob_min).astype(int)
        y_true.extend(y.iloc[test_idx])
        y_pred.extend(y_fold)

    acc = accuracy_score(y_true, y_pred)
    logging.info(f"📊 Validación cruzada completa. Accuracy global con umbral {prob_min:.2f}: {acc:.4f}")

    # Entrenamiento final
    modelo.fit(X, y)
    os.makedirs(os.path.dirname(MODELO_PATH), exist_ok=True)
    joblib.dump(modelo, MODELO_PATH)
    logging.info("✅ Modelo entrenado y guardado.")

async def entrenar_si_es_necesario(client=None, asset=None, min_historial=40, n_casos=200, periodo=60):
    df = None
    try:
        if os.path.exists(HISTORIAL_PATH):
            df = pd.df = cargar_historial_limpio()(HISTORIAL_PATH)

            # ✅ Limpiar historial (quitar empates y columnas inútiles)
            df = df[df["resultado"].isin([0, 1])]
            df = df.loc[:, df.nunique() > 1]  # Quita columnas con un solo valor


            # ✅ Limpieza mínima: eliminar empates y columnas basura
            if "resultado" in df.columns:
                df = df[df["resultado"].isin([0, 1])]  # Solo pérdidas y ganancias

                # Opcional: quitar columnas con varianza casi nula
                df = df.loc[:, df.nunique() > 1]

    except Exception as e:
        logging.error(f"❌ Error leyendo historial: {e}")
        df = None

    if df is None or len(df) < min_historial:
        if client and asset:
            logging.info(f"🔄 Creando historial desde {asset}...")
            try:
                now = int(time.time())
                candles = await client.get_candles(asset, end_from_time=now, offset=periodo*n_casos, period=periodo)
                if not candles or len(candles) < min_historial+20:
                    logging.error(f"⚠️ Velas insuficientes para {asset}.")
                    return
                datos = []
                for i in range(20, len(candles)):
                    try:
                        indicadores = await obtener_indicadores_tecnicos(client, asset)
                        sentimiento = await obtener_sentimiento(client, asset)
                        patrones = await detectar_patrones_vela(client, asset)
                        fibonacci = await calcular_fibonacci(client, asset)
                        features = {
                            **indicadores,
                            "sentimiento_buy": sentimiento["buy"],
                            "sentimiento_sell": sentimiento["sell"],
                            **patrones,
                            **fibonacci
                        }
                        actual = candles[i]
                        resultado = int(actual["close"] > actual["open"])
                        fila = features.copy()
                        fila["resultado"] = resultado
                        datos.append(fila)
                    except Exception as e:
                        logging.warning(f"Error en fila {i}: {e}")
                if not datos:
                    logging.error("❌ No se generó historial.")
                    return
                df = pd.DataFrame(datos)
                os.makedirs(os.path.dirname(HISTORIAL_PATH), exist_ok=True)
                df.to_csv(HISTORIAL_PATH, index=False)
                logging.info(f"✅ Historial creado con {len(df)} registros.")

                # --- Limpieza automática del historial ---
                from models.train_from_market import main as limpiar_historial
                limpiar_historial()
                logging.info("✅ Historial limpiado automáticamente tras la recolección de datos.")

            except Exception as e:
                logging.error(f"❌ Error creando historial: {repr(e)}")
                return
        else:
            logging.error("❌ No hay historial ni parámetros para generarlo.")
            return

    # Entrenamiento y validación cruzada
    if df is not None and "resultado" in df.columns:
        await entrenar_y_validar_modelo(df)

async def predecir_machine_learning(features, client=None, asset=None):
    try:
        if not os.path.exists(MODELO_PATH):
            await entrenar_si_es_necesario(client=client, asset=asset)
        if not os.path.exists(MODELO_PATH):
            logging.warning("⚠️ Modelo aún no disponible. Usando 0.5")
            return 0.5
        modelo = joblib.load(MODELO_PATH)
        feature_names = modelo.get_booster().feature_names
        for n in feature_names:
            if n not in features:
                logging.error(f"❌ Falta el feature obligatorio '{n}'.")
                return 0.5
        X = np.array([[float(features.get(n, 0)) for n in feature_names]])
        prob = modelo.predict_proba(X)[0][1]
        return round(prob, 4)
    except Exception as e:
        logging.error(f"⚠️ Error en predicción ML: {e}")
        return 0.5
