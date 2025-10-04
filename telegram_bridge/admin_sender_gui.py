import os
import configparser
import csv
import asyncio
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from telethon import TelegramClient, events, errors

# --- CONFIG TELEGRAM ADMIN ---
api_id = 28154453
api_hash = 'ed76bb02a01518d276c6310eaa6aab2f'
session = 'admin_sender_gui'

BG = "#181818"
FG = "#f1f1f1"
ACCENT = "#232323"
BTN = "#333"
FONT = ("Segoe UI", 11)

USUARIOS_PATH = os.path.join(os.path.dirname(__file__), "usuarios.ini")

def obtener_usuarios():
    users_cfg = configparser.ConfigParser()
    if os.path.exists(USUARIOS_PATH):
        users_cfg.read(USUARIOS_PATH)
    return users_cfg

def guardar_usuarios(cfg):
    with open(USUARIOS_PATH, "w") as f:
        cfg.write(f)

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

class AdminPanel(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Admin - Gestión de Usuarios")
        self.configure(bg=BG)
        self.geometry("520x360")
        self.minsize(520, 340)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Tema oscuro
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TLabel", background=BG, foreground=FG, font=FONT)
        style.configure("TButton", background=BTN, foreground=FG, font=FONT)
        style.configure("TCombobox", fieldbackground=ACCENT, background=BG, foreground=FG, font=FONT)
        style.map('TCombobox', fieldbackground=[('readonly', ACCENT)], background=[('readonly', BG)], foreground=[('readonly', FG)])

        self.users_cfg = obtener_usuarios()
        self.usuarios = self.users_cfg.sections()

        self.client = None  # Telegram client
        self.loop = asyncio.new_event_loop()
        self._telethon_thread = threading.Thread(target=self.run_telethon_auth, daemon=True)
        self._telethon_thread.start()
        self.telegram_logged_in = threading.Event() # To wait for login

        self.build_gui()
        self.refrescar_usuarios()

    def build_gui(self):
        tk.Label(self, text="Usuario:", bg=BG, fg=FG, font=FONT).grid(row=0, column=0, padx=7, pady=7, sticky="w")
        self.usuario_cb = ttk.Combobox(self, values=self.usuarios, state="readonly", font=FONT, width=21)
        self.usuario_cb.grid(row=0, column=1, padx=5, pady=7, sticky="w")
        self.usuario_cb.bind("<<ComboboxSelected>>", self.mostrar_info_usuario)
        tk.Button(self, text="Refrescar", bg=BTN, fg=FG, font=FONT, command=self.refrescar_usuarios, relief="flat", width=10).grid(row=0, column=2, padx=5, pady=7)
        tk.Button(self, text="Agregar usuario", bg=BTN, fg=FG, font=FONT, command=self.agregar_usuario, relief="flat", width=15).grid(row=1, column=0, pady=3)
        tk.Button(self, text="Editar usuario", bg=BTN, fg=FG, font=FONT, command=self.editar_usuario, relief="flat", width=15).grid(row=1, column=1, pady=3)
        tk.Button(self, text="Borrar usuario", bg=BTN, fg=FG, font=FONT, command=self.borrar_usuario, relief="flat", width=15).grid(row=1, column=2, pady=3)
        tk.Button(self, text="Pegar chat_id", bg=BTN, fg=FG, font=FONT, command=self.pegar_chat_id, relief="flat", width=15).grid(row=2, column=0, pady=3)
        tk.Button(self, text="Cerrar", bg="#8e2121", fg="#f7e6e6", font=FONT, command=self.on_close, relief="flat", width=15).grid(row=2, column=2, pady=3)
        self.info_txt = tk.Text(self, height=7, width=55, bg=ACCENT, fg=FG, insertbackground=FG, font=FONT, relief="flat")
        self.info_txt.grid(row=4, column=0, columnspan=3, padx=10, pady=15)
        self.info_txt.config(state="disabled")

    def refrescar_usuarios(self):
        self.users_cfg = obtener_usuarios()
        self.usuarios = self.users_cfg.sections()
        self.usuario_cb["values"] = self.usuarios
        if self.usuarios:
            self.usuario_cb.current(0)
        self.mostrar_info_usuario()

    def mostrar_info_usuario(self, event=None):
        nombre = self.usuario_cb.get()
        self.info_txt.config(state="normal")
        self.info_txt.delete(1.0, tk.END)
        if nombre:
            datos = self.users_cfg[nombre]
            for k, v in datos.items():
                self.info_txt.insert(tk.END, f"{k}: {v}\n")
        self.info_txt.config(state="disabled")

    def agregar_usuario(self):
        nombre = simpledialog.askstring("Nombre del usuario", "Usuario (sin espacios):", parent=self)
        if not nombre:
            return
        if ' ' in nombre or not nombre.isalnum():
            themed_showerror("Error", "Usuario inválido. Usa solo letras o números, sin espacios.", self)
            return
        correo = simpledialog.askstring("Correo", "Correo:", parent=self)
        contrasena = simpledialog.askstring("Contraseña", "Contraseña:", parent=self, show="*")
        chat_id = simpledialog.askstring("chat_id (opcional)", "Pega aquí el chat_id (o deja vacío):", parent=self)
        activo = simpledialog.askstring("Activo", "¿Activo? (yes/no):", parent=self, initialvalue="yes")
        comision = simpledialog.askstring("Comisión (%)", "¿Porcentaje de ganancia para admin? (ej: 10):", parent=self, initialvalue="10")
        self.users_cfg[nombre] = {
            "correo": correo or "",
            "contrasena": contrasena or "",
            "chat_id": chat_id or "",
            "activo": activo or "yes",
            "comision_admin": comision or "10"
        }
        guardar_usuarios(self.users_cfg)
        self.refrescar_usuarios()
        themed_showinfo("Listo", f"Usuario {nombre} agregado.", self)

    def editar_usuario(self):
        nombre = self.usuario_cb.get()
        if not nombre:
            return
        datos = self.users_cfg[nombre]
        correo = simpledialog.askstring("Correo", "Correo:", parent=self, initialvalue=datos.get("correo", ""))
        contrasena = simpledialog.askstring("Contraseña", "Contraseña:", parent=self, show="*", initialvalue=datos.get("contrasena", ""))
        chat_id = simpledialog.askstring("chat_id", "chat_id:", parent=self, initialvalue=datos.get("chat_id", ""))
        activo = simpledialog.askstring("Activo", "¿Activo? (yes/no):", parent=self, initialvalue=datos.get("activo", "yes"))
        comision = simpledialog.askstring("Comisión (%)", "Porcentaje de ganancia para admin:", parent=self, initialvalue=datos.get("comision_admin", "10"))
        self.users_cfg[nombre] = {
            "correo": correo or "",
            "contrasena": contrasena or "",
            "chat_id": chat_id or "",
            "activo": activo or "yes",
            "comision_admin": comision or "10"
        }
        guardar_usuarios(self.users_cfg)
        themed_showinfo("Editado", f"Usuario {nombre} editado.", self)
        self.refrescar_usuarios()

    def borrar_usuario(self):
        nombre = self.usuario_cb.get()
        if not nombre:
            return
        if messagebox.askyesno("Borrar", f"¿Borrar usuario {nombre}?", parent=self):
            self.users_cfg.remove_section(nombre)
            guardar_usuarios(self.users_cfg)
            self.refrescar_usuarios()
            themed_showinfo("Borrado", f"Usuario {nombre} borrado.", self)

    def pegar_chat_id(self):
        nombre = self.usuario_cb.get()
        if not nombre:
            return
        chat_id = simpledialog.askstring("chat_id", "Pega el chat_id del usuario (te lo debe enviar por Telegram):", parent=self)
        if chat_id:
            self.users_cfg[nombre]["chat_id"] = chat_id
            guardar_usuarios(self.users_cfg)
            self.refrescar_usuarios()
            themed_showinfo("Listo", f"chat_id pegado para {nombre}.", self)

    def run_telethon_auth(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self.telethon_autorizador_main())

    async def telethon_autorizador_main(self):
        self.client = TelegramClient(session, api_id, api_hash, loop=self.loop)
        await self.client.connect()
        # --- Login: solo si es necesario
        if not await self.client.is_user_authorized():
            phone = None
            while not phone:
                phone = themed_askstring("Número de teléfono", "Introduce tu número de Telegram (ej: +521234567890):", self)
                if phone is None:
                    themed_showerror("Inicio requerido", "Debes iniciar sesión para usar el panel.", self)
                    self.quit(); os._exit(0)
                    return
            try:
                await self.client.send_code_request(phone)
                code = None
                while not code:
                    code = themed_askstring("Código recibido", "Introduce el código que te llegó por Telegram:", self)
                    if code is None:
                        themed_showerror("Inicio requerido", "Debes ingresar el código.", self)
                        self.quit(); os._exit(0)
                        return
                try:
                    await self.client.sign_in(phone, code)
                except errors.SessionPasswordNeededError:
                    password = None
                    while not password:
                        password = themed_askstring("Contraseña 2FA", "Introduce tu contraseña de Telegram:", self, show='*')
                        if password is None:
                            themed_showerror("2FA requerido", "Debes ingresar tu contraseña de Telegram.", self)
                            self.quit(); os._exit(0)
                            return
                    await self.client.sign_in(password=password)
            except Exception as e:
                themed_showerror("Error de inicio de sesión", str(e), self)
                self.quit(); os._exit(0)
                return
        # --- Handler de autorización
        @self.client.on(events.NewMessage)
        async def handler(event):
            txt = event.text.strip()
            if txt.lower().startswith("/acceso "):
                correo = txt.split(" ", 1)[1].strip().lower()
                cfg = obtener_usuarios()
                autorizado = False
                for nombre in cfg.sections():
                    if cfg[nombre].get("correo", "").replace(" ", "").lower() == correo:
                        autorizado = cfg[nombre].get("activo", "yes").lower() == "yes"
                        break
                respuesta = f"ACCESO_{correo}: {'YES' if autorizado else 'NO'}"
                await event.reply(respuesta)
            # Handler para resultados de operaciones

            if txt.startswith("RESULT|"):
                try:
                    # Formato: RESULT|usuario|ganancia|saldo_inicial|saldo_final|op_id
                    parts = txt.split("|")
                    if len(parts) < 6:
                        await event.reply("Formato de resultado incorrecto. Usa: RESULT|usuario|ganancia|saldo_inicial|saldo_final|op_id")
                        return
                    usuario, ganancia, saldo_ini, saldo_fin, op_id = parts[1:6]
                    cfg = obtener_usuarios()
                    if usuario not in cfg:
                        await event.reply("Usuario no encontrado en admin.")
                        return
                    comision = float(cfg[usuario].get("comision_admin", "10"))
                    ganancia = float(ganancia)
                    saldo_ini = float(saldo_ini)
                    saldo_fin = float(saldo_fin)
                    mi_ganancia = round(ganancia * comision / 100, 2)
                    msj = (f"Resultado recibido de {usuario} (op #{op_id}):\n"
                           f"Ganancia cliente: ${ganancia:.2f}\n"
                           f"Saldo inicial: ${saldo_ini:.2f}\n"
                           f"Saldo final: ${saldo_fin:.2f}\n"
                           f"Comisión admin: {comision:.2f}% -> **${mi_ganancia:.2f}**\n")
                    print(msj)
                    # ---- CREA/CARGA CSV ----
                    archivo_resultado = os.path.join("data", "resultados_remotos.csv")
                    # --- PARCHE: Siempre crea carpeta y archivo con encabezado si no existe ---
                    try:
                        os.makedirs(os.path.dirname(archivo_resultado), exist_ok=True)
                        campos = ["usuario", "ganancia", "saldo_ini", "saldo_fin", "op_id"]
                        archivo_nuevo = not os.path.exists(archivo_resultado) or os.path.getsize(archivo_resultado) == 0
                        with open(archivo_resultado, "a", newline="") as f:
                            writer = csv.DictWriter(f, fieldnames=campos)
                            if archivo_nuevo:
                                writer.writeheader()
                            writer.writerow({
                                "usuario": usuario,
                                "ganancia": ganancia,
                                "saldo_ini": saldo_ini,
                                "saldo_fin": saldo_fin,
                                "op_id": op_id
                            })
                        print(f"Resultado guardado en {archivo_resultado}")
                    except Exception as e:
                        print("Error al crear el archivo CSV de resultados:", e)
                        await event.reply(f"Error al guardar CSV: {e}")
                        return

                    themed_showinfo("Resultado operación", msj, self)
                    await event.reply(f"Resultado registrado. Comisión admin: ${mi_ganancia:.2f}")
                except Exception as e:
                    print("Error procesando resultado:", e)
                    await event.reply("Error procesando resultado: " + str(e))

        await self.client.run_until_disconnected()

    def on_close(self):
        self.destroy()
        os._exit(0)

if __name__ == "__main__":
    app = AdminPanel()
    app.mainloop()
