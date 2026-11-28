import csv
import ctypes
import os
import sys
import threading
import traceback

# Desactiva Numba JIT antes de importar librosa (desde predecir.py)
os.environ["NUMBA_DISABLE_JIT"] = "1"

# Evita cierres silenciosos al compilar sin consola en Windows
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

if os.name == "nt":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

try:
    import winsound
except ImportError:
    winsound = None

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk
from predecir import diagnosticar, ruta_recurso


def es_wav_valido(ruta):
    """Verifica la cabecera binaria RIFF/WAVE del archivo seleccionado."""
    try:
        with open(ruta, "rb") as f:
            cabecera = f.read(12)
        return len(cabecera) == 12 and cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WAVE"
    except OSError:
        return False


class AplicacionVentilador(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Diagnóstico Acústico de Ventilador")
        ruta_ico = ruta_recurso("icono.ico")
        if os.path.exists(ruta_ico):
            self.iconbitmap(ruta_ico)
        self.geometry("780x740")
        self.minsize(680, 620)
        self.configure(bg="#f1f5f9")

        self.ruta_audio = None
        self._img_matriz = None
        self._analizando = False

        self._configurar_estilos()
        self._construir_interfaz()
        self.mostrar_vista("predecir")
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar)

    def _configurar_estilos(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure(
            "Treeview",
            background="#ffffff",
            foreground="#1e293b",
            rowheight=28,
            fieldbackground="#ffffff",
            font=("Segoe UI", 10),
        )
        estilo.configure(
            "Treeview.Heading",
            background="#f8fafc",
            foreground="#475569",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
        )

    def _construir_interfaz(self):
        # Contenedor principal centrado
        area = tk.Frame(self, bg="#f1f5f9")
        area.pack(fill="both", expand=True, padx=24, pady=(20, 8))

        self.tarjeta = tk.Frame(
            area, bg="#ffffff", highlightbackground="#e2e8f0", highlightthickness=1
        )
        self.tarjeta.pack(fill="both", expand=True)

        interno = tk.Frame(self.tarjeta, bg="#ffffff")
        interno.pack(fill="both", expand=True, padx=24, pady=20)

        # Barra de pestañas
        barra_nav = tk.Frame(interno, bg="#f1f5f9", padx=4, pady=4)
        barra_nav.pack(fill="x", pady=(0, 18))
        barra_nav.columnconfigure(0, weight=1)
        barra_nav.columnconfigure(1, weight=1)

        self.btn_tab_predecir = tk.Button(
            barra_nav,
            text="Predecir audio",
            font=("Segoe UI", 10, "bold"),
            bd=0,
            pady=8,
            cursor="hand2",
            command=lambda: self.mostrar_vista("predecir"),
        )
        self.btn_tab_predecir.grid(row=0, column=0, sticky="ew", padx=(0, 3))

        self.btn_tab_resultados = tk.Button(
            barra_nav,
            text="Resultados y Matriz",
            font=("Segoe UI", 10, "bold"),
            bd=0,
            pady=8,
            cursor="hand2",
            command=lambda: self.mostrar_vista("resultados"),
        )
        self.btn_tab_resultados.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        # Contenedor de vistas
        self.marco_predecir = tk.Frame(interno, bg="#ffffff")
        self.marco_resultados = tk.Frame(interno, bg="#ffffff")

        self._construir_vista_predecir()
        self._construir_vista_resultados()

        # Pie de página fijo inferior
        pie = tk.Frame(self, bg="#f1f5f9")
        pie.pack(fill="x", side="bottom", padx=24, pady=(0, 12))

        tk.Label(
            pie,
            text="v1.0 Release",
            bg="#f1f5f9",
            fg="#64748b",
            font=("Segoe UI", 9),
        ).pack(side="left")

        derecha = tk.Frame(pie, bg="#f1f5f9")
        derecha.pack(side="right")

        tk.Label(
            derecha,
            text="Supported by Gemini",
            bg="#f1f5f9",
            fg="#475569",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 5))

        canvas_logo = tk.Canvas(
            derecha, width=18, height=18, bg="#f1f5f9", highlightthickness=0
        )
        canvas_logo.pack(side="left")
        # Estrella de 4 puntas estilo Gemini
        puntos = [
            17, 9, 15.3, 9.5, 11.8, 11.8, 9.5, 15.3,
            9, 17, 8.5, 15.3, 6.2, 11.8, 2.7, 9.5,
            1, 9, 2.7, 8.5, 6.2, 6.2, 8.5, 2.7,
            9, 1, 9.5, 2.7, 11.8, 6.2, 15.3, 8.5,
        ]
        canvas_logo.create_polygon(puntos, fill="#4285F4", outline="#9B72CB", width=1)

    def _construir_vista_predecir(self):
        v = self.marco_predecir

        tk.Label(
            v,
            text="Análisis de Audio",
            bg="#ffffff",
            fg="#0f172a",
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            v,
            text="Selecciona un archivo .wav (mínimo 1 segundo) para comprobar si el ventilador funciona normal o presenta fallas.",
            bg="#ffffff",
            fg="#64748b",
            font=("Segoe UI", 10),
            anchor="w",
            wraplength=660,
            justify="left",
        ).pack(fill="x", pady=(4, 16))

        # Zona de selección de archivo
        caja = tk.Frame(
            v, bg="#f8fafc", highlightbackground="#cbd5e1", highlightthickness=1
        )
        caja.pack(fill="x", pady=(0, 14))

        fila_archivo = tk.Frame(caja, bg="#f8fafc")
        fila_archivo.pack(fill="x", padx=14, pady=14)

        tk.Button(
            fila_archivo,
            text="Seleccionar archivo .wav",
            bg="#e2e8f0",
            fg="#1e293b",
            activebackground="#cbd5e1",
            font=("Segoe UI", 10, "bold"),
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
            command=self._seleccionar_audio,
        ).pack(side="left")

        self.lbl_archivo = tk.Label(
            fila_archivo,
            text="Ningún archivo seleccionado",
            bg="#f8fafc",
            fg="#64748b",
            font=("Segoe UI", 10),
            anchor="w",
        )
        self.lbl_archivo.pack(side="left", fill="x", expand=True, padx=(12, 8))

        if winsound is not None:
            self.btn_play = tk.Button(
                fila_archivo,
                text="▶ Escuchar",
                bg="#ffffff",
                fg="#2563eb",
                font=("Segoe UI", 9, "bold"),
                bd=1,
                relief="solid",
                padx=10,
                pady=5,
                cursor="hand2",
                state="disabled",
                command=self._reproducir_audio,
            )
            self.btn_play.pack(side="right")

            self.btn_stop = tk.Button(
                fila_archivo,
                text="■",
                bg="#ffffff",
                fg="#475569",
                font=("Segoe UI", 9, "bold"),
                bd=1,
                relief="solid",
                padx=8,
                pady=5,
                cursor="hand2",
                state="disabled",
                command=self._detener_audio,
            )
            self.btn_stop.pack(side="right", padx=(0, 4))

        # Botón analizar
        self.btn_analizar = tk.Button(
            v,
            text="Analizar audio",
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            disabledforeground="#ffffff",
            font=("Segoe UI", 11, "bold"),
            bd=0,
            pady=11,
            cursor="hand2",
            command=self._iniciar_analisis,
        )
        self.btn_analizar.pack(fill="x")

        # Contenedor dinámico para el diagnóstico
        self.contenedor_resultado = tk.Frame(v, bg="#ffffff")
        self.contenedor_resultado.pack(fill="x", pady=(18, 0))

    def _construir_vista_resultados(self):
        v = self.marco_resultados

        tk.Label(
            v,
            text="Evaluación del Entrenamiento",
            bg="#ffffff",
            fg="#0f172a",
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            v,
            text="Comparativa de modelos evaluados en entrenar.py y matriz de confusión del clasificador seleccionado.",
            bg="#ffffff",
            fg="#64748b",
            font=("Segoe UI", 10),
            anchor="w",
        ).pack(fill="x", pady=(4, 12))

        # Tabla de resultados.csv
        ruta_csv = ruta_recurso("resultados.csv")
        if os.path.exists(ruta_csv):
            try:
                with open(ruta_csv, mode="r", encoding="utf-8-sig", newline="") as f:
                    lector = csv.DictReader(f)
                    columnas = lector.fieldnames or []
                    filas = list(lector)

                mejor_modelo = None
                if filas and "F1" in columnas:
                    mejor_modelo = max(filas, key=lambda r: float(r["F1"])).get("Modelo")

                tk.Label(
                    v,
                    text="Tabla comparativa de modelos",
                    bg="#ffffff",
                    fg="#1e293b",
                    font=("Segoe UI", 11, "bold"),
                    anchor="w",
                ).pack(fill="x", pady=(4, 6))

                tabla = ttk.Treeview(
                    v, columns=columnas, show="headings", height=max(2, len(filas))
                )
                tabla.tag_configure("ganador", background="#ecfdf5", foreground="#065f46")

                for col in columnas:
                    tabla.heading(col, text=col)
                    ancho = 200 if col == "Modelo" else 100
                    tabla.column(col, width=ancho, anchor="w" if col == "Modelo" else "center")

                for fila in filas:
                    es_mejor = fila.get("Modelo") == mejor_modelo
                    valores = []
                    for col in columnas:
                        val = fila[col]
                        if col == "Modelo" and es_mejor:
                            val = f"{val}  [Mejor F1]"
                        valores.append(val)
                    tabla.insert("", "end", values=valores, tags=("ganador",) if es_mejor else ())

                tabla.pack(fill="x", pady=(0, 14))
            except Exception as e:
                self._crear_alerta(v, "error", f"No se pudo leer resultados.csv: {e}")
        else:
            self._crear_alerta(
                v, "error", "No se encontró 'resultados.csv' dentro de la aplicación."
            )

        # Imagen de matriz_confusion.png
        tk.Label(
            v,
            text="Matriz de confusión",
            bg="#ffffff",
            fg="#1e293b",
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(4, 6))

        ruta_img = ruta_recurso("matriz_confusion.png")
        if os.path.exists(ruta_img):
            try:
                img = Image.open(ruta_img)
                filtro = getattr(Image, "Resampling", Image).LANCZOS
                img.thumbnail((540, 320), filtro)
                self._img_matriz = ImageTk.PhotoImage(img)

                marco_img = tk.Frame(
                    v, bg="#f8fafc", highlightbackground="#e2e8f0", highlightthickness=1
                )
                marco_img.pack(fill="both", expand=True)
                tk.Label(marco_img, image=self._img_matriz, bg="#f8fafc").pack(pady=10)
            except Exception as e:
                self._crear_alerta(v, "error", f"No se pudo cargar la matriz: {e}")
        else:
            self._crear_alerta(
                v, "error", "No se encontró 'matriz_confusion.png' dentro de la aplicación."
            )

    def mostrar_vista(self, vista):
        self.marco_predecir.pack_forget()
        self.marco_resultados.pack_forget()

        if vista == "predecir":
            self.marco_predecir.pack(fill="both", expand=True)
            self.btn_tab_predecir.configure(bg="#2563eb", fg="#ffffff")
            self.btn_tab_resultados.configure(bg="#f1f5f9", fg="#475569")
        else:
            self.marco_resultados.pack(fill="both", expand=True)
            self.btn_tab_resultados.configure(bg="#2563eb", fg="#ffffff")
            self.btn_tab_predecir.configure(bg="#f1f5f9", fg="#475569")

    def _seleccionar_audio(self):
        ruta = filedialog.askopenfilename(
            title="Seleccionar grabación de ventilador",
            filetypes=[("Archivos de audio WAV", "*.wav")],
        )
        if not ruta:
            return
        self._detener_audio()
        self.ruta_audio = ruta
        self.lbl_archivo.configure(text=os.path.basename(ruta), fg="#0f172a")
        if winsound is not None:
            self.btn_play.configure(state="normal")
            self.btn_stop.configure(state="normal")

    def _reproducir_audio(self):
        if winsound and self.ruta_audio and os.path.exists(self.ruta_audio):
            try:
                winsound.PlaySound(
                    self.ruta_audio, winsound.SND_FILENAME | winsound.SND_ASYNC
                )
            except RuntimeError:
                messagebox.showwarning(
                    "Reproducción no disponible",
                    "Windows no pudo reproducir este formato WAV, pero aún puedes analizarlo.",
                )

    def _detener_audio(self):
        if winsound:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except RuntimeError:
                pass

    def _limpiar_resultado(self):
        for w in self.contenedor_resultado.winfo_children():
            w.destroy()

    def _crear_alerta(self, padre, tipo, texto_principal, subtitulo=None, detalles=None):
        paleta = {
            "ok": ("#ecfdf5", "#10b981", "#065f46"),
            "ambar": ("#fffbeb", "#f59e0b", "#92400e"),
            "falla": ("#fef2f2", "#ef4444", "#991b1b"),
            "error": ("#fffbeb", "#f59e0b", "#92400e"),
        }
        fondo, borde, texto = paleta[tipo]

        envoltura = tk.Frame(padre, bg=fondo)
        envoltura.pack(fill="x")

        tk.Frame(envoltura, bg=borde, width=6).pack(side="left", fill="y")

        cuerpo = tk.Frame(envoltura, bg=fondo, padx=16, pady=14)
        cuerpo.pack(side="left", fill="both", expand=True)

        if subtitulo:
            tk.Label(
                cuerpo, text=subtitulo, bg=fondo, fg=texto, font=("Segoe UI", 10), anchor="w"
            ).pack(fill="x")

        tk.Label(
            cuerpo,
            text=texto_principal,
            bg=fondo,
            fg=texto,
            font=("Segoe UI", 14 if detalles else 10, "bold"),
            anchor="w",
            wraplength=600,
            justify="left",
        ).pack(fill="x", pady=(3, 4))

        if detalles:
            for linea in detalles:
                tk.Label(
                    cuerpo, text=linea, bg=fondo, fg=texto, font=("Segoe UI", 10), anchor="w"
                ).pack(fill="x")

    def _iniciar_analisis(self):
        if self._analizando:
            return
        self._limpiar_resultado()

        if not self.ruta_audio:
            self._crear_alerta(
                self.contenedor_resultado,
                "error",
                "Selecciona un archivo de audio (.wav) antes de analizar.",
            )
            return

        if not self.ruta_audio.lower().endswith(".wav") or not es_wav_valido(self.ruta_audio):
            self._crear_alerta(
                self.contenedor_resultado,
                "error",
                "Archivo inválido. Selecciona una grabación real en formato .wav.",
            )
            return

        self._analizando = True
        self.btn_analizar.configure(state="disabled", bg="#93c5fd", text="Analizando audio...")

        ruta = self.ruta_audio
        threading.Thread(target=self._ejecutar_diagnostico, args=(ruta,), daemon=True).start()

    def _ejecutar_diagnostico(self, ruta):
        try:
            res = diagnosticar(ruta)
            self.after(0, self._mostrar_resultado, os.path.basename(ruta), res)
        except Exception as e:
            self.after(0, self._mostrar_error, str(e))

    def _mostrar_resultado(self, nombre_archivo, res):
        self._analizando = False
        self.btn_analizar.configure(state="normal", bg="#2563eb", text="Analizar audio")
        self._limpiar_resultado()

        estado = res["estado"]
        if estado == "normal":
            tipo = "ok"
            titulo = "Estado: NORMAL"
        elif estado == "desbalance":
            tipo = "ambar"
            titulo = "Advertencia: DESBALANCE"
        else:
            tipo = "falla"
            titulo = f"Falla detectada: {estado.upper()}"

        detalles = [
            f"Coincidencia: {res['coinciden']}/{res['total']} segmentos ({res['porcentaje']}%)",
        ]
        for clase, cantidad in res["detalle"].items():
            detalles.append(f"  • {clase.capitalize()}: {cantidad} segmento(s)")

        self._crear_alerta(
            self.contenedor_resultado,
            tipo,
            titulo,
            subtitulo=f"Archivo analizado: {nombre_archivo}",
            detalles=detalles,
        )

    def _mostrar_error(self, mensaje):
        self._analizando = False
        self.btn_analizar.configure(state="normal", bg="#2563eb", text="Analizar audio")
        self._limpiar_resultado()
        self._crear_alerta(
            self.contenedor_resultado, "error", f"No se pudo analizar el audio: {mensaje}"
        )

    def _al_cerrar(self):
        self._detener_audio()
        self.destroy()


if __name__ == "__main__":
    try:
        app = AplicacionVentilador()
        app.mainloop()
    except Exception:
        detalle = traceback.format_exc()
        if os.name == "nt":
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Error al iniciar la aplicación:\n\n{detalle[:1200]}",
                "Diagnóstico Acústico de Ventilador - Error",
                0x10,
            )
        raise