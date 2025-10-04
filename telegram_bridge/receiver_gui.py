import asyncio
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import os
from telethon import TelegramClient, events
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneCodeExpiredError
from quotexapi.stable_api import Quotex

# --- DATOS TELEGRAM ---
api_id = 28154453
api_hash = 'ed76bb02a01518d276c6310eaa6aab2f'
session = 'cliente_session'
BOT_ADMIN = '@Lirickblack'

BG = "#181818"
FG = "#f1f1f1"
ACCENT = "#232323"
BTN = "#333"
FONT = ("Segoe UI", 11)

def seleccionar_cuenta(client, modo):
    modo = modo.strip().upper()
    if modo == "REAL":
        client.change_account("REAL")
    else:
        client.change_account("PRACTICE")

def themed_askstring(title, prompt, parent, show=None):
    top = tk.Toplevel(parent)
    top.title(title)
    top.configure(bg=BG)
    top.grab_set()
    top.geometry("380x110")
    tk.Label(top, text=prompt, bg=BG, fg=FG, font=FONT, anchor="w").pack(pady=(18,4), padx=14, anchor="w")
    entry = tk.Entry(top, bg=ACCENT, fg=FG, font=FONT, insertbackground=FG, show=show, width=34, relief="flat")
    entry.pack(pady=4, padx=14)
    entry.focus_set()
    val = {}
    def ok():
        val["value"] = entry.get()
        top.destroy()
    tk.Button(top, text="Aceptar", font=FONT, bg=BTN, fg=FG, relief="flat", command=ok).pack(pady=9)
    top.bind('<Return>', lambda e: ok())
    parent.wait_window(top)
    return val.get("value", None)

def themed_showinfo(title, message, parent):
    top = tk.Toplevel(parent)
    top.title(title)
    top.configure(bg=BG)
    top.grab_set()
    top.geometry("450x170")
    tk.Label(top, text=title, bg=BG, fg="#7cd182", font=(FONT[0], 13, "bold")).pack(pady=(15,5))
    tk.Message(top, text=message, bg=BG, fg=FG, font=FONT, width=420).pack(pady=5, padx=10)
    tk.Button(top, text="Cerrar", font=FONT, bg=BTN, fg=FG, relief="flat", command=top.destroy).pack(pady=10)
    top.wait_window(top)

def themed_showerror(title, message, parent):
    top = tk.Toplevel(parent)
    top.title(title)
    top.configure(bg=BG)
    top.grab_set()
    top.geometry("450x170")
    tk.Label(top, text=title, bg=BG, fg="#d17272", font=(FONT[0], 13, "bold")).pack(pady=(15,5))
    tk.Message(top, text=message, bg=BG, fg=FG, font=FONT, width=420).pack(pady=5, padx=10)
    tk.Button(top, text="Cerrar", font=FONT, bg=BTN, fg=FG, relief="flat", command=top.destroy).pack(pady=10)
    top.wait_window(top)

class QuotexReceiverGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Quotex Signal Receiver")
        self.root.configure(bg=BG)
        self.status = tk.StringVar(value="Desconectado")
        self.loop = asyncio.new_event_loop()
        self.authorized = False
        self.client = None
        self.correo = None
        self.contrasena = None
        self.modo_cuenta = tk.StringVar(value="REAL")
        self.monto = tk.StringVar(value="10")
        self.receiver_thread = None
        self.running_receiver = False
        self.stop_event = threading.Event()
        self.telegram_session_file = f"{session}.session"
        self.main_frame = tk.Frame(self.root, bg=BG)
        self.main_frame.pack(fill="both", expand=True, padx=18, pady=18)
        self.build_login_screen()
        self._esperando_resultado = False  # <--- Flag para bloqueo de operaciones

    def build_login_screen(self):
        for w in self.main_frame.winfo_children():
            w.destroy()
        tk.Label(self.main_frame, text="Correo Quotex:", bg=BG, fg=FG, font=FONT).grid(row=0, column=0, sticky="w")
        self.correo_entry = tk.Entry(self.main_frame, bg=ACCENT, fg=FG, insertbackground=FG, font=FONT, width=35, relief="flat")
        self.correo_entry.grid(row=0, column=1, pady=7)
        tk.Label(self.main_frame, text="Contraseña:", bg=BG, fg=FG, font=FONT).grid(row=1, column=0, sticky="w")
        self.pass_entry = tk.Entry(self.main_frame, show="*", bg=ACCENT, fg=FG, insertbackground=FG, font=FONT, width=35, relief="flat")
        self.pass_entry.grid(row=1, column=1, pady=7)
        tk.Label(self.main_frame, text="Modo:", bg=BG, fg=FG, font=FONT).grid(row=2, column=0, sticky="w")
        modo_cb = ttk.Combobox(self.main_frame, textvariable=self.modo_cuenta, values=["REAL", "DEMO"], state="readonly", font=FONT, width=13)
        modo_cb.grid(row=2, column=1, sticky="w", pady=7)
        tk.Label(self.main_frame, text="Monto por operación:", bg=BG, fg=FG, font=FONT).grid(row=3, column=0, sticky="w")
        self.monto_entry = tk.Entry(self.main_frame, textvariable=self.monto, bg=ACCENT, fg=FG, font=FONT, width=14, relief="flat")
        self.monto_entry.grid(row=3, column=1, pady=7, sticky="w")
        btn_login = tk.Button(self.main_frame, text="Entrar", font=FONT, bg=BTN, fg=FG, command=self.set_credentials, relief="flat")
        btn_login.grid(row=4, column=0, columnspan=2, pady=16)
        self.main_frame.bind("<Return>", lambda e: self.set_credentials())

    def set_credentials(self):
        correo = self.correo_entry.get().strip()
        contrasena = self.pass_entry.get().strip()
        modo = self.modo_cuenta.get().strip().upper()
        monto = self.monto.get().strip()
        if not correo or not contrasena or not modo or not monto:
            themed_showerror("Datos faltantes", "Debes ingresar todos los datos.", self.root)
            return
        try:
            float(monto)
        except Exception:
            themed_showerror("Monto incorrecto", "Ingresa un monto válido (ej: 10)", self.root)
            return
        self.correo = correo
        self.contrasena = contrasena
        self.modo_cuenta.set(modo)
        self.monto.set(monto)
        self.build_main_interface()
        self.log_msg("[Quotex] Conectando...")

        # ----------- Cambia aquí: (autenticación Quotex con ventana 2FA) -----------
        import builtins
        from quotexapi.stable_api import Quotex
        self.quotex = Quotex(
            email=self.correo,
            password=self.contrasena,
            lang="es"
        )
        original_input = builtins.input

        def custom_input(prompt=""):
            self.log_msg("[Quotex] Solicitud 2FA: " + prompt)
            code = themed_askstring("Código 2FA Quotex", prompt, self.root)
            return code or ""

        builtins.input = custom_input
        try:
            loop = self.loop
            ok, msg = loop.run_until_complete(self.quotex.connect())
        finally:
            builtins.input = original_input

        if not ok:
            themed_showerror("Login Quotex", f"Error conectando: {msg}", self.root)
            self.log_msg(f"[Quotex] ❌ Error de conexión: {msg}")
            return
        else:
            self.log_msg(f"[Quotex] Login correcto: {msg}")


    def build_main_interface(self):
        for w in self.main_frame.winfo_children():
            w.destroy()
        tk.Label(self.main_frame, text=f"Correo: {self.correo}", bg=BG, fg=FG, font=FONT).grid(row=0, column=0, sticky="w")
        tk.Label(self.main_frame, text="Status:", bg=BG, fg=FG, font=FONT).grid(row=1, column=0, sticky="w")
        self.status_lbl = tk.Label(self.main_frame, textvariable=self.status, bg=BG, fg="#c05a5a", font=FONT)
        self.status_lbl.grid(row=1, column=1, sticky="w")
        self.log = scrolledtext.ScrolledText(self.main_frame, height=16, width=70, font=FONT, bg=ACCENT, fg=FG, insertbackground=FG, relief="flat")
        self.log.grid(row=2, column=0, columnspan=4, padx=5, pady=14)
        self.log.config(state="disabled")
        self.btn_autorizar = tk.Button(self.main_frame, text="Solicitar acceso", font=FONT, bg=BTN, fg=FG, command=self.thread_autorizar, width=15, relief="flat")
        self.btn_autorizar.grid(row=3, column=0, pady=8)
        self.btn_iniciar = tk.Button(self.main_frame, text="Iniciar recepción", font=FONT, bg=BTN, fg=FG, command=self.thread_iniciar_receiver, width=15, state="disabled", relief="flat")
        self.btn_iniciar.grid(row=3, column=1, pady=8)
        self.btn_detener = tk.Button(self.main_frame, text="Detener", font=FONT, bg=BTN, fg=FG, command=self.detener_receiver, width=13, relief="flat")
        self.btn_detener.grid(row=3, column=2, pady=8)
        self.btn_regresar = tk.Button(self.main_frame, text="Regresar", font=FONT, bg=BTN, fg=FG, command=self.regresar_login, width=13, relief="flat")
        self.btn_regresar.grid(row=3, column=3, pady=8)
        self.btn_chatid = tk.Button(self.main_frame, text="Obtener mi chat_id", font=FONT, bg=BTN, fg=FG, command=self.thread_obtener_chatid, width=17, relief="flat")
        self.btn_chatid.grid(row=4, column=0, pady=8)
        self.running_receiver = False
        self.stop_event.clear()

    def log_msg(self, msg):
        self.log.config(state="normal")
        self.log.insert(tk.END, msg + "\n")
        self.log.see(tk.END)
        self.log.config(state="disabled")

    def thread_autorizar(self):
        self.btn_autorizar.config(state="disabled")
        t = threading.Thread(target=self.autorizar, daemon=True)
        t.start()

    def autorizar(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self.pedir_autorizacion())

    async def pedir_autorizacion(self):
        phone = themed_askstring("Teléfono", "Introduce tu número de Telegram (ej: +521234567890):", self.root)
        if not phone:
            self.status.set("Teléfono requerido.")
            self.btn_autorizar.config(state="normal")
            return
        self.client = TelegramClient(session, api_id, api_hash, loop=self.loop)
        await self.client.connect()
        if not await self.client.is_user_authorized():
            try:
                await self.client.send_code_request(phone)
                code = themed_askstring("Código", "Introduce el código recibido en Telegram:", self.root)
                if not code:
                    self.status.set("Código requerido.")
                    self.btn_autorizar.config(state="normal")
                    return
                try:
                    await self.client.sign_in(phone, code)
                except SessionPasswordNeededError:
                    password = themed_askstring("Contraseña 2FA", "Introduce tu contraseña de Telegram:", self.root, show='*')
                    if not password:
                        self.status.set("Contraseña requerida.")
                        self.btn_autorizar.config(state="normal")
                        return
                    await self.client.sign_in(password=password)
            except (PhoneCodeInvalidError, PhoneCodeExpiredError):
                themed_showerror("Error", "El código de Telegram es incorrecto o expiró.", self.root)
                self.btn_autorizar.config(state="normal")
                return
        await self.client.send_message(BOT_ADMIN, f"/acceso {self.correo}")
        self.status.set("Esperando autorización del admin...")
        self.log_msg("[SEC] Solicitando autorización al admin...")
        autorizado = False
        for i in range(30):
            async for msg in self.client.iter_messages(BOT_ADMIN, limit=5):
                if f"ACCESO_{self.correo}" in msg.text:
                    respuesta = msg.text.split(":")[1].strip().upper()
                    self.log_msg(f"[SEC] Respuesta del admin: {respuesta}")
                    autorizado = respuesta == "YES"
                    break
            if autorizado:
                break
            await asyncio.sleep(2)
        if autorizado:
            self.authorized = True
            self.status.set("Autorizado. Listo para recibir señales.")
            self.btn_iniciar.config(state="normal")
            self.log_msg("✅ Usuario autorizado por el admin. Listo para recibir señales.")
        else:
            self.status.set("No autorizado.")
            self.log_msg("⛔️ No autorizado. Solicita acceso al admin.")
            self.btn_autorizar.config(state="normal")
            await self.client.disconnect()

    def thread_iniciar_receiver(self):
        if self.running_receiver:
            return
        self.running_receiver = True
        self.stop_event.clear()
        self.btn_iniciar.config(state="disabled")
        t = threading.Thread(target=self.iniciar_receiver, daemon=True)
        t.start()

    def iniciar_receiver(self):
        try:
            asyncio.set_event_loop(self.loop)
            self.loop.run_until_complete(self.main_receiver())
        except Exception as e:
            self.log_msg(f"[Receiver] Error al iniciar: {e}")

    async def main_receiver(self):
        modo = self.modo_cuenta.get().strip().upper()
        self.status.set(f"Modo: {modo} | Esperando señales...")
        self.log_msg(f"✅ Usuario autorizado. Esperando señales en modo {modo}...")
        @self.client.on(events.NewMessage)
        async def handler(event):
            if self.stop_event.is_set():
                return
            if self._esperando_resultado:
                self.log_msg("⏳ Esperando resultado, ignorando señal nueva...")
                return
            msg = event.text.strip()
            if "|" in msg:
                try:
                    asset, direction, _monto, duracion = msg.split("|")
                    self.log_msg(f"\n--- SEÑAL RECIBIDA ---\n{asset=} {direction=} {duracion=}\n[MONTO USUARIO] {self.monto.get()} | [MODO] {self.modo_cuenta.get()}")
                    self._esperando_resultado = True
                    await self.operar_quotex(asset, direction, self.monto.get(), duracion)
                    await asyncio.sleep(5)  # Esperar 5 segundos extras antes de aceptar nueva señal
                    self._esperando_resultado = False
                except Exception as e:
                    self.log_msg(f"[Receiver] Error procesando señal: {e}")
                    self._esperando_resultado = False
            else:
                self.log_msg(f"[Receiver] Mensaje recibido (ignorado): {msg}")
        try:
            await self.client.run_until_disconnected()
        except Exception as e:
            self.log_msg(f"[Receiver] Error: {e}")

    async def operar_quotex(self, asset, direction, monto, duracion):
        modo = self.modo_cuenta.get().strip().upper()
        quotex = Quotex(
            email=self.correo,
            password=self.contrasena,
            lang="es"
        )
        saldo_inicial = None
        saldo_final = None
        try:
            ok, msg = await quotex.connect()
            if not ok:
                self.log_msg(f"[Quotex] ❌ Error de conexión: {msg}")
                return
            seleccionar_cuenta(quotex, modo)
            self.log_msg(f"[Quotex] Modo {'REAL' if modo == 'REAL' else 'DEMO'} seleccionado.")
            saldo_inicial = await quotex.get_balance()
            asset_name, asset_data = await quotex.get_available_asset(asset, force_open=True)
            if asset_data and asset_data[2]:
                status, buy_info = await quotex.buy(float(monto), asset_name, direction, int(duracion))
                if status:
                    self.log_msg(f"[Quotex] Operación enviada: {asset} {direction} {monto} {duracion}. Info: {buy_info}")
                    op_id = buy_info.get("id")
                    if op_id:
                        for s in range(int(duracion), 0, -1):
                            if self.stop_event.is_set():
                                self.log_msg("[Quotex] Operación detenida por usuario antes de resultado.")
                                return
                            await asyncio.sleep(1)
                        resultado = await quotex.check_win(op_id)
                        saldo_final = await quotex.get_balance()
                        ganancia = saldo_final - saldo_inicial if saldo_inicial is not None and saldo_final is not None else 0.0
                        res_txt = "✅ GANADA" if resultado else "❌ PERDIDA" if resultado is not None else "❓ DESCONOCIDO"
                        self.log_msg(f"[Quotex] Resultado: {res_txt}\nGanancia neta: {ganancia:.2f} (Saldo inicial: {saldo_inicial:.2f} → Final: {saldo_final:.2f})")

                        # --- Notifica al admin ---
                        try:
                            msj_result = f"RESULT|{self.correo}|{ganancia:.2f}|{saldo_inicial:.2f}|{saldo_final:.2f}|{op_id}"
                            if self.client:
                                if not self.client.is_connected():
                                    await self.client.connect()
                                if await self.client.is_user_authorized():
                                    await self.client.send_message(BOT_ADMIN, msj_result)
                                    self.log_msg(f"[Receiver] Resultado enviado al admin:\n{msj_result}")
                                else:
                                    self.log_msg("[Receiver] No autorizado para enviar mensaje al admin.")
                            else:
                                self.log_msg("[Receiver] Cliente de Telegram no inicializado.")
                        except Exception as e:
                            self.log_msg(f"[Receiver] No se pudo notificar al admin: {e}")
                else:
                    self.log_msg(f"[Quotex] ❌ Error al comprar: {buy_info}")
            else:
                self.log_msg(f"[Quotex] ❌ El activo {asset} no está disponible.")
        except Exception as e:
            self.log_msg(f"[Quotex] Excepción: {e}")
        finally:
            await quotex.close()


    def detener_receiver(self):
        if not self.running_receiver:
            return
        self.running_receiver = False
        self.stop_event.set()
        self.status.set("Recepción detenida")
        self.log_msg("[SEC] Recepción detenida por el usuario.")
        if self.client and self.client.is_connected():
            fut = asyncio.run_coroutine_threadsafe(self.client.disconnect(), self.loop)
            try:
                fut.result(timeout=7)
            except Exception:
                pass
        self.btn_iniciar.config(state="normal")

    def regresar_login(self):
        self.detener_receiver()
        self.correo = None
        self.contrasena = None
        self.authorized = False
        self.client = None
        self.monto.set("10")
        self.modo_cuenta.set("REAL")
        self.status.set("Desconectado")
        if os.path.isfile(self.telegram_session_file):
            try:
                os.remove(self.telegram_session_file)
            except Exception:
                pass
        self.build_login_screen()

    def thread_obtener_chatid(self):
        t = threading.Thread(target=self.obtener_chatid, daemon=True)
        t.start()

    def obtener_chatid(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        client = TelegramClient("get_chat_id_session", api_id, api_hash, loop=loop)
        async def do_login():
            await client.connect()
            if not await client.is_user_authorized():
                phone = themed_askstring("Teléfono", "Introduce tu número de Telegram (ej: +521234567890):", self.root)
                if not phone:
                    return
                try:
                    await client.send_code_request(phone)
                    code = themed_askstring("Código", "Introduce el código que te llegó por Telegram:", self.root)
                    if not code:
                        return
                    try:
                        await client.sign_in(phone, code)
                    except SessionPasswordNeededError:
                        password = themed_askstring("Contraseña", "Esta cuenta tiene 2FA. Introduce la contraseña de Telegram:", self.root, show='*')
                        if not password:
                            return
                        await client.sign_in(password=password)
                except (PhoneCodeInvalidError, PhoneCodeExpiredError):
                    themed_showerror("Error", "El código de Telegram es incorrecto o expiró.", self.root)
                    return
            me = await client.get_me()
            info = f"Nombre: {me.first_name} {me.last_name or ''}\nUsername: @{me.username}\nID numérico (chat_id): {me.id}"
            themed_showinfo("Tu información de Telegram", info, self.root)
            await client.disconnect()
        loop.run_until_complete(do_login())

    def on_close(self):
        try:
            self.detener_receiver()
            if os.path.isfile(self.telegram_session_file):
                try:
                    os.remove(self.telegram_session_file)
                except Exception:
                    pass
        except Exception:
            pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    style = ttk.Style()
    style.theme_use('clam')
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("TButton", background=BTN, foreground=FG)
    app = QuotexReceiverGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()
