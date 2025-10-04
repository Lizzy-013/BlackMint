import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta
import logging, asyncio, csv, os
import time
from settings.config import obtener_conﬁguracion
from core.adaptive_memory import actualizar_memoria

# --- Espera remota con archivo ---
import csv
import time
import os

def esperar_nuevo_resultado_csv(nombre_archivo="data/resultados_remotos.csv", timeout=300):
    """
    Espera hasta que haya una nueva línea en el archivo CSV (historial remoto).
    Útil para sincronizar operaciones remotas y no depender de IDs.
    """
    print("[REMOTO] Esperando resultado remoto (por archivo CSV)...")
    t0 = time.time()
    prev_len = 0
    if os.path.exists(nombre_archivo):
        with open(nombre_archivo, "r") as f:
            prev_len = sum(1 for _ in f)
    while True:
        if os.path.exists(nombre_archivo):
            with open(nombre_archivo, "r") as f:
                lines = list(f)
                if len(lines) > prev_len:
                    print("[REMOTO] Nuevo resultado recibido.")
                    return lines[-1]
        if time.time() - t0 > timeout:
            print("[REMOTO] Tiempo de espera agotado.")
            return None
        time.sleep(1)

config = obtener_conﬁguracion()
PROBABILIDAD_MINIMA = float(config["parametros"]["probabilidad_minima"])
DURACION_INI = int(config["parametros"]["duracion_maxima"])

if DURACION_INI not in (30, 60, 90, 120):
    logging.warning(f"⚠️ duracion_maxima en config.ini ({DURACION_INI}) no es válida. Usando 60s por defecto.")
    DURACION_INI = 60

def obtener_duracion_si_tiempo_suficiente(duracion_objetivo):
    """
    Retorna la duración solicitada si quedan al menos 5s antes del cierre de vela actual.
    """
    ahora = int(time.time())
    segundos_restantes = 60 - (ahora % 60)
    if segundos_restantes < 5:
        logging.info(f"⏳ Solo quedan {segundos_restantes}s para cierre de vela. Esperando siguiente...")
        return None
    return duracion_objetivo

def get_expiration_time_quotex(timestamp, duration):
    now_date = datetime.fromtimestamp(timestamp)
    shift = 0
    if now_date.second >= 30:
        shift = 1
    exp_date = now_date.replace(second=0, microsecond=0)
    exp_date = exp_date + timedelta(minutes=int(duration / 60) + shift)
    return int(exp_date.timestamp())

# --- INICIO DE LA MODIFICACIÓN ---
# 1. La función ahora recibe 'bot' en lugar de 'client'
async def ejecutar_con_autoaprendizaje(bot, decision, modo_operacion="local"):
    # Se usa 'bot.client' para acceder al cliente de la API
    saldo_actual = await bot.client.get_balance()
