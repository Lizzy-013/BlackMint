import os
import pandas as pd

# Construcción de rutas absolutas y robustas
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HISTORIAL_ORIG = os.path.join(base_dir, "data", "historial_operaciones.csv")
HISTORIAL_LIMPIO = os.path.join(base_dir, "data", "historial_limpio.csv")
RESUMEN = os.path.join(base_dir, "data", "resumen_estadistico.csv")

def cargar_y_limpiar_historial(path):
    if not os.path.exists(path):
        print(f"❌ No se encontró el historial en: {path}")
        return pd.DataFrame()
    df = pd.read_csv(path)
    print(f"📊 Registros originales: {len(df)}")
    print(f"🔎 Columnas originales: {list(df.columns)}")
    df = df.dropna().drop_duplicates()
    if "resultado" not in df.columns:
        print("⚠️ No se encontró la columna 'resultado'.")
        return pd.DataFrame()
    df = df[df["resultado"].isin([0, 1])]
    if df.empty or len(df) < 30:
        print("⚠️ Historial demasiado pequeño para análisis serio.")
        return pd.DataFrame()
    # Elimina columnas sin variación (excepto 'resultado')
    columnas_utiles = [c for c in df.columns if c == "resultado" or df[c].nunique() > 1]
    df = df[columnas_utiles]
    return df

def guardar_estadisticas(df, path):
    resumen = df.describe()
    resumen.to_csv(path)
    print(f"📄 Estadísticas generales guardadas en: {path}")

def selecciona_features_correlacion(df, umbral=0.02):
    # Devuelve features útiles por correlación (sin eliminar del limpio, solo para referencia)
    correlaciones = df.corr(numeric_only=True)["resultado"].drop("resultado").sort_values(ascending=False)
    features_utiles = correlaciones[abs(correlaciones) > umbral].index.tolist()
    print("\n=== Correlación con resultado ===")
    print(correlaciones)
    print(f"🧠 Features sugeridos para entrenamiento: {features_utiles}")
    return features_utiles

def balance_wins_losses(df):
    conteo_resultados = df["resultado"].value_counts().sort_index()
    print("\n=== Distribución de resultados ===")
    print(f"❌ Perdidas (0): {conteo_resultados.get(0, 0)}")
    print(f"✅ Ganadas (1): {conteo_resultados.get(1, 0)}")

def guardar_historial_limpio(df, path):
    # Siempre guarda todas las columnas limpias, nunca elimina por correlación aquí
    df.to_csv(path, index=False)
    print(f"\n✅ Historial limpio guardado en: {path}")

def main():
    df = cargar_y_limpiar_historial(HISTORIAL_ORIG)
    if df.empty:
        print("🚫 No hay historial suficiente para continuar.")
        return
    guardar_estadisticas(df, RESUMEN)
    balance_wins_losses(df)
    # Selección de features sugeridos (opcional)
    selecciona_features_correlacion(df)
    # Guardar historial limpio (todas las columnas limpias)
    guardar_historial_limpio(df, HISTORIAL_LIMPIO)

if __name__ == "__main__":
    main()
