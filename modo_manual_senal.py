import asyncio
import logging
from core.bot import QuotexAIBot
from core.strategy import analizar_mercado_y_decidir
from core.trade_executor import guardar_dato_entrenamiento
from settings.logger import init_logger
import time
from datetime import datetime

init_logger()

async def modo_manual_observador():
    modo_input = None
    while modo_input not in ["real", "demo"]:
        modo_input = input("¿Modo MANUAL en cuenta REAL o DEMO? [real/demo]: ").strip().lower()
        if modo_input not in ["real", "demo"]:
            print("❌ Opción inválida. Escribe 'real' o 'demo'.")

    modo_seleccionado = "REAL" if modo_input == "real" else "PRACTICE"
    bot = QuotexAIBot(modo=modo_seleccionado)
    await bot.start(modo_operacion="manual_observador")

    logging.info("🔍 Modo MANUAL OBSERVADOR iniciado. El bot emitirá señales, pero no ejecutará operaciones.")

    while True:
        decision = await analizar_mercado_y_decidir(bot.client, bot.asset_config["asset"], bot.asset_config["monto"])

        if decision["direction"] is None:
            logging.info("⏳ Mercado indeciso. Esperando nueva señal...")
            await asyncio.sleep(5)
            continue

        if decision["probabilidad"] < bot.prob_min:
            logging.warning(f"⚠️ Probabilidad ({decision['probabilidad']*100:.2f}%) por debajo del mínimo requerido ({bot.prob_min*100:.2f}%)")


        ahora = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        logging.info("📢 Señal generada:")
        logging.info(f"   ➤ Fecha/Hora: {ahora} UTC")
        logging.info(f"   ➤ Activo: {bot.asset_config['asset']}")
        logging.info(f"   ➤ Dirección: {decision['direction']}")
        logging.info(f"   ➤ Monto sugerido: ${bot.asset_config['monto']}")
        logging.info(f"   ➤ Duración: {decision['duracion']} segundos")
        logging.info(f"   ➤ Probabilidad estimada: {decision['probabilidad']*100:.2f}%")
        if decision.get("esperar_nivel"):
            logging.info(f"   ➤ Nivel objetivo: {decision['precio_objetivo']}")

        logging.info("⏳ Esperando 10 segundos para que ejecutes manualmente si lo deseas...")
        for i in range(10, 0, -1):
            print(f"⌛ Ejecuta ahora... {i}s", end='\r', flush=True)
            await asyncio.sleep(1)
        print("\n")

        resultado = None
        while resultado not in ["1", "0", "2"]:
            resultado = input("Resultado de tu operación [1 = Ganada, 0 = Perdida, 2 = Empate]: ").strip()
            if resultado not in ["1", "0", "2"]:
                print("❌ Entrada inválida. Escribe 1, 0 o 2.")

        decision["resultado"] = int(resultado)
        decision["activo"] = bot.asset_config["asset"]
        decision["monto"] = bot.asset_config["monto"]
        decision["timestamp"] = ahora

        guardar_dato_entrenamiento(decision["features"], decision["resultado"])
        logging.info("✅ Resultado registrado correctamente para aprendizaje.")

        await asyncio.sleep(3)
