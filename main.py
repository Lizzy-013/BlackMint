import asyncio
import logging
import time
from core.bot import QuotexAIBot
from settings.logger import init_logger
from modo_manual_senal import modo_manual_observador 

init_logger()

async def esperar_nivel_y_operar(bot, operacion):
    asset = operacion["asset"]
    target_price = operacion["precio_objetivo"]
    direction = operacion["direction"]
    duracion = operacion["duracion"]
    monto = operacion["monto"]

    logging.info(f"🕒 Esperando que el precio llegue a {target_price} para ejecutar operación pendiente...")
    max_espera = 60
    start = time.time()

    while time.time() - start < max_espera:
        precio_actual = await bot.client.get_price(asset)
        if direction == "call" and precio_actual <= target_price:
            break
        elif direction == "put" and precio_actual >= target_price:
            break
        await asyncio.sleep(1)
    else:
        logging.info("⌛ Nivel no alcanzado. Se omite operación.")
        return

    logging.info(f"🎯 Ejecutando en nivel óptimo: {precio_actual} ({direction}) | Duración: {duracion}s")
    await bot.client.buy(
        amount=monto,
        asset=asset,
        direction=direction,
        duration=duracion
    )
    logging.info(f"✅ Operación ejecutada en {asset} hacia {direction} con duración {duracion}s")


async def modo_normal(modo_operacion="local"):
    modo_input = None
    while modo_input not in ["real", "demo"]:
        modo_input = input("¿Deseas operar en cuenta REAL o DEMO? [real/demo]: ").strip().lower()
        if modo_input not in ["real", "demo"]:
            print("❌ Opción inválida. Escribe 'real' o 'demo'.")

    modo_seleccionado = "REAL" if modo_input == "real" else "PRACTICE"

    bot = QuotexAIBot(modo=modo_seleccionado)
    await bot.start(modo_operacion=modo_operacion)

    while True:
        operacion = await bot.analizar_y_decidir()

        if not operacion["direction"]:
            await asyncio.sleep(2)
            continue

        logging.info(f"📈 Dirección: {operacion['direction']} | Duración: {operacion['duracion']}s | Prob: {operacion['probabilidad']*100:.2f}%")

        if operacion.get("esperar_nivel"):
            await esperar_nivel_y_operar(bot, operacion)
        else:
            await bot.client.buy(
                asset=operacion["asset"],
                amount=operacion["monto"],
                direction=operacion["direction"],
                duration=operacion["duracion"],
                is_demo=modo_seleccionado != "REAL"
            )
            logging.info(f"✅ Operación inmediata en {operacion['asset']} hacia {operacion['direction']}")

        await asyncio.sleep(3)


async def main():
    modo = None
    while modo not in ["1", "2", "3"]:
        modo = input("🧠 ¿Modo de ejecución? [1] Normal | [2] Manual Observador | [3] Remoto ➤ ").strip()
        if modo not in ["1", "2", "3"]:
            print("❌ Opción inválida. Escribe 1, 2 o 3.")

    if modo == "1":
        await modo_normal(modo_operacion="local")
    elif modo == "2":
        await modo_manual_observador()
    elif modo == "3":
        await modo_normal(modo_operacion="remoto")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot detenido por el usuario.")
