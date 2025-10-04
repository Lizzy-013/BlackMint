import time
import logging

async def detectar_patrones_vela(client, asset, periodo=60):
    """
    Detecta patrones 'engulfing' y 'doji' usando la estructura correcta de velas dict.
    """
    try:
        now = int(time.time())
        candles = await client.get_candles(asset, end_from_time=now, offset=periodo*5, period=periodo)
        if not isinstance(candles, list) or len(candles) < 3:
            logging.warning("⚠️ Insuficientes velas para detectar patrones.")
            return {"engulfing": 0, "doji": 0}

        penultima_vela, ultima_vela = candles[-2], candles[-1]

        # Verifica que las velas sean diccionarios y tengan las llaves correctas
        if not all(isinstance(v, dict) for v in (penultima_vela, ultima_vela)):
            logging.error(f"❌ Formato incorrecto de vela: {penultima_vela}, {ultima_vela}")
            return {"engulfing": 0, "doji": 0}

        required_keys = ["open", "close", "high", "low"]
        if not all(k in penultima_vela and k in ultima_vela for k in required_keys):
            logging.error(f"❌ Falta alguna clave en las velas: {penultima_vela}, {ultima_vela}")
            return {"engulfing": 0, "doji": 0}

        # Engulfing alcista: vela roja seguida de vela verde que cubre el cuerpo anterior
        engulfing = int(
            penultima_vela["close"] < penultima_vela["open"] and  # Roja
            ultima_vela["open"] < ultima_vela["close"] and        # Verde
            ultima_vela["open"] < penultima_vela["close"] and
            ultima_vela["close"] > penultima_vela["open"]
        )

        cuerpo = abs(ultima_vela["close"] - ultima_vela["open"])
        rango = ultima_vela["high"] - ultima_vela["low"]
        doji = int(rango > 0 and cuerpo <= rango * 0.1)  # Evita división por cero

        return {"engulfing": engulfing, "doji": doji}

    except Exception as e:
        logging.error(f"❌ Error detectando patrones: {str(e)}")
        return {"engulfing": 0, "doji": 0}
