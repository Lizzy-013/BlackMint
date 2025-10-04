import logging

async def obtener_sentimiento(client, asset):
    try:
        datos = await client.get_realtime_sentiment(asset)
        if "sentiment" in datos:
            return datos["sentiment"]
    except Exception as e:
        logging.warning(f"⚠️ Error en sentimiento: {e}")
    
    return {"buy": 50, "sell": 50}
