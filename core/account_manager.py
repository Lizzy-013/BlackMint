import logging

def seleccionar_cuenta(client, modo):
    modo = modo.strip().upper()
    if modo == "REAL":
        client.set_account_mode("REAL")
        logging.info("🔐 Modo REAL seleccionado.")
    else:
        client.set_account_mode("PRACTICE")
        logging.info("🧪 Modo DEMO seleccionado.")

async def mostrar_perfil(client):
    perfil = await client.get_profile()
    logging.info(f"👤 Usuario: {perfil.nick_name} | País: {perfil.country_name} | Zona: {perfil.offset}")
    logging.info(f"💰 DEMO: ${perfil.demo_balance} | REAL: ${perfil.live_balance}")
