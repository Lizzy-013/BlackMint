import os
import csv

def registrar_contexto_para_entrenamiento(features: dict, resultado: bool):
    ruta = "data/historial_entrenamiento.csv"
    os.makedirs("data", exist_ok=True)
    encabezados = list(features.keys()) + ["target"]

    escribir_encabezado = not os.path.exists(ruta)
    with open(ruta, mode="a", newline="") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=encabezados)
        if escribir_encabezado:
            writer.writeheader()
        fila = {**features, "target": int(resultado)}
        writer.writerow(fila)
