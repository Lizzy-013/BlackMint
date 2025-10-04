async def verificar_activo_abierto(client, asset_name):
    try:
        _, _, esta_abierto = await client.check_asset_open(asset_name)
        return esta_abierto
    except Exception:
        return False

def obtener_payout(client, asset_name):
    try:
        pagos = client.get_payment()
        return pagos.get(asset_name, {}).get("turbo", {}).get("profit", 0) / 100
    except Exception:
        return 0
