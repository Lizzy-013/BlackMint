import pickle
import os

MEMORY_FILE = "data/memoria_señales.pkl"

def cargar_memoria():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "rb") as f:
            return pickle.load(f)
    return {}

def guardar_memoria(memoria):
    with open(MEMORY_FILE, "wb") as f:
        pickle.dump(memoria, f)

def actualizar_memoria(señal, resultado):
    memoria = cargar_memoria()
    key = str(señal)
    if key not in memoria:
        memoria[key] = {"wins": 0, "losses": 0}
    if resultado == 1:
        memoria[key]["wins"] += 1
    elif resultado == 0:
        memoria[key]["losses"] += 1
    guardar_memoria(memoria)

def score_señal(señal):
    memoria = cargar_memoria()
    key = str(señal)
    if key not in memoria:
        return 0
    data = memoria[key]
    total = data["wins"] + data["losses"]
    if total == 0:
        return 0
    return (data["wins"] - data["losses"]) / total

def señales_similares(señal):
    memoria = cargar_memoria()
    total_score = 0
    count = 0
    for k in memoria.keys():
        match = 0
        for key in señal:
            if str(señal[key]) == str(eval(k).get(key, "")):
                match += 1
        if match >= len(señal)-1:
            data = memoria[k]
            wins, losses = data.get("wins",0), data.get("losses",0)
            if wins+losses > 0:
                total_score += (wins - losses) / (wins + losses)
                count += 1
    if count == 0:
        return 0
    return total_score / count
