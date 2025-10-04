import time
import logging

async def calcular_fibonacci(client, asset, periodo=60, num_velas=5):
    """
    Calcula niveles de Fibonacci usando la estructura real (diccionario) de PyQuotex.
    """
    try:
        now = int(time.time())
        candles = await client.get_candles(asset, end_from_time=now, offset=periodo*num_velas, period=periodo)
        if not isinstance(candles, list) or len(candles) < num_velas:
            logging.error(f"Fibonacci: Velas insuficientes. Recibidas: {len(candles) if isinstance(candles, list) else 'N/A'}")
            return {"fib_0": 0, "fib_382": 0, "fib_618": 0, "fib_100": 0}
        
        ultimas = candles[-num_velas:]
        for vela in ultimas:
            if not isinstance(vela, dict) or not all(k in vela for k in ["high", "low"]):
                logging.error(f"Fibonacci: Vela inválida detectada: {vela}")
                return {"fib_0": 0, "fib_382": 0, "fib_618": 0, "fib_100": 0}

        maximo = max(v["high"] for v in ultimas)
        minimo = min(v["low"] for v in ultimas)
        rango = maximo - minimo

        if rango == 0:
            logging.warning("Fibonacci: Rango nulo en velas (todas con mismo precio).")
            return {"fib_0": minimo, "fib_382": minimo, "fib_618": minimo, "fib_100": maximo}

        return {
            "fib_0": round(minimo, 5),
            "fib_382": round(minimo + rango * 0.382, 5),
            "fib_618": round(minimo + rango * 0.618, 5),
            "fib_100": round(maximo, 5)
        }

    except Exception as e:
        logging.error(f"Error en calcular_fibonacci ({asset}): {repr(e)}")
        return {"fib_0": 0, "fib_382": 0, "fib_618": 0, "fib_100": 0}
