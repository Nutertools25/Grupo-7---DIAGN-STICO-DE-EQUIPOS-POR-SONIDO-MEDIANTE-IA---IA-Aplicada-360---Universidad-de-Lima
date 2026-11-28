"""Compila DiagnosticoVentilador.exe (aplicación nativa de escritorio) con Nuitka
sin depender de librosa ni numba.
Uso: python compilar_exe.py
"""
import importlib.util
import os
import subprocess
import sys

MODO_CONSOLA = False
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

requeridos = [
    "app.py",
    "predecir.py",
    "modelo.joblib",
    "resultados.csv",
    "matriz_confusion.png",
]
faltantes = [r for r in requeridos if not os.path.exists(os.path.join(BASE_DIR, r))]
if faltantes:
    sys.exit(f"Faltan archivos necesarios para compilar: {', '.join(faltantes)}")

cmd = [
    sys.executable, "-m", "nuitka",
    "--standalone",
    "--onefile",
    f"--windows-console-mode={'force' if MODO_CONSOLA else 'disable'}",
    "--output-filename=DiagnosticoVentilador.exe",

    # Metadatos de Windows (Propiedades -> Detalles)
    "--product-name=Diagnostico Acustico de Ventilador",
    "--file-description=Herramienta de diagnostico acustico de fallas en ventiladores",
    "--company-name=Grupo 7 - IA Aplicada 360 - Universidad de Lima 2026",
    "--file-version=1.2.0.0",
    "--product-version=1.2.0.0",
    "--copyright=Copyright (c) 2026 Grupo 7 & Google Gemini",
    "--windows-icon-from-ico=icono.ico",
    "--include-data-file=icono.ico=icono.ico",

    # Plugins necesarios para la GUI nativa y joblib
    "--enable-plugin=tk-inter",
    "--enable-plugin=dill-compat",

    # Datos entrenados incrustados dentro del .exe
    "--include-data-file=modelo.joblib=modelo.joblib",
    "--include-data-file=resultados.csv=resultados.csv",
    "--include-data-file=matriz_confusion.png=matriz_confusion.png",

    # Librerías de audio e inferencia (sin librosa/numba)
    "--include-module=soundfile",
    "--include-module=sklearn.pipeline",
    "--include-package=sklearn.preprocessing",
    "--include-package=sklearn.ensemble",
    "--include-package=sklearn.tree",
    "--include-package=sklearn.svm",
    "--include-package=sklearn.utils",
    "--include-module=threadpoolctl",
    "--include-package=scipy.special",
    "--include-package=scipy.fft",
    "--include-package=scipy.signal",

    # Exclusiones
    "--nofollow-import-to=librosa",
    "--nofollow-import-to=numba",
    "--nofollow-import-to=llvmlite",
    "--nofollow-import-to=flask",
    "--nofollow-import-to=werkzeug",
    "--nofollow-import-to=matplotlib",
    "--nofollow-import-to=pandas",
    "--nofollow-import-to=pytest",
]

spec_sf = importlib.util.find_spec("_soundfile_data")
if spec_sf and spec_sf.submodule_search_locations:
    cmd.append("--include-package=_soundfile_data")
    cmd.append("--include-package-data=_soundfile_data")

system32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
for dll in ("msvcp140.dll", "msvcp140_1.dll", "vcomp140.dll"):
    ruta_dll = os.path.join(system32, dll)
    if os.path.exists(ruta_dll):
        cmd.append(f"--include-data-file={ruta_dll}={dll}")

cmd.append("app.py")

print("Compilando aplicación nativa de escritorio con Nuitka (sin librosa/numba)...")
resultado = subprocess.run(cmd, cwd=BASE_DIR)
if resultado.returncode != 0:
    sys.exit(f"\nLa compilación falló con código {resultado.returncode}.")

print("\nListo: DiagnosticoVentilador.exe generado.")