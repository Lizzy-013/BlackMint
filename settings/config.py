import configparser
import os

def obtener_configuracion():
    config = configparser.ConfigParser()
    # Ajusta el path según tu estructura de carpetas
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    config_path = os.path.join(base_dir, "config.ini")
    if not os.path.isfile(config_path):
        raise FileNotFoundError(f"❌ config.ini no encontrado en: {config_path}")
    config.read(config_path)
    return config
