import configparser
import asyncio
import logging
import os
from quotexapi.stable_api import Quotex
from core.account_manager import seleccionar_cuenta, mostrar_perfil
from core.input_flow import solicitar_parametros_usuario
from core.strategy import analizar_mercado_y_decidir
from core.trade_executor import ejecutar_con_autoaprendizaje

class QuotexAIBot:
    def __init__(self, modo=None):
        self.config = configparser.ConfigParser()
        script_dir = os.path.abspath(os.path.dirname(__file__))
        config_path = os.path.abspath(os.path.join(script_dir, "..", "config.ini"))

        if not os.path.isfile(config_path):
            raise FileNotFoundError(f"❌ config.ini no encontrado en: {config_path}")

        self.config.read(config_path)

        if not self.config.has_section("cuenta") or not self.config.has_section("parametros"):
            raise Exception("❌ config.ini no contiene secciones [cuenta] y/o [parametros]")

        self.email = self.config["cuenta"]["email"]
        self.password = self.config["cuenta"]["password"]
        self.prob_min = float(self.config["parametros"]["probabilidad_minima"])
        self.duracion_maxima = int(self.config["parametros"]["duracion_maxima"])
        self.modo = modo

        self.client = None
        self.asset_config = None
        self.saldo_inicial = 0
        self.stop_loss_abs = 0
        self.stop_win_abs = 0

        # --- INICIO: NUEVOS ATRIBUTOS DE GESTIÓN DE CAPITAL ---
        # Estos atributos rastrearán el rendimiento para ajustar el riesgo.
        self.racha_ganadora = 0
        self.racha_perdedora = 0
        self.monto_maximo_operacion = 1  # Se actualizará con el valor del usuario.
        # --- FIN: NUEVOS ATRIBUTOS DE GESTIÓN DE CAPITAL ---

    # --- INICIO: NUEVA FUNCIÓN PARA CALCULAR EL MONTO DINÁMICO ---
    def _calcular_monto_dinamico(self, probabilidad: float) -> float:
        """
        Calcula el monto de la operación basado en la probabilidad, rachas y gestión de riesgo.
        """
        # 1. Empezamos con una base segura (ej. 50% del máximo permitido)
        monto = self.monto_maximo_operacion * 0.5

        # 2. Ajuste por probabilidad (más confianza = más riesgo)
        if probabilidad > 0.75:  # Señal muy fuerte
            monto *= 1.2
        elif probabilidad < 0.6:  # Señal débil
            monto *= 0.8
        
        # 3. Ajuste por rachas (lógica de Kelly simplificada)
        if self.racha_ganadora >= 2:
            # Si vamos ganando, arriesgamos un poco más (con un límite para no exagerar)
            monto *= (1 + 0.1 * min(self.racha_ganadora, 3)) 
            logging.info(f"📈 Racha de {self.racha_ganadora} victorias. Aumentando riesgo.")
        elif self.racha_perdedora >= 2:
            # Si vamos perdiendo, reducimos drásticamente para proteger capital
            monto *= (1 - 0.2 * min(self.racha_perdedora, 3))
            logging.info(f"📉 Racha de {self.racha_perdedora} pérdidas. Reduciendo riesgo.")

        # 4. Validar límites (asegurar que no sea mayor al máximo ni menor al mínimo de $1)
        monto_final = max(1.0, min(self.monto_maximo_operacion, monto))
        
        return round(monto_final, 2)
    # --- FIN: NUEVA FUNCIÓN ---

    async def start(self, modo_operacion="local", parametros_externos=None):
        if parametros_externos:
            if "correo" in parametros_externos:
                self.email = parametros_externos["correo"]
            if "contrasena" in parametros_externos:
                self.password = parametros_externos["contrasena"]
        
        self.client = Quotex(email=self.email, password=self.password, lang="es")

        intentos = 0
        max_reintentos = 20
        delay = 5

        while intentos < max_reintentos:
            try:
                conectado, msg = await self.client.connect()
                if not conectado:
                    raise ConnectionError(msg)

                self.client.change_account(self.modo)
                seleccionar_cuenta(self.client, self.modo)
                logging.info(f"✅ Cuenta seleccionada tras conectar: {self.modo}")

                logging.info("✅ Conexión establecida con Quotex.")
                await mostrar_perfil(self.client)

                self.asset_config = await solicitar_parametros_usuario(self.client)
                if self.asset_config is None:
                    return

                self.saldo_inicial = await self.client.get_balance()
                
                # --- INICIO DE MODIFICACIÓN EN START ---
                # Guardamos el monto máximo que el usuario definió.
                self.monto_maximo_operacion = self.asset_config["monto_maximo"]
                stop_loss_pct = self.asset_config["stop_loss"]
                stop_win_pct = self.asset_config["stop_win"]
                # La variable 'monto_operacion' ya no es necesaria aquí.
                # --- FIN DE MODIFICACIÓN EN START ---

                self.stop_loss_abs = self.saldo_inicial * (stop_loss_pct / 100)
                self.stop_win_abs = self.saldo_inicial * (stop_win_pct / 100)

                logging.info(f"🎯 Asset: {self.asset_config['asset']} cargado correctamente.")
                logging.info(f"💰 Gestión de capital activada. Monto máximo por operación: ${self.monto_maximo_operacion}")
                logging.info(f"💰 Saldo inicial {self.modo}: {self.saldo_inicial:.2f} | StopWin: +{self.stop_win_abs:.2f} | StopLoss: -{self.stop_loss_abs:.2f}")

                while True:
                    try:
                        saldo_actual = await self.client.get_balance()
                        ganancia = saldo_actual - self.saldo_inicial

                        if ganancia >= self.stop_win_abs:
                            logging.info(f"🎉 Stop WIN alcanzado (+${ganancia:.2f}). Bot detenido.")
                            break
                        elif ganancia <= -self.stop_loss_abs:
                            logging.warning(f"🚨 Stop LOSS alcanzado (-${abs(ganancia):.2f}). Bot detenido.")
                            break

                        if saldo_actual is None or saldo_actual <= 1:
                            logging.warning(f"🚫 Saldo insuficiente (${saldo_actual}). El bot se detiene.")
                            break

                        # --- INICIO: MODIFICACIÓN CLAVE DEL FLUJO DE DECISIÓN ---
                        # 1. Analizamos el mercado SIN un monto fijo predefinido.
                        decision_previa = await analizar_mercado_y_decidir(
                            self.client,
                            self.asset_config["asset"]
                        )

                        if decision_previa["direction"] is None:
                            if not hasattr(self, "contador_indecision"):
                                self.contador_indecision = 0
                            self.contador_indecision += 1
                            if self.contador_indecision % 5 == 0:
                                logging.info("🚫 Dirección indefinida (mercado indeciso). Esperando mejor oportunidad...")
                            await asyncio.sleep(5)
                            continue
                        else:
                            self.contador_indecision = 0

                        # 2. Con la probabilidad obtenida, calculamos el monto IDEAL para esta operación.
                        monto_dinamico = self._calcular_monto_dinamico(decision_previa["probabilidad"])

                        # 3. Creamos el diccionario final de la decisión con el monto ya calculado.
                        decision = {**decision_previa, "monto": monto_dinamico}
                        
                        logging.info(f"📈 Dirección: {decision['direction']} | Duración: {decision['duracion']}s | Monto: ${decision['monto']} | Prob: {decision['probabilidad']*100:.2f}%")
                        # --- FIN: MODIFICACIÓN CLAVE ---

                        if decision["probabilidad"] >= self.prob_min:
                            if modo_operacion == "manual_observador":
                                logging.info("📌 [Modo Observador] Señal generada, no se ejecuta operación automáticamente.")
                            else:
                                # 4. Pasamos el bot completo ('self') para que el ejecutor pueda actualizar las rachas.
                                await ejecutar_con_autoaprendizaje(self, decision, modo_operacion=modo_operacion)
                        else:
                            logging.info(f"⏳ Probabilidad {decision['probabilidad']*100:.1f}% insuficiente. Esperando...")
                        
                        await asyncio.sleep(5)  # Pausa entre ciclos de decisión

                    except Exception as e:
                        logging.error(f"⚠️ Error en el bucle de ejecución: {e}", exc_info=True)
                        await asyncio.sleep(10)
                
                # Si sale del bucle (stop loss/win), detenemos la conexión
                break 

            except Exception as e:
                logging.error(f"🔌 Error en la conexión o configuración inicial: {e}", exc_info=True)
                intentos += 1
                if intentos < max_reintentos:
                    logging.info(f"🔄 Reintentando conexión en {delay} segundos... (Intento {intentos}/{max_reintentos})")
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 60)
                else:
                    logging.error("❌ No se pudo establecer la conexión después de varios intentos. Bot detenido.")
                    break
