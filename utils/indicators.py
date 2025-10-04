import logging

async def obtener_indicadores_tecnicos(client, asset):
    indicadores = {}
    try:
        # RSI
        rsi = await client.calculate_indicator(
            asset=asset,
            indicator="RSI",
            params={"period": 14},
            timeframe=60
        )
        indicadores["rsi"] = rsi.get("current", 50) if isinstance(rsi, dict) else 50

        # MACD
        macd = await client.calculate_indicator(
            asset=asset,
            indicator="MACD",
            params={"fast_period": 12, "slow_period": 26, "signal_period": 9},
            timeframe=60
        )
        # MACD puede venir como {"current": {"macd": ..., "signal": ..., "histogram": ...}}
        indicadores["macd_histogram"] = macd.get("current", {}).get("histogram", 0) if isinstance(macd, dict) else 0

        # Bollinger Bands
        bb = await client.calculate_indicator(
            asset=asset,
            indicator="BOLLINGER",
            params={"period": 20, "std": 2},
            timeframe=60
        )
        upper = bb.get("current", {}).get("upper", 0) if isinstance(bb, dict) else 0
        lower = bb.get("current", {}).get("lower", 0) if isinstance(bb, dict) else 0
        indicadores["bb_volatilidad"] = upper - lower

        # Estocástico
        stoch = await client.calculate_indicator(
            asset=asset,
            indicator="STOCHASTIC",
            params={"k_period": 14, "d_period": 3},
            timeframe=60
        )
        indicadores["stoch_k"] = stoch.get("current", {}).get("k", 0) if isinstance(stoch, dict) else 0
        indicadores["stoch_d"] = stoch.get("current", {}).get("d", 0) if isinstance(stoch, dict) else 0

        # SMA
        sma = await client.calculate_indicator(
            asset=asset,
            indicator="SMA",
            params={"period": 20},
            timeframe=60
        )
        indicadores["sma"] = sma.get("current", 0) if isinstance(sma, dict) else 0

        # EMA
        try:
            ema = await client.calculate_indicator(
                asset=asset,
                indicator="EMA",
                params={"period": 20},
                timeframe=60
            )
            # Según la doc oficial de la API, 'current' está en la raíz del dict
            ema_val = ema.get("current", 0) if isinstance(ema, dict) else 0

            # Validar explícitamente que sea un número (float/int)
            if not isinstance(ema_val, (int, float)):
                logging.warning("⚠️ EMA recibido pero 'current' no es numérico. Se usará 0.")
                ema_val = 0
            indicadores["ema"] = ema_val

        except Exception as e:
            logging.warning(f"⚠️ Error solicitando EMA: {e}. Se usará 0.")
            indicadores["ema"] = 0



    except Exception as e:
        logging.error(f"❌ Error en indicadores: {e}")

    return indicadores

def detectar_pivotes(data, ventana=5):
    pivotes = {"support": [], "resistance": []}
    lows = data["low"].tolist()
    highs = data["high"].tolist()
    for i in range(ventana, len(lows) - ventana):
        if lows[i] == min(lows[i - ventana : i + ventana + 1]):
            pivotes["support"].append(lows[i])
        if highs[i] == max(highs[i - ventana : i + ventana + 1]):
            pivotes["resistance"].append(highs[i])
    return pivotes
