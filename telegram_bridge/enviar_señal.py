import configparser
import requests
import os

def enviar_senal_todos(asset, direction, monto, duracion):
    base_dir = os.path.dirname(os.path.abspath(__file__))

    usuarios_cfg = configparser.ConfigParser()
    usuarios_cfg.read(os.path.join(base_dir, "usuarios.ini"))

    bridge_cfg = configparser.ConfigParser()
    bridge_cfg.read(os.path.join(base_dir, "bridge_config.ini"))
    TOKEN = bridge_cfg["telegram"]["sender_token"]

    mensaje = f"{asset}|{direction}|{monto}|{duracion}"
    for usuario in usuarios_cfg.sections():
        print("Procesando usuario:", usuario)
        print("Config usuario:", dict(usuarios_cfg[usuario]))
        if usuarios_cfg[usuario].get("activo", "yes").lower() == "yes":
            chat_id = usuarios_cfg[usuario].get("chat_id")
            if chat_id:
                print("Enviando a:", chat_id, "Mensaje:", mensaje)
                url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
                data = {"chat_id": chat_id, "text": mensaje}
                try:
                    resp = requests.post(url, data=data, timeout=5)
                    print(f"Status code: {resp.status_code}, Response: {resp.text}")
                except Exception as e:
                    print(f"Error enviando señal a {usuario} ({chat_id}): {e}")
            else:
                print("Usuario", usuario, "no tiene chat_id.")
        else:
            print("Usuario", usuario, "no está activo.")
