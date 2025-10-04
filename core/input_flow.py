import logging

async def solicitar_parametros_usuario(client):
    """
    Solicita al usuario el activo a operar y los parámetros de gestión de riesgo.
    """
    while True:
        asset = input("💹 Ingresa el par de divisas a operar (ej. EURUSD): ").strip().upper()
        try:
            asset_name, asset_data = await client.get_available_asset(asset, force_open=True)
            if not asset_data or len(asset_data) < 3 or not asset_data[2]:
                logging.warning(f"🚫 El activo {asset_name} está cerrado o información incompleta.")
                if input("🔁 ¿Quieres probar con otro activo? (s/n): ").strip().lower() != "s":
                    return None
                continue
            print(f"✅ Activo {asset_name} está abierto.")
            break
        except Exception as e:
            logging.error(f"❌ Error al verificar activo ({asset}): {e}")
            return None

    while True:
        try:
            # --- INICIO DE LA MODIFICACIÓN ---

            # 1. Se pide el monto MÁXIMO a arriesgar
            monto_maximo = 0
            while monto_maximo <= 0:
                try:
                    monto_maximo_str = input("💵 Ingresa el monto MÁXIMO a arriesgar por operación (ej: 10): ").strip()
                    monto_maximo = float(monto_maximo_str.replace(",", "."))
                    if monto_maximo <= 0:
                        logging.error("⚠️ El monto máximo debe ser un número positivo.")
                except ValueError:
                    logging.error("⚠️ Entrada inválida. Por favor, ingresa solo un número.")
            
            # 2. Se piden los demás parámetros como antes
            stop_loss = float(input("🔻 Stop Loss (% saldo inicial): ").replace(",", "."))
            stop_win = float(input("🟢 Stop Win (% saldo inicial): ").replace(",", "."))

            # --- FIN DE LA MODIFICACIÓN ---

            # Validación de rangos
            if not (0 < stop_loss <= 100) or not (0 < stop_win <= 100):
                logging.error("⚠️ Stop Loss y Stop Win deben ser mayores a 0% y menores o iguales a 100%.")
                continue
            
            # Ya no se necesita la validación de 'monto > 0' porque se hace en su propio bucle.

            break
        except ValueError:
            logging.error("Introduce valores numéricos válidos para Stop Loss y Stop Win.")

    return {
        "asset": asset_name,
        "stop_loss": stop_loss,
        "stop_win": stop_win,
        # 3. Se devuelve 'monto_maximo' en lugar de 'monto'
        "monto_maximo": monto_maximo
    }