# --- FIN DE LA MODIFICACIÓN ---
    if saldo_actual is None or saldo_actual <= 0:
        logging.warning(f"🚫 Saldo insuﬁciente (${saldo_actual}). El bot se detiene.")
        return
    if saldo_actual < decision["monto"]:
        logging.warning(f"🚫 Saldo (${saldo_actual:.2f}) menor al monto de la operación (${decision['monto']:.2f}). No se opera.")
        return

    duracion = obtener_duracion_si_tiempo_suficiente(decision.get("duracion", DURACION_INI))
    if duracion is None:
        return # No operar si no hay tiempo suﬁciente
    decision["duracion"] = duracion

    if not all(k in decision for k in ("probabilidad", "monto", "asset", "direction", "duracion", "features")):
        logging.error(f"❌ Decisión incompleta o corrupta: {decision}")
        return

    if decision["probabilidad"] < PROBABILIDAD_MINIMA:
        logging.info(f"⏳ Probabilidad {decision['probabilidad']*100:.1f}% insuﬁciente. Esperando...")
        return

    # ✅ FILTRO EXTRA: evita operar cuando señales técnicas y ML divergen demasiado
    rsi = decision["features"].get("rsi", 50)
    macd = decision["features"].get("macd_histogram", 0)
    if 45 <= rsi <= 55 and abs(macd) < 0.05:
        logging.info("⚠️ Señal descartada por mercado lateral sin fuerza (RSI neutro y MACD plano).")
        return
    if decision["probabilidad"] < 0.8 and decision.get("nivel_sr") is None:
        logging.info("⚠️ Señal descartada: probabilidad moderada sin soporte/resistencia cercano.")
        return
    # FIN FILTRO EXTRA

    # ====== INICIO PARCHE REMOTO/AMBOS ======
    if modo_operacion in ("remoto", "ambos"):
        from telegram_bridge.enviar_senal import enviar_senal_todos
        enviar_senal_todos(
            decision["asset"],
            decision["direction"],
            decision["monto"],
            decision["duracion"]
        )
        logging.info(f"🚀 Señal enviada por Telegram a ejecutores remotos: {decision['asset']} | {decision['direction']} | {decision['monto']} | {decision['duracion']}")
        if modo_operacion == "remoto":
            esperar_nuevo_resultado_csv()
            return

    # ====== FIN PARCHE REMOTO/AMBOS ======

    try:
        # --- MODIFICACIÓN: Se usa 'bot.client' ---
        status, buy_info = await bot.client.buy(
        # --- FIN DE LA MODIFICACIÓN ---
            amount=decision["monto"],
            asset=decision["asset"],
            direction=decision["direction"],
            duration=decision["duracion"]
        )

        if not status or not buy_info or "id" not in buy_info:
            if isinstance(buy_info, str) and "not_money" in buy_info:
                logging.error("🚫 No hay dinero suﬁciente para operar. El bot se detiene.")
                os._exit(0)
            logging.warning(f"⚠️ La operación en {decision['asset']} no se ejecutó correctamente. buy_info: {buy_info}")
            return

        op_id = buy_info["id"]

        tiempo_actual = int(time.time())
        tiempo_expiracion = None
        for key in ["expiration_time", "expiration", "exp_time", "close_time"]:
            if key in buy_info:
                tiempo_expiracion = int(buy_info[key])
                break
        if tiempo_expiracion is None:
            proximo_cierre = tiempo_actual - (tiempo_actual % duracion) + duracion
            tiempo_expiracion = proximo_cierre

        segundos_restantes = tiempo_expiracion - tiempo_actual
        if segundos_restantes < 0:
            segundos_restantes = duracion

        for s in range(segundos_restantes, 0, -1):
            print(f"Restando {s} segundos ...", end='\r', flush=True)
            await asyncio.sleep(1)

        # --- MODIFICACIÓN: Se usa 'bot.client' ---
        resultado_win = await bot.client.check_win(op_id)
        profit = await bot.client.get_profit() if asyncio.iscoroutinefunction(bot.client.get_profit) else bot.client.get_profit()
        # --- FIN DE LA MODIFICACIÓN ---

        if resultado_win is None or profit == 0.0:
            resultado = 2 # Empate
            logging.info(
                f"🤝 Operación EMPATE en {decision['asset']} | Proﬁt: ${profit:.2f} (Empate, monto devuelto)"
            )
        elif resultado_win:
            resultado = 1
            logging.info(
                f"✅ Operación GANADA en {decision['asset']} | Proﬁt: ${profit:.2f}"
            )
        else:
            resultado = 0
            logging.info(
                f"❌ Operación PERDIDA en {decision['asset']} | Proﬁt: ${profit:.2f}"
            )
        
        # --- INICIO: NUEVA LÓGICA PARA ACTUALIZAR RACHAS ---
        # 2. Se actualizan las rachas en el objeto 'bot'
        if resultado == 1: # Ganada
            bot.racha_ganadora += 1
            bot.racha_perdedora = 0
        elif resultado == 0: # Perdida
            bot.racha_perdedora += 1
            bot.racha_ganadora = 0
        # Si es empate, las rachas no cambian.
        # --- FIN: NUEVA LÓGICA ---

        guardar_dato_entrenamiento(decision["features"], resultado)

        # --- Registro para ML/LSTM automático ---
        from core.ml_wrapper import registrar_operacion

        if resultado in (0, 1) and decision.get("features"):
            ganada = resultado == 1
            registrar_operacion(decision["features"], ganada)

        # ------- INICIO PARCHE ADAPTATIVO -------
        try:
            from core.adaptive_memory import actualizar_memoria
            señal_adaptativa = {
                "rsi": round(decision["features"].get("rsi", 50), -1),
                "macd": round(decision["features"].get("macd_histogram", 0), 1),
                "tendencia": decision.get("tipo_mercado", "desconocido"),
                "patron": decision["features"].get("engulﬁng", 0),
                "patron_bear": decision["features"].get("engulﬁng_bear", 0),
                "doji": decision["features"].get("doji", 0)
            }
            actualizar_memoria(señal_adaptativa, resultado)
        except Exception as e:
            logging.error(f"❌ Error al actualizar memoria adaptativa: {e}")
        # -------- FIN PARCHE ADAPTATIVO --------

        # --- MODIFICACIÓN: Se usa 'bot.client' y se accede a 'bot' directamente ---
        # ✅ Veriﬁcación de stop win / stop loss
        saldo_despues = await bot.client.get_balance()
        ganancia_total = saldo_despues - bot.saldo_inicial

        if bot.stop_win_abs > 0 and ganancia_total >= bot.stop_win_abs:
            logging.info(f"🎉 ¡Stop WIN alcanzado! Ganancia total: +${ganancia_total:.2f}")
            os._exit(0)

        if bot.stop_loss_abs > 0 and ganancia_total <= -bot.stop_loss_abs:
            logging.warning(f"🚨 ¡Stop LOSS alcanzado! Pérdida total: -${abs(ganancia_total):.2f}")
            os._exit(0)
        # --- FIN DE LA MODIFICACIÓN ---

    except Exception as e:
        logging.error(f"❌ Error al ejecutar operación en {decision.get('asset','N/A')}: {e}")

def guardar_dato_entrenamiento(features, resultado):
    fila = features.copy()
    fila["resultado"] = resultado
    campos = sorted(fila.keys())

    archivo = "data/historial_operaciones.csv"
    escribir_encabezado = not os.path.exists(archivo)

    try:
        with open(archivo, "a", newline="") as f:
            writer = csv.DictWriter(f, ﬁeldnames=campos)
            if escribir_encabezado:
                writer.writeheader()
            writer.writerow(fila)
    except Exception as e:
        logging.error(f"❌ Error al guardar historial de entrenamiento: {e}")

class PingFilter(logging.Filter):
    def ﬁlter(self, record):
        return "Sending ping" not in record.getMessage()

for handler in logging.getLogger().handlers:
    if isinstance(handler, logging.StreamHandler):
        handler.addFilter(PingFilter())
